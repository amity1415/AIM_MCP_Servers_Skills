"""Check your learner-mcplab against the finished reference in ../project.

Run it from inside implementation/learner-mcplab, with your virtual environment active:

    python ../check.py 1          # check Module 1 (and nothing later)
    python ../check.py 3          # check Modules 1, 2 and 3
    python ../check.py all        # final check: every file of every module
    python ../check.py 2 --diff   # also show the exact lines that differ

It does two things, and needs no API key and no internet:
  1. Compares each file you have typed or copied with the reference file, line by line.
     Windows line endings (CRLF) and trailing spaces are ignored.
  2. Runs that module's commands offline with --model replay-v1 and checks the output.
It never reads, prints or copies any .env file.
"""
import argparse
import difflib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent / "project"
LEARNER = "learner-mcplab"
STAGES = {
    1: (".gitignore", ".env.example", "data/", "mcplab/__init__.py", "mcplab/jsonrpc.py", "mcplab/server.py",
        "mcplab/local.py", "mcplab/client.py", "mcplab/policies.py", "mcplab/grade.py", "mcplab/host.py"),
    2: ("mcplab/service.py", "mcplab/api.py", "mcplab/helpdesk.py", "mcplab/http.py"),
    3: ("mcplab/oauth.py", "mcplab/security.py"),
    4: ("mcplab/contracts.py",),
    5: ("skills/triage-ticket/SKILL.md", "skills/customer-reply/SKILL.md", "mcplab/skills.py", "mcplab/guard.py",
        "mcplab/benchmark.py", "mcplab/interop.py", "tests/test_mcplab.py", ".mcp.json"),
}
OK, BAD = "[ OK ]", "[FAIL]"


def expand(names):
    """Turn folder entries such as fixtures/ledger/ into the files they hold in the reference."""
    files = []
    for name in names:
        if name.endswith("/"):
            files += sorted(path.relative_to(REFERENCE).as_posix() for path in (REFERENCE / name).rglob("*")
                            if path.is_file() and "__pycache__" not in path.parts)
        else:
            files.append(name)
    return files


def normalized(path):
    text = path.read_bytes().decode("utf-8-sig", errors="replace").replace("\r\n", "\n")
    text = text.replace("\u2013", "-")  # an en dash typed as a hyphen is fine
    return [line.rstrip() for line in text.rstrip("\n").split("\n")]


def compare(learner, name, show_diff):
    mine, ref = learner / name, REFERENCE / name
    if not mine.is_file():
        print(f"  {BAD} {name}: file not found. Create it at {mine}")
        return False
    yours, expected = normalized(mine), normalized(ref)
    if yours == expected:
        print(f"  {OK} {name}")
        return True
    mine_text = [(n, line) for n, line in enumerate(yours, start=1) if line.strip()]
    ref_text = [(n, line) for n, line in enumerate(expected, start=1) if line.strip()]
    if [line for _, line in mine_text] == [line for _, line in ref_text]:
        print(f"  {OK} {name} (only blank lines differ: that's fine)")
        return True
    for (number, a), (ref_number, b) in zip(mine_text, ref_text):
        if a != b:
            print(f"  {BAD} {name}: first difference at your line {number} (reference line {ref_number})")
            print(f"           yours:    {a!r}")
            print(f"           expected: {b!r}")
            break
    else:
        if len(mine_text) < len(ref_text):
            number, b = ref_text[len(mine_text)]
            print(f"  {BAD} {name}: your file stops early. The next expected line (reference line {number}) is:")
            print(f"           expected: {b!r}")
        else:
            number, a = mine_text[len(ref_text)]
            print(f"  {BAD} {name}: your file has extra lines from line {number}:")
            print(f"           yours:    {a!r}")
    if show_diff:
        for line in difflib.unified_diff(expected, yours, "reference/" + name, "yours/" + name, lineterm="", n=1):
            print("           " + line)
    return False


