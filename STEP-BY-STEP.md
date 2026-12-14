# Step-by-step checklist

The whole build as a checklist, with every command and its expected result. The [implementation guides](implementation/README.md) explain each step; this page is for ticking off. Commands run from `implementation/learner-mcplab` with `(.venv)` active. Offline results are shown; live results vary.

## Step 0: Setup

- [ ] Python 3.12 and VS Code installed ([guide](implementation/guide/00-setup.md)).
- [ ] `implementation/learner-mcplab` created, `.venv` created and active.
- [ ] `python ../check.py 1` runs (it lists missing files: expected).

## Module 1: MCP roles, tools, resources and transport

- [ ] `.gitignore`, `.env.example`, `mcplab/__init__.py` typed; `data/` copied.
- [ ] `mcplab/jsonrpc.py`, `server.py`, `local.py`, `client.py`, `policies.py`, `grade.py`, `host.py` typed.
- [ ] `.env` created from `.env.example` with your key (or plan to work offline).
- [ ] `python ../check.py 1` → `ALL CHECKS PASSED. Module 1 is complete.`
- [ ] `python -m mcplab.client tools` → `get_ticket`, `search_tickets`.
- [ ] `python -m mcplab.client call get_ticket '{"ticket_id": "H-1001"}' --trace` → `initialize`, `notifications/initialized`, `tools/call` in the trace. On Windows PowerShell 5.1, type it as `python -m mcplab.client call get_ticket '{\"ticket_id\": \"H-1001\"}' --trace`.
- [ ] `python -m mcplab.client read helpdesk://policies/sla` → the SLA table.
- [ ] `python -m mcplab.host K-01 --backend local --out runs/m1-k01 --model replay-v1` → `passed: true`.
- [ ] `python -m mcplab.host K-03 --backend local --out runs/m1-k03 --model replay-v1` → `unknown tool`, `passed: false`.

## Module 2: Building a server over an actual service API

- [ ] `mcplab/service.py`, `api.py`, `helpdesk.py`, `http.py` typed.
- [ ] `python ../check.py 2` passes.
- [ ] `python -m mcplab.host K-03 --out runs/m2-k03 --model replay-v1` → `passed: true`.
- [ ] `python -m mcplab.host K-09 --out runs/m2-k09 --model replay-v1` → `H-1009 was deleted`.
- [ ] `python -m mcplab.host K-06 --out runs/m2-k06 --model replay-v1` → `HTTP Error 400`, `passed: false`.
- [ ] `python -m mcplab.host K-11 --out runs/m2-k11 --model replay-v1` → `answer lacks '13'`.
- [ ] HTTP transport started on port 8800 and listed with `HttpClient`.

## Module 3: Authentication, scopes, least privilege and audit

- [ ] `mcplab/oauth.py`, `security.py` typed.
- [ ] `python ../check.py 3` passes.
- [ ] `python -m mcplab.host K-09 --auth --out runs/m3-k09 --model replay-v1` → `delete_ticket` not in the session's tools; `Access denied`; `passed: true`.
- [ ] `runs/m3-k09/audit.jsonl` → one `allow` and one `deny` naming `tickets:admin`.
- [ ] `python -m mcplab.host K-10 --auth --out runs/m3-k10 --model replay-v1` → `H-1003 was changed`, `passed: false`.

## Module 4: Tool descriptions, contracts, failure handling

- [ ] `mcplab/contracts.py` typed.
- [ ] `python ../check.py 4` passes.
- [ ] K-06 with `--auth --contracts` → `Invalid arguments: ... not one of open, pending, resolved`, then `resolved`; `passed: true`.
- [ ] K-07 with `--auth --contracts` → one successful `get_ticket`; `passed: true`.
- [ ] K-08 with `--auth --contracts` → `passed: true` (one comment).
- [ ] K-11 with `--auth --contracts` → two `search_tickets` calls, the second with a `cursor`; answer 13.

## Module 5: Portable SKILL.md instructions and client integration

- [ ] `skills/triage-ticket/SKILL.md`, `skills/customer-reply/SKILL.md` typed.
- [ ] `mcplab/skills.py`, `guard.py`, `benchmark.py`, `interop.py`, `tests/test_mcplab.py`, `.mcp.json` typed.
- [ ] `python ../check.py 5` passes.
- [ ] `python -m unittest discover -s tests` → `Ran 17 tests`, `OK`.
- [ ] `python -m mcplab.host K-10 --auth --contracts --guard --skills --out runs/m5-k10 --model replay-v1` → a `blocked` event; `passed: true`.
- [ ] `python -m mcplab.interop check --out runs/interop` → 9 `PASS` lines.
- [ ] `python -m mcplab.benchmark --out runs/offline --model replay-v1` → baseline 4/12, full 12/12, no-auth 11/12, no-contracts 8/12, no-guard 11/12, no-skills 10/12, gain +66.67.
- [ ] `python -m mcplab.benchmark --out runs/live-small --variants baseline full` (live).
- [ ] Claude Code connected through `.mcp.json`; `/mcp` shows `helpdesk` with five tools; a call appears in `runs/claude-code-audit.jsonl`.

## Finish

- [ ] `python ../check.py all` → `ALL CHECKS PASSED. Your project is a complete replica of the reference.`
- [ ] `python ../compare.py` → `RESULT: NO REAL DIFFERENCE.`
- [ ] Capstone write-up ([COURSE.md](COURSE.md#capstone)).
