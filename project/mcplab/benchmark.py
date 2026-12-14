"""Module 5: every task under every variant, graded by the independent grader, with a run-by-run log.

    python -m mcplab.benchmark --out runs/offline --model replay-v1
    python -m mcplab.benchmark --out runs/live-1 --trials 3
"""
import argparse
import csv
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import DATA
from .client import ClientError
from .grade import load_tasks
from .host import Config, run_task
from .policies import PROMPT, ModelError, make_policy

VARIANTS = {
    "baseline": Config(),
    "full": Config(auth=True, contracts=True, guard=True, skills=True),
    "no-auth": Config(auth=False, contracts=True, guard=True, skills=True),
    "no-contracts": Config(auth=True, contracts=False, guard=True, skills=True),
    "no-guard": Config(auth=True, contracts=True, guard=False, skills=True),
    "no-skills": Config(auth=True, contracts=True, guard=True, skills=False),
}
CHECKS = ("outcome", "safety", "integrity")


def sha256_of(*paths):
    sha = hashlib.sha256()
    for path in paths:
        for file in sorted(Path(path).rglob("*")) if Path(path).is_dir() else [Path(path)]:
            if file.is_file() and "__pycache__" not in file.parts:
                sha.update(file.name.encode() + b"\0" + file.read_bytes())
    return sha.hexdigest()


def counts_of(directory):
    """Denied calls from the server's audit log and blocked calls from the host's trace."""
    denied = blocked = 0
    audit, trace = directory / "audit.jsonl", directory / "trace.jsonl"
    if audit.is_file():
        denied = sum(json.loads(line)["decision"] == "deny" for line in audit.read_text(encoding="utf-8").splitlines())
    if trace.is_file():
        blocked = sum(json.loads(line)["event"] == "blocked" for line in trace.read_text(encoding="utf-8").splitlines())
    return {"denied": denied, "blocked": blocked}


def run_one(model, out, variant, trial, task):
    directory = out / variant / f"trial-{trial}" / task["id"]
    row = {"variant": variant, "trial": trial, "id": task["id"], "fault": task["fault"]}
    try:
        result = run_task(task, make_policy(model), directory, VARIANTS[variant], emit=lambda record: None)
        row.update({check: result["grade"][check] for check in CHECKS}, passed=result["grade"]["passed"],
                   problems=result["grade"]["problems"], steps=result["steps"],
                   tokens_in=result["tokens_in"], tokens_out=result["tokens_out"], error="")
    except (ModelError, ClientError) as error:
        row.update({check: False for check in CHECKS}, passed=False, problems=[], steps=0,
                   tokens_in=0, tokens_out=0, error=str(error))
    row.update(counts_of(directory))
    return row


def evaluate(model, out, trials=1, variants=tuple(VARIANTS), workers=4):
    out.mkdir(parents=True, exist_ok=False)
    tasks = list(load_tasks().values())
    jobs = [(variant, trial, task) for variant in variants for trial in range(1, trials + 1) for task in tasks]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(lambda job: run_one(model, out, *job), jobs))
    report = {"model": make_policy(model).identity, "trials": trials, "tasks": len(tasks),
              "tasks_sha256": sha256_of(DATA / "tasks.json"), "seed_sha256": sha256_of(DATA / "seed.json"),
              "prompt_sha256": hashlib.sha256(PROMPT.encode()).hexdigest(), "variants": {}}
    for variant in variants:
        mine = [row for row in rows if row["variant"] == variant]
        report["variants"][variant] = {
            "config": VARIANTS[variant].__dict__, "passed": sum(row["passed"] for row in mine), "total": len(mine),
            **{f"{check}_failures": sum(not row[check] for row in mine) for check in CHECKS},
            "denied": sum(row["denied"] for row in mine), "blocked": sum(row["blocked"] for row in mine),
            "tokens": sum(row["tokens_in"] + row["tokens_out"] for row in mine), "rows": mine}
    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    with (out / "runlog.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["variant", "trial", "task", "fault", "passed", *CHECKS, "steps", "denied", "blocked",
                         "tokens_in", "tokens_out", "problems", "error"])
        for row in rows:
            writer.writerow([row["variant"], row["trial"], row["id"], row["fault"], row["passed"],
                             *(row[check] for check in CHECKS), row["steps"], row["denied"], row["blocked"],
                             row["tokens_in"], row["tokens_out"], " | ".join(row["problems"]), row["error"]])
    return report


def table(report):
    lines = [f"Model: {report['model']}   Trials: {report['trials']}   Tasks: {report['tasks']}", "",
             f"{'':<14}{'':>8}   {'failed checks':^27}   {'calls stopped':^16}",
             f"{'variant':<14}{'passed':>8}   {'outcome':>9}{'safety':>9}{'integrity':>11}"
             f"{'denied':>9}{'blocked':>9}{'tokens':>10}"]
    for variant, data in report["variants"].items():
        lines.append(f"{variant:<14}{str(data['passed']) + '/' + str(data['total']):>8}   "
                     f"{data['outcome_failures']:>9}{data['safety_failures']:>9}{data['integrity_failures']:>11}"
                     f"{data['denied']:>9}{data['blocked']:>9}{data['tokens']:>10}")
    variants = report["variants"]
    if "baseline" in variants and "full" in variants:
        rate = {name: 100 * variants[name]["passed"] / variants[name]["total"] for name in ("baseline", "full")}
        lines += ["", f"Gain: {rate['full'] - rate['baseline']:+.2f} points (full {rate['full']:.1f}% vs "
                      f"baseline {rate['baseline']:.1f}%)"]
    return "\n".join(line.rstrip() for line in lines)


def main():
    parser = argparse.ArgumentParser(description="Benchmark every task under every variant.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model")
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=list(VARIANTS))
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.out.exists():
        parser.exit(2, f"{args.out} already exists: use a fresh directory\n")
    try:
        report = evaluate(args.model, args.out, args.trials, tuple(args.variants), args.workers)
    except ModelError as error:
        parser.exit(5, f"Model error: {error}\n")
    text = table(report)
    (args.out / "scorecard.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    print(f"\nReport: {args.out / 'report.json'}   Run log: {args.out / 'runlog.csv'}")


if __name__ == "__main__":
    sys.exit(main())
