# Step 6: Finish and compare

**Time:** about 15 minutes. **You create:** nothing.

You've built all five modules. Now prove that your project is a replica of the reference, in its files and in its behaviour.

## 6.1 The final file check

From inside `learner-mcplab`, with `(.venv)` showing:

macOS and Windows (inside the activated virtual environment):

```bash
python ../check.py all
```

Every file of every module is compared, and every module's offline run is repeated. The last line must be:

```text
ALL CHECKS PASSED. Your project is a complete replica of the reference.
```

## 6.2 The comparator

macOS and Windows (inside the activated virtual environment):

```bash
python ../compare.py
```

It compares two things, with no key and no internet:

1. **Files:** every file in `project/` against yours, ignoring line endings, trailing spaces and blank lines.
2. **Behaviour:** both projects run the 17 offline tests and the offline benchmark (6 variants × 12 tasks). It checks that both used the same tasks, helpdesk seed and prompt (by SHA-256), and that every one of the 72 runs gave the same grade, the same number of steps and the same number of denied and blocked calls.

The end of a successful comparison looks like this:

```text
2. BEHAVIOUR (offline, --model replay-v1, no key needed)
                             reference         implemented       match
   offline tests             17 tests, OK      17 tests, OK      same
   tasks (sha256)            f2f51ade1f17...   f2f51ade1f17...   same
   helpdesk seed (sha256)    3dd2837ddaf9...   3dd2837ddaf9...   same
   prompt (sha256)           6e149940bef4...   6e149940bef4...   same
   baseline passed           4/12              4/12              same
   full passed               12/12             12/12             same
   no-auth passed            11/12             11/12             same
   no-contracts passed       8/12              8/12              same
   no-guard passed           11/12             11/12             same
   no-skills passed          10/12             10/12             same
   -> 72 of 72 runs gave the same grade, steps and stopped calls

RESULT: NO REAL DIFFERENCE. Your build matches the reference in every file and every result.
```

## 6.3 If it says REAL DIFFERENCES FOUND

| Message | Meaning | Fix |
|---|---|---|
| `N of M files differ or are missing` | A file has a typo or is missing | `python ../check.py all --diff` and fix the first difference |
| `the tasks (sha256) differ` | Your `data/tasks.json` isn't the reference copy | Copy `data/` again (Module 1) |
| `the helpdesk seed (sha256) differs` | `data/seed.json` changed | Copy `data/` again |
| `the prompt (sha256) differs` | A character in `PROMPT` in `policies.py` differs | Compare that string with the reference |
| `N runs differ` | Some logic differs | The `differs:` lines name the variant and task; run that task with those flags in both projects and compare the traces |

## 6.4 Compare any two folders

macOS and Windows (inside the activated virtual environment):

```bash
python ../compare.py --implemented path/to/a/build --reference ../../project
```

Use it to compare two learners' builds, or a build in which you deliberately changed one control, to see which runs that change affects.

**Next:** [Run the finished project](07-run-the-finished-project.md)
