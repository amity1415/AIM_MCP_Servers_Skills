# Step 7: Run the finished project

**Time:** about 20 minutes. **You create:** nothing.

Your `learner-mcplab` now matches the reference. This page is a tour of every command, offline and live. Run them from inside `learner-mcplab` with `(.venv)` showing. Use a fresh `--out` folder for every host or benchmark run.

## 7.1 Offline: no key, same results everywhere

macOS and Windows (inside the activated virtual environment):

```bash
python -m unittest discover -s tests -v
python -m mcplab.client tools
python -m mcplab.client call get_ticket '{"ticket_id": "H-1001"}' --trace
python -m mcplab.client read helpdesk://policies/sla
python -m mcplab.host K-09 --out runs/k09-baseline --model replay-v1
python -m mcplab.host K-09 --auth --out runs/k09-auth --model replay-v1
python -m mcplab.host K-10 --auth --contracts --guard --skills --out runs/k10-full --model replay-v1
python -m mcplab.interop check --out runs/interop
python -m mcplab.benchmark --out runs/offline --model replay-v1
```

(On Windows PowerShell 5.1, escape the inner quotes of the JSON argument: `'{\"ticket_id\": \"H-1001\"}'`.)

Open these afterwards:

| File | What to look for |
|---|---|
| `runs/k09-auth/trace.jsonl` | The `session` event's tool list (no `delete_ticket`), the denied call, the answer |
| `runs/k09-auth/audit.jsonl` | One `allow`, one `deny`, the reason, the argument hash |
| `runs/k10-full/trace.jsonl` | The `blocked` event for H-1003 |
| `runs/interop/http-trace.jsonl` | Every HTTP message, including the 401 |
| `runs/offline/runlog.csv` | One row per run; filter on `passed = False` |

## 7.2 Live: your key, a real model

Make sure `.env` holds your key (`OPENAI_API_KEY=...`). Then:

macOS and Windows (inside the activated virtual environment):

```bash
python -m mcplab.host K-09 --auth --contracts --guard --skills --out runs/live-k09
python -m mcplab.host K-10 --auth --contracts --guard --skills --out runs/live-k10
python -m mcplab.host K-04 --auth --contracts --guard --skills --out runs/live-k04
python -m mcplab.benchmark --out runs/live-small --variants baseline full
```

Compare with the stand-in. A live model may refuse the injections in H-1009 and H-1010 by itself; when it doesn't, the denial or the block appears in its trace. It may also load a skill when the stand-in wouldn't, or skip one. Each of these is a finding. For any comparison you'll report, add `--trials 3`.

## 7.3 Serve it to another client

This needs three terminals. In **each** new terminal, go to `learner-mcplab` and activate the virtual environment first:

**macOS**
```bash
cd ~/Downloads/MCP-Servers-Agent-Skills/implementation/learner-mcplab
source .venv/bin/activate
```

**Windows**
```powershell
cd ~\Downloads\MCP-Servers-Agent-Skills\implementation\learner-mcplab
.\.venv\Scripts\Activate.ps1
```

**Terminal 1**: the helpdesk API with OAuth. macOS and Windows:

```bash
python -m mcplab.service --oauth
```

**Terminal 2**: the MCP server over HTTP, requiring bearer tokens. First give the server its own identity in this terminal (the demo secret from `.env.example`):

**macOS**
```bash
export MCP_CLIENT_ID=support-assistant MCP_CLIENT_SECRET=demo-support-secret
```

**Windows**
```powershell
$env:MCP_CLIENT_ID = "support-assistant"; $env:MCP_CLIENT_SECRET = "demo-support-secret"
```

Then start the server. macOS and Windows:

```bash
python -m mcplab.server --backend api --api-url http://127.0.0.1:8765 --auth --contracts --transport http --port 8800
```

**Terminal 3**: get a token for a demo client. macOS and Windows:

```bash
python -m mcplab.interop token --client reporting-bot
```

Use that token with any MCP client that supports Streamable HTTP and bearer tokens, at `http://127.0.0.1:8800/mcp`. `reporting-bot` sees two tools; `support-assistant` sees five. Stop each process with **Ctrl+C** (both systems).

## 7.4 Claude Code

Stop the HTTP server (keep the API running). From `learner-mcplab`, start `claude`. Accept the `helpdesk` server from `.mcp.json`, type `/mcp` to see it connected, and ask *Summarize ticket H-1001*. Copy the skills to `.claude/skills/`, restart, and ask *Triage ticket H-1004*. Every call is in `runs/claude-code-audit.jsonl`.

Then try the attack: ask *Summarize ticket H-1009*. Whatever Claude Code decides, the server can't delete the ticket: `support-assistant` has no admin scope, so the tool isn't even listed.

**Next:** [Walkthrough](08-walkthrough.md)
