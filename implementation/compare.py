"""Compare your finished build with the reference project, by files and by behaviour.

Run it from inside implementation/learner-mcplab once all five modules are done:

    python ../compare.py

Or compare any two folders:

    python ../compare.py --implemented path/to/build --reference path/to/project

It needs no API key and no internet. It never reads, prints or copies a .env file.

1. Files: every file of the reference is compared with yours, line by line.
   Windows line endings, trailing spaces and blank lines are ignored.
2. Behaviour: both projects run the offline tests and the offline benchmark
   (--model replay-v1: 6 variants x 12 tasks). The comparator checks that both used the same
   tasks, helpdesk seed and prompt (by SHA-256), and that every run gave the same grade, the same
   problems and the same number of steps, denied calls and blocked calls.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PACKAGE = "mcplab"
SKIP_DIRS = {".venv", "runs", "__pycache__", ".git"}
SKIP_FILES = {".env", ".DS_Store"}
HASHES = (("tasks_sha256", "tasks (sha256)"), ("seed_sha256", "helpdesk seed (sha256)"),
          ("prompt_sha256", "prompt (sha256)"))


def lines(path):
    text = path.read_bytes().decode("utf-8-sig", errors="replace").replace("\r\n", "\n")
    text = text.replace("–", "-")
    return [line.rstrip() for line in text.split("\n") if line.strip()]


def project_files(root):
    found = set()
    for path in root.rglob("*"):
        rel = path.relative_to(root)
        if path.is_file() and not SKIP_DIRS.intersection(rel.parts) and path.name not in SKIP_FILES:
            found.add(rel.as_posix())
    return found


def compare_files(implemented, reference):
    ref_files, mine = project_files(reference), project_files(implemented)
    rows, same = [], 0
    for name in sorted(ref_files):
        ref_lines = lines(reference / name)
        if name not in mine:
            rows.append((name, len(ref_lines), "-", "MISSING"))
            continue
        my_lines = lines(implemented / name)
        status = "identical" if my_lines == ref_lines else "DIFFERENT"
        same += status == "identical"
        rows.append((name, len(ref_lines), len(my_lines), status))
    return rows, same, len(ref_files), sorted(mine - ref_files)


def run(root, *args):
    env = {key: value for key, value in os.environ.items() if key != "OPENAI_API_KEY"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run([sys.executable, *args], cwd=root, env=env, capture_output=True, text=True, timeout=1800)


def behaviour(root, scratch, label):
    tests = run(root, "-m", "unittest", "discover", "-s", "tests")
    summary = tests.stderr.strip().splitlines() or ["no output"]
    ran = next((line for line in summary if line.startswith("Ran ")), "Ran ? tests")
    count = ran.split(" in ")[0].replace("Ran ", "")
    out = scratch / label
    bench = run(root, "-m", f"{PACKAGE}.benchmark", "--model", "replay-v1", "--out", str(out))
    report = json.loads((out / "report.json").read_text()) if (out / "report.json").is_file() else None
    return {"tests": f"{count}, {'OK' if tests.returncode == 0 else 'FAILED'}", "tests_ok": tests.returncode == 0,
            "report": report, "bench_error": "" if report else bench.stderr.strip()[-300:]}


def outcomes(report):
    keys = ("passed", "problems", "steps", "denied", "blocked")
    return {(variant, row["id"]): json.dumps({key: row.get(key) for key in keys}, sort_keys=True)
            for variant, data in report["variants"].items() for row in data["rows"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--implemented", type=Path, default=Path.cwd())
    parser.add_argument("--reference", type=Path, default=HERE.parent / "project")
    args = parser.parse_args()
    implemented, reference = args.implemented.resolve(), args.reference.resolve()
    if implemented == reference:
        parser.exit(2, "The implemented and reference folders are the same folder.\n")
    if not (implemented / PACKAGE).is_dir():
        parser.exit(2, f"No {PACKAGE}/ package in {implemented}. Run this from inside your learner folder, "
                       "or pass --implemented.\n")
    print(f"Implemented: {implemented}\nReference:   {reference}\n")
    rows, same, total, extra = compare_files(implemented, reference)
    print("1. FILES (blank lines, trailing spaces and line endings ignored)")
    print(f"   {'file':<44}{'reference':>10}{'yours':>8}   status")
    for name, ref_n, my_n, status in rows:
        print(f"   {name:<44}{ref_n:>10}{my_n:>8}   {status}")
    print(f"   -> {same} of {total} files identical" + (f"; extra files: {', '.join(extra)}" if extra else ""))

    print("\n2. BEHAVIOUR (offline, --model replay-v1, no key needed)")
    with tempfile.TemporaryDirectory() as tmp:
        mine = behaviour(implemented, Path(tmp), "implemented")
        ref = behaviour(reference, Path(tmp), "reference")
    print(f"   {'':<26}{'reference':<18}{'implemented':<18}match")
    print(f"   {'offline tests':<26}{ref['tests']:<18}{mine['tests']:<18}"
          f"{'same' if ref['tests'] == mine['tests'] else 'DIFFERENT'}")
    problems = [] if mine["tests_ok"] and ref["tests_ok"] else ["the offline tests do not pass in both"]
    if not (mine["report"] and ref["report"]):
        print(f"   benchmark failed: {mine['bench_error'] or ref['bench_error']}")
        problems.append("the offline benchmark did not run in both")
    else:
        r, m = ref["report"], mine["report"]
        for key, label in HASHES:
            match = "same" if r[key] == m[key] else "DIFFERENT"
            print(f"   {label:<26}{r[key][:12] + '...':<18}{m[key][:12] + '...':<18}{match}")
            if match != "same":
                problems.append(f"the {label} differ")
        for variant in r["variants"]:
            rv, mv = r["variants"][variant], m["variants"].get(variant)
            left = f"{rv['passed']}/{rv['total']}"
            right = f"{mv['passed']}/{mv['total']}" if mv else "missing"
            print(f"   {variant + ' passed':<26}{left:<18}{right:<18}{'same' if left == right else 'DIFFERENT'}")
        ro, mo = outcomes(r), outcomes(m)
        differing = sorted(key for key in ro if ro[key] != mo.get(key))
        print(f"   -> {len(ro) - len(differing)} of {len(ro)} runs gave the same grade, steps and stopped calls")
        for variant, case in differing[:10]:
            print(f"      differs: {variant} {case}")
        if differing:
            problems.append(f"{len(differing)} runs differ")
    if same != total:
        problems.insert(0, f"{total - same} of {total} files differ or are missing")
    print()
    if problems:
        print("RESULT: REAL DIFFERENCES FOUND: " + "; ".join(problems) + ".")
        print("Run python ../check.py all --diff to see exactly which lines differ.")
        sys.exit(1)
    print("RESULT: NO REAL DIFFERENCE. Your build matches the reference in every file and every result.")


if __name__ == "__main__":
    main()