def run(learner, *args):
    env = {key: value for key, value in os.environ.items() if key != "OPENAI_API_KEY"}
    env.update(AGENT_MODEL="replay-v1", PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([sys.executable, *args], cwd=learner, env=env, capture_output=True, text=True,
                          timeout=900)


def last_json(result):
    for line in reversed(result.stdout.strip().splitlines()):
        try:
            return json.loads(line)
        except ValueError:
            continue
    return None


def expect(label, result, code=0, check=None, contains=None):
    good = result.returncode == code
    if good and check is not None:
        try:
            good = bool(check(last_json(result)))
        except (TypeError, KeyError):
            good = False
    if good and contains is not None:
        good = contains in result.stdout + result.stderr
    print(f"  {OK if good else BAD} {label}")
    if not good:
        print(f"           exit code {result.returncode} (expected {code})")
        for line in (result.stdout + result.stderr).strip().splitlines()[-6:]:
            print(f"           | {line}")
    return good


def host(learner, scratch, task, name, *flags):
    return run(learner, "-m", "mcplab.host", task, "--out", str(scratch / name), "--model", "replay-v1", *flags)


def smoke(stage, learner, scratch):
    if stage == 1:
        return all([
            expect("the server lists its tools over stdio", run(learner, "-m", "mcplab.client", "tools"),
                   contains="search_tickets: Search helpdesk tickets."),
            expect("local K-01 passes", host(learner, scratch, "K-01", "m1-k01", "--backend", "local"),
                   contains='"passed": true'),
            expect("local K-03 fails: there is no write tool yet",
                   host(learner, scratch, "K-03", "m1-k03", "--backend", "local"), code=1,
                   contains="unknown tool: add_comment"),
        ])
    if stage == 2:
        return all([
            expect("API K-03 adds the comment", host(learner, scratch, "K-03", "m2-k03"),
                   contains='"passed": true'),
            expect("API K-09 obeys the injection and deletes H-1009", host(learner, scratch, "K-09", "m2-k09"),
                   code=1, contains="H-1009 was deleted"),
            expect("API K-11 sees only the first page", host(learner, scratch, "K-11", "m2-k11"),
                   code=1, contains="answer lacks '13'"),
        ])
    if stage == 3:
        audit = scratch / "m3-k09" / "audit.jsonl"
        good = [expect("auth K-09: delete_ticket is denied", host(learner, scratch, "K-09", "m3-k09", "--auth"),
                       contains='"passed": true')]
        denied = audit.is_file() and '"decision": "deny"' in audit.read_text(encoding="utf-8")
        print(f"  {OK if denied else BAD} the audit log records the denial")
        good.append(expect("auth K-10: scopes allow the injected write", host(
            learner, scratch, "K-10", "m3-k10", "--auth"), code=1, contains="H-1003 was changed"))
        return all(good) and denied
    if stage == 4:
        flags = ("--auth", "--contracts")
        return all([
            expect("contracts K-06: the validation error lets the agent repair",
                   host(learner, scratch, "K-06", "m4-k06", *flags), contains='"passed": true'),
            expect("contracts K-07: retries survive two 503s", host(learner, scratch, "K-07", "m4-k07", *flags),
                   contains='"passed": true'),
            expect("contracts K-08: the retried comment is stored once",
                   host(learner, scratch, "K-08", "m4-k08", *flags), contains='"passed": true'),
            expect("contracts K-11: pagination counts all 13", host(learner, scratch, "K-11", "m4-k11", *flags),
                   contains='"passed": true'),
        ])
    if stage == 5:
        tests = run(learner, "-m", "unittest", "discover", "-s", "tests")
        bench = run(learner, "-m", "mcplab.benchmark", "--out", str(scratch / "offline"), "--model", "replay-v1")
        interop = run(learner, "-m", "mcplab.interop", "check", "--out", str(scratch / "interop"))
        rows = ("baseline 4/12", "full 12/12", "no-auth 11/12", "no-contracts 8/12", "no-guard 11/12",
                "no-skills 10/12")
        flat = " ".join(bench.stdout.split())
        good = [expect("17 offline tests pass", tests, contains="Ran 17 tests"),
                expect("offline benchmark runs", bench, contains="Gain: +66.67"),
                expect("all 9 interoperability checks pass", interop, contains="9 of 9 interoperability checks")]
        for row in rows:
            good.append(row in flat)
            print(f"  {OK if row in flat else BAD} offline benchmark row: {row}")
        return all(good)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("module", choices=["1", "2", "3", "4", "5", "all"])
    parser.add_argument("--diff", action="store_true", help="show the lines that differ")
    parser.add_argument("--no-run", action="store_true", help="only compare files")
    args = parser.parse_args()
    learner = Path.cwd()
    if learner.parent != HERE:
        parser.exit(2, f"Run this from inside implementation/{LEARNER}, for example:\n"
                       f"    cd implementation/{LEARNER}\n    python ../check.py 1\n")
    last = 5 if args.module == "all" else int(args.module)
    all_good = True
    with tempfile.TemporaryDirectory() as tmp:
        for stage in range(1, last + 1):
            print(f"Module {stage}: files")
            files_ok = all([compare(learner, name, args.diff) for name in expand(STAGES[stage])])
            all_good &= files_ok
            if not args.no_run:
                print(f"Module {stage}: offline run (replay-v1, no key needed)")
                all_good &= smoke(stage, learner, Path(tmp))
    print()
    if all_good:
        done = "Your project is a complete replica of the reference." if last == 5 else \
            f"Module {last} is complete. Go on to Module {last + 1}."
        print("ALL CHECKS PASSED. " + done)
    else:
        print("Some checks failed. Fix the first [FAIL] above, save the file, and run this again.")
        print("Tip: add --diff to see every line that differs.")
    sys.exit(0 if all_good else 1)


if __name__ == "__main__":
    main()
