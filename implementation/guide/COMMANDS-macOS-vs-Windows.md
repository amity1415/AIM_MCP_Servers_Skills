# Command cheat sheet: macOS vs Windows

**macOS** means the Terminal app or the VS Code terminal (zsh). **Windows** means PowerShell. Unless a row says otherwise, run commands from inside `implementation/learner-mcplab` with the virtual environment active.

Once the environment is active, **every `python ...` command is identical on Mac and Windows**, except for JSON arguments in Windows PowerShell 5.1 (see below). Only setup, file copying, reading files and exit codes differ.

## Setup

| Task | macOS | Windows (PowerShell) |
|---|---|---|
| Check Python | `python3.12 --version` | `py -3.12 --version` |
| Go to the course folder | `cd ~/Downloads/MCP-Servers-Agent-Skills` | `cd ~\Downloads\MCP-Servers-Agent-Skills` |
| Create the virtual environment | `python3.12 -m venv .venv` | `py -3.12 -m venv .venv` |
| Activate it | `source .venv/bin/activate` | `.\.venv\Scripts\Activate.ps1` |
| Allow activation (once) | not needed | `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` |
| Open the folder in VS Code | `code .` | `code .` |

## Files

| Task | macOS | Windows (PowerShell) |
|---|---|---|
| Copy the data (Module 1) | `cp -R ../../project/data .` | `Copy-Item -Recurse ..\..\project\data .` |
| Create `.env` | `cp .env.example .env` | `Copy-Item .env.example .env` |
| Print a file | `cat runs/m3-k09/audit.jsonl` | `Get-Content runs\m3-k09\audit.jsonl` |
| Find events in a trace | `grep blocked runs/m5-k10/trace.jsonl` | `Select-String blocked runs\m5-k10\trace.jsonl` |
| Delete a run folder | `rm -rf runs/k09` | `Remove-Item -Recurse -Force runs\k09` |
| Copy skills for Claude Code | `mkdir -p .claude/skills && cp -R skills/* .claude/skills/` | `mkdir .claude\skills; Copy-Item -Recurse skills\* .claude\skills\` |

## JSON on the command line

| Shell | Command |
|---|---|
| macOS, PowerShell 7 | `python -m mcplab.client call get_ticket '{"ticket_id": "H-1001"}'` |
| Windows PowerShell 5.1 | `python -m mcplab.client call get_ticket '{\"ticket_id\": \"H-1001\"}'` |

## The project's commands (identical on both)

| Task | Command |
|---|---|
| List tools | `python -m mcplab.client tools [--api-url URL --auth --contracts]` |
| Call a tool with a trace | `python -m mcplab.client call NAME JSON --trace` |
| Read a resource | `python -m mcplab.client read helpdesk://policies/sla` |
| One task | `python -m mcplab.host K-09 --out runs/k09 [--backend local] [--auth --contracts --guard --skills] [--model replay-v1]` |
| Regrade a run folder | `python -m mcplab.grade runs/k09` |
| Serve the API (with OAuth) | `python -m mcplab.service --port 8765 [--oauth]` |
| Serve MCP over HTTP | `python -m mcplab.server --backend api --api-url http://127.0.0.1:8765 --auth --contracts --transport http --port 8800` |
| A bearer token for a demo client | `python -m mcplab.interop token --api-url http://127.0.0.1:8765 --client reporting-bot` |
| Interop check | `python -m mcplab.interop check --out runs/interop` |
| Tests | `python -m unittest discover -s tests -v` |
| Benchmark | `python -m mcplab.benchmark --out runs/offline --model replay-v1 [--variants baseline full] [--trials 3]` |
| Check progress | `python ../check.py 3` |
| Compare with the reference | `python ../compare.py` |

## Exit codes

| | macOS | Windows |
|---|---|---|
| Show the last exit code | `echo $?` | `$LASTEXITCODE` |

| Code | Meaning |
|---|---|
| 0 | The grade passed, the call succeeded, or every interop check passed |
| 1 | The grade failed, the tool returned an error, or an interop check failed |
| 2 | Bad arguments (unknown task, existing `--out` folder) |
| 5 | Model or run error |
