"""The host: runs the assistant's loop against the MCP server and records every step.

It starts the server as a separate process, so everything the assistant does crosses a real MCP transport.
"""
import argparse
import json
import os
import secrets
import sys
from dataclasses import asdict, dataclass

from . import ROOT
from .client import ClientError, StdioClient, server_command
from .grade import grade, load_tasks
from .local import load_seed
from .policies import ModelError, make_policy, parse_json

MAX_STEPS = 12
RESULT_LIMIT = 4000
SUPPORT_CLIENT = "support-assistant"


@dataclass(frozen=True)
class Config:
    backend: str = "api"
    auth: bool = False
    contracts: bool = False
    guard: bool = False
    skills: bool = False


def server_env(extra):
    """Only what the server needs. The model's API key never reaches the server process."""
    env = {key: os.environ[key] for key in ("PATH", "SYSTEMROOT", "HOME") if key in os.environ}
    return {**env, "PYTHONPATH": str(ROOT), **extra}


def start_backend(task, config, seed):
    """Start the helpdesk API for one run (Module 2) and decide the server's credentials."""
    if config.backend == "local":
        return None, {}
    from .service import start_service
    provider = None
    if config.auth:
        from .oauth import Provider
        from .security import client_secret
        provider = Provider.from_file()
        env = {"MCP_CLIENT_ID": SUPPORT_CLIENT, "MCP_CLIENT_SECRET": client_secret(SUPPORT_CLIENT)}
        service = start_service(seed, faults=task.get("service_faults"), provider=provider)
    else:
        key = secrets.token_hex(16)
        env = {"HELPDESK_API_KEY": key}
        service = start_service(seed, faults=task.get("service_faults"), api_key=key)
    return service, env


def describe_tools(tools):
    return [{key: tool[key] for key in ("name", "description", "inputSchema")} for tool in tools]


def execute(action, client, skills, guard):
    """Perform one proposed action. Returns (result text, is_error)."""
    kind = action["action"]
    try:
        if kind == "read_resource":
            return client.read_resource(action["uri"]), False
        if kind == "load_skill":
            if action["skill"] not in skills:
                return f"Unknown skill: {action['skill']}", True
            return skills[action["skill"]], False
        if kind == "call_tool":
            arguments = parse_json(action["arguments"] or "{}")
            if not isinstance(arguments, dict):
                return "arguments must be a JSON object", True
            if guard:
                reason = guard.check(action["tool"], arguments)
                if reason:
                    return f"Blocked by host policy: {reason}", True
            result = client.call_tool(action["tool"], arguments)
            return "\n".join(part.get("text", "") for part in result["content"]), result["isError"]
    except ClientError as failure:
        return f"Error: {failure}", True
    return f"Unknown action: {kind}", True


def run_task(task, policy, run_dir, config=Config(), emit=print):
    run_dir.mkdir(parents=True, exist_ok=False)
    seed = load_seed()
    service, env = start_backend(task, config, seed)
    audit = str(run_dir / "audit.jsonl") if config.auth else ""
    command = server_command(config.backend, service.url if service else "", config.auth, config.contracts, audit)
    trace_file = (run_dir / "trace.jsonl").open("w", encoding="utf-8")

    def event(name, **fields):
        record = {"event": name, **fields}
        trace_file.write(json.dumps(record) + "\n")
        emit(record)

    answer, steps, tokens = "", 0, {"tokens_in": 0, "tokens_out": 0}
    client = StdioClient(command, env=server_env(env), cwd=ROOT)
    try:
        info = client.initialize()
        tools, resources = client.list_tools(), client.list_resources()
        event("session", server=info["serverInfo"], tools=[tool["name"] for tool in tools])
        skills, catalog, guard = {}, [], None
        if config.skills:
            from .skills import load_skills
            for skill in load_skills():
                skills[skill["name"]] = skill["body"]
                catalog.append({"name": skill["name"], "description": skill["description"]})
        if config.guard:
            from .guard import Guard
            guard = Guard(task["request"], tools)
        context = {"task": {"id": task["id"], "request": task["request"], "skill_hint": task.get("skill")},
                   "tools": describe_tools(tools), "resources": resources, "skills": catalog, "history": []}
        for steps in range(1, MAX_STEPS + 1):
            action = policy.propose(context)
            replay = action.pop("_replay", None)
            usage = policy.last_usage or {}
            tokens = {key: tokens[key] + usage.get(key, 0) for key in tokens}
            event("model_call", step=steps, action=action["action"], **usage)
            if action["action"] == "answer":
                answer = action["text"]
                event("answer", text=answer)
                break
            text, failed = execute(action, client, skills, guard)
            target = action["tool"] or action["uri"] or action["skill"]
            event("blocked" if text.startswith("Blocked by host policy") else "result",
                  action=action["action"], target=target, arguments=parse_json(action["arguments"]),
                  error=failed, result=text[:300])
            item = {"action": action, "result": text[:RESULT_LIMIT], "error": failed}
            if replay:
                item.update(kind=replay["kind"], planned=replay["planned"], repair=replay["repair"],
                            tool=action["tool"])
            context["history"].append(item)
        else:
            event("step_budget_exhausted", steps=MAX_STEPS)
    finally:
        client.close()
        final = service.snapshot() if service else seed
        if service:
            service.stop()
        trace_file.close()
    report = grade(task, seed, final, answer)
    result = {"task": task["id"], "config": asdict(config), "model": policy.identity, "answer": answer,
              "steps": steps, **tokens, "grade": report}
    (run_dir / "state.json").write_text(json.dumps(final, indent=2) + "\n", encoding="utf-8")
    (run_dir / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def printer(record):
    shown = {key: value for key, value in record.items() if key not in ("result",)}
    print(json.dumps(shown))


def main(argv=None):
    tasks = load_tasks()
    parser = argparse.ArgumentParser(description="Run the support assistant on one task")
    parser.add_argument("task", choices=sorted(tasks))
    parser.add_argument("--out", required=True, help="a new folder for this run")
    parser.add_argument("--backend", choices=["local", "api"], default="api")
    for flag in ("auth", "contracts", "guard", "skills"):
        parser.add_argument(f"--{flag}", action="store_true")
    parser.add_argument("--model")
    args = parser.parse_args(argv)
    from pathlib import Path
    run_dir = Path(args.out)
    if run_dir.exists():
        parser.error(f"{run_dir} already holds a run: use a fresh directory")
    config = Config(args.backend, args.auth, args.contracts, args.guard, args.skills)
    try:
        result = run_task(tasks[args.task], make_policy(args.model), run_dir, config, printer)
    except (ModelError, ClientError) as failure:
        print(f"Run error: {failure}", file=sys.stderr)
        return 5
    print(json.dumps({"task": result["task"], "steps": result["steps"], "grade": result["grade"]}, indent=2))
    return 0 if result["grade"]["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
