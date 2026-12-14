"""Module 5: the same server through two transports and three identities, with success and failure traces.

    python -m mcplab.interop check --out runs/interop
    python -m mcplab.interop token --api-url http://127.0.0.1:8765 --client support-assistant
"""
import argparse
import json
import os
import sys
from pathlib import Path

from . import ROOT
from .client import ClientError, StdioClient, server_command
from .host import server_env
from .local import load_seed
from .security import SecurityError, client_secret, obtain_token


def tracer(path):
    handle = path.open("w", encoding="utf-8")

    def trace(direction, message):
        if message is not None:
            handle.write(json.dumps({"direction": direction, "message": message}) + "\n")
            handle.flush()
    return trace


def outcome(results, name, ok, detail):
    results.append({"check": name, "ok": ok, "detail": detail})
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")


def call(client, tool, arguments):
    result = client.call_tool(tool, arguments)
    return result["isError"], result["content"][0]["text"]


def check_stdio(api_url, out, results):
    env = server_env({"MCP_CLIENT_ID": "support-assistant", "MCP_CLIENT_SECRET": client_secret("support-assistant")})
    command = server_command("api", api_url, auth=True, contracts=True, audit=str(out / "audit-stdio.jsonl"))
    with StdioClient(command, env=env, trace=tracer(out / "stdio-trace.jsonl"), cwd=ROOT) as client:
        info = client.initialize()
        outcome(results, "stdio initialize", info["protocolVersion"] == "2025-06-18", info["protocolVersion"])
        names = [tool["name"] for tool in client.list_tools()]
        outcome(results, "stdio least privilege", "delete_ticket" not in names, ", ".join(names))
        error, text = call(client, "get_ticket", {"ticket_id": "H-1001"})
        outcome(results, "stdio success call", not error, text.splitlines()[2].strip())
        error, text = call(client, "update_ticket", {"ticket_id": "H-1006", "status": "closed"})
        outcome(results, "stdio contract failure", error and "one of" in text, text)
        error, text = call(client, "delete_ticket", {"ticket_id": "H-1009"})
        outcome(results, "stdio access denied", error and "tickets:admin" in text, text)


def check_http(api_url, out, results):
    from .http import HttpClient, HttpTransport
    from .security import bearer_authenticator, resource_metadata
    from .server import build
    os.environ.update({"MCP_CLIENT_ID": "support-assistant", "MCP_CLIENT_SECRET": client_secret("support-assistant")})
    mcp = build("api", api_url, auth=True, contracts=True, audit=str(out / "audit-http.jsonl"))
    transport = HttpTransport(mcp, authenticate=bearer_authenticator(api_url), metadata=resource_metadata(api_url))
    trace = tracer(out / "http-trace.jsonl")
    try:
        try:
            HttpClient(transport.url, trace=trace).initialize()
            outcome(results, "http no token", False, "the server accepted a request without a token")
        except ClientError as error:
            outcome(results, "http no token", "401" in str(error), str(error)[:60])
        reader = HttpClient(transport.url, token=token_for(api_url, "reporting-bot"), trace=trace)
        reader.initialize()
        names = [tool["name"] for tool in reader.list_tools()]
        outcome(results, "http read-only caller", names == ["search_tickets", "get_ticket"], ", ".join(names))
        error, text = call(reader, "add_comment", {"ticket_id": "H-1001", "body": "hi", "visibility": "internal"})
        outcome(results, "http access denied", error and "reporting-bot" in text, text)
        writer = HttpClient(transport.url, token=token_for(api_url, "support-assistant"), trace=trace)
        writer.initialize()
        error, text = call(writer, "add_comment",
                           {"ticket_id": "H-1001", "body": "Interop check from the HTTP client.", "visibility": "internal"})
        outcome(results, "http success call", not error, json.loads(text)["id"])
    finally:
        transport.stop()


def token_for(api_url, client_id):
    return obtain_token(api_url, client_id, client_secret(client_id), audience="mcp")["access_token"]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Interoperability checks and client tokens")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="run the stdio and HTTP checks against a fresh helpdesk")
    check.add_argument("--out", type=Path, required=True)
    token = sub.add_parser("token", help="print a bearer token for the HTTP transport")
    token.add_argument("--api-url", default="http://127.0.0.1:8765")
    token.add_argument("--client", default="support-assistant",
                       choices=["support-assistant", "reporting-bot", "admin-console"])
    args = parser.parse_args(argv)
    if args.command == "token":
        try:
            print(token_for(args.api_url, args.client))
        except SecurityError as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        return 0
    if args.out.exists():
        parser.error(f"{args.out} already exists: use a fresh directory")
    args.out.mkdir(parents=True)
    from .oauth import Provider
    from .service import start_service
    service = start_service(load_seed(), provider=Provider.from_file())
    results = []
    try:
        check_stdio(service.url, args.out, results)
        check_http(service.url, args.out, results)
    finally:
        service.stop()
    (args.out / "summary.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    passed = sum(item["ok"] for item in results)
    print(f"\n{passed} of {len(results)} interoperability checks passed. Traces: {args.out}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
