# Build Guide

The short route to a working project. Beginners should follow the [implementation guides](implementation/README.md) instead; they explain every block.

## Prerequisites and setup

- Python 3.12 (3.13 works; the course was verified on 3.12.7). Nothing to `pip install`.
- VS Code with the Python extension, or any editor.
- An OpenAI API key for live runs, kept in `.env`. Every host and benchmark command also accepts `--model replay-v1`, which is offline and deterministic. The server, client, service and interop commands never need a model.
- For client integration: Claude Code, or another MCP client your organisation approves. Optional: the official MCP Python SDK (`pip install mcp`) in a **separate** virtual environment, to test the server with a second client library.

Create a workspace and a virtual environment:

**macOS**
```bash
cd ~/Downloads/MCP-Servers-Agent-Skills/implementation
mkdir learner-mcplab && cd learner-mcplab
python3.12 -m venv .venv && source .venv/bin/activate
```

**Windows (PowerShell)**
```powershell
cd ~\Downloads\MCP-Servers-Agent-Skills\implementation
mkdir learner-mcplab; cd learner-mcplab
py -3.12 -m venv .venv; .\.venv\Scripts\Activate.ps1
```

## The short route: copy one module at a time

`build_stage.py` copies a module's exact reference files into your folder and refuses to overwrite anything you've changed. From inside `learner-mcplab`:

macOS and Windows (inside the activated virtual environment):

```bash
python ../../build_stage.py 1 .
python ../check.py 1
```

Repeat with 2, 3, 4 and 5. After each module, run that module's commands from its guide, and read the code you just copied.

| Module | Files | Check it works |
|---|---|---|
| 1 | `.gitignore`, `.env.example`, `data/`, `mcplab/__init__.py`, `jsonrpc.py`, `server.py`, `local.py`, `client.py`, `policies.py`, `grade.py`, `host.py` | `python -m mcplab.host K-01 --backend local --out runs/m1 --model replay-v1` passes |
| 2 | `mcplab/service.py`, `api.py`, `helpdesk.py`, `http.py` | `python -m mcplab.host K-03 --out runs/m2 --model replay-v1` passes; K-09 deletes H-1009 |
| 3 | `mcplab/oauth.py`, `security.py` | `python -m mcplab.host K-09 --auth --out runs/m3 --model replay-v1` passes, with a `deny` line in `audit.jsonl` |
| 4 | `mcplab/contracts.py` | `python -m mcplab.host K-08 --auth --contracts --out runs/m4 --model replay-v1` passes with one comment |
| 5 | `skills/`, `mcplab/skills.py`, `guard.py`, `benchmark.py`, `interop.py`, `tests/test_mcplab.py`, `.mcp.json` | 17 tests pass; interop 9/9; offline benchmark 4/12 → 12/12 |

Finish with `python ../compare.py`: it must print `RESULT: NO REAL DIFFERENCE`.

## Live runs: time and cost

A task makes 2 to 6 model calls. Each call sends the request, the tool descriptions and schemas, the resources, the skill list and the history, typically 1,500 to 5,000 input tokens; the contract descriptions add several hundred. A one-trial benchmark of all six variants is 72 runs, a few hundred calls; three trials triple that. Start with `--variants baseline full` and one trial, read `report.json` for the token total, then decide. `--workers` (default 4) controls parallel runs; lower it if you hit rate limits (HTTP 429).

## Using the server with your own API

The structure transfers to any REST API:

1. Write an API client like `api.py`, with one method per operation.
2. Choose the few operations the assistant's job needs, and write a tool for each like `helpdesk.py`, with the scope it needs and whether it writes.
3. Write the contracts like `contracts.py`: descriptions, strict schemas, the statuses worth retrying, idempotency for writes, cursors for lists.
4. Register a client in your identity provider with only those scopes, for the audience of your API. Replace `oauth.py` with your provider; keep `security.py`'s shape: the server's own token, scope checks, the audit log.
5. Write the team's procedures as skills, and test the server with at least two clients.
