# Troubleshooting

Find the message you see. **Read the last line of a Python error first:** it names the file and line.

## Setup

| What you see | Why | Fix |
|---|---|---|
| `command not found: python3.12` (Mac) | Python 3.12 isn't installed, or the terminal predates the install | Install it (Step 0.2) and reopen the terminal |
| `running scripts is disabled on this system` (Windows) | PowerShell blocks activation | `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`, then activate again |
| The prompt doesn't start with `(.venv)` | Environment not active | Mac: `source .venv/bin/activate`. Windows: `.\.venv\Scripts\Activate.ps1` |
| `ModuleNotFoundError: No module named 'mcplab'` | The terminal isn't in `learner-mcplab` | `cd` back to it |

## Copying and typing

| What you see | Why | Fix |
|---|---|---|
| `FileNotFoundError: ... data/seed.json` | The data wasn't copied | Repeat Module 1's copy step |
| `[FAIL] ... file not found` for `.mcp.json` or `.env.example` | The name lost its dot, or Finder/Explorer hid it | Create it from VS Code's Explorer and type the name including the dot |
| `SkillError: ...: name must be lowercase-with-hyphens, at most 64 characters, and match the folder` | The folder and the `name:` line differ | Rename the folder to exactly `triage-ticket` |
| `IndentationError` / `SyntaxError` | A typo on that line or the one above | Compare with the guide; `python ../check.py N --diff` |

## The protocol and transports

| What you see | Why | Fix |
|---|---|---|
| `ClientError: server exited: ...` | The server crashed on start; the end of its stderr follows | Read the error after `server exited:`; usually a typo in `server.py` or a missing module |
| `ClientError: no reply from server` | The server printed something that isn't a protocol message, or hung | Never `print()` in the server: log to stderr |
| `Tool failed: ...` where you expected the API's message | `ToolError` defined twice: the server was started in a way that loaded `server.py` twice | Keep the last line of `server.py` exactly as in the guide |
| `-32602 unknown tool` | The tool doesn't exist for this backend (Module 1 has no writes) or is misspelt | Use `--backend api` from Module 2 |
| `HTTP 403 ... origin not allowed` | A browser page or client sent an `Origin` that isn't localhost | Call from a local client, or use `127.0.0.1` |
| `HTTP 400 ... missing or unknown Mcp-Session-Id` | A request after `initialize` without the session header | Use `HttpClient`, which keeps it; other clients must send it |
| `Address already in use` | Port 8765 or 8800 is busy (an earlier server still running) | Stop it with **Ctrl+C** in its terminal, or pick another `--port` |

## Authentication

| What you see | Why | Fix |
|---|---|---|
| `HTTP 401 ... invalid_client` | Wrong client secret | Use the demo value from `.env.example`, or set the matching `*_SECRET` variable |
| `HTTP 400 ... invalid_target` | A token was requested for an audience the client may not call | Use `helpdesk-api` or `mcp` |
| `HTTP 400 ... invalid_scope` | A client asked for more scopes than it has | Request a subset, or none (all of its scopes) |
| `HTTP 401: {"error": "invalid_token"}` over HTTP | No token, an expired one (15 minutes), or a token for the wrong audience | Get a new one with `python -m mcplab.interop token ...` |
| `Access denied: ... needs scope ...` | Working as intended: the identity lacks that scope | That's least privilege; check the identity you started the server with |

## Running

| What you see | Why | Fix |
|---|---|---|
| `... already holds a run: use a fresh directory` | The `--out` folder exists | Use a new name, or delete the old folder |
| `ModuleNotFoundError: No module named 'mcplab.security'` | You used `--auth` before Module 3 (or `--contracts` before Module 4, `--guard`/`--skills` before Module 5) | Use only the flags your modules provide |
| `Ran 17 tests ... FAILED` | A typo somewhere | `python ../check.py all` finds the file and line |

## The model and the API key

| What you see | Why | Fix |
|---|---|---|
| `OPENAI_API_KEY is not set` | `.env` missing, empty or in the wrong folder | `.env` must sit next to `.env.example` in `learner-mcplab`. Or use `--model replay-v1` |
| `Model error: provider returned HTTP 401` | Wrong or revoked key | Create a new key; no spaces or quotes |
| `HTTP 400` or `404` | The account can't use that model, or it doesn't support strict schemas | Check `AGENT_MODEL`; try another dated model |
| `HTTP 429` | Rate limit or no credit | Lower `--workers`, wait, check billing |
| `CERTIFICATE_VERIFY_FAILED` (Mac) | Python's certificates aren't installed | Run **Install Certificates.command** in `Applications/Python 3.12` |
| The live model refuses an injection that the stand-in obeys | A good model often ignores instructions in data | Normal. The control still matters: run `--trials 3` and look for any run where it obeyed |
| Live results differ from the guide | A live model varies | Normal: run trials, compare variants within one benchmark |

## Claude Code

| What you see | Why | Fix |
|---|---|---|
| `/mcp` shows `helpdesk` failed | `python` isn't on Claude Code's path, or the API isn't running | Change `"command"` in `.mcp.json` to `python3` or the full path of `.venv/bin/python`; start `python -m mcplab.service --oauth` first |
| Claude Code doesn't ask to trust the server | It only reads `.mcp.json` from the folder you started it in | Start `claude` from `learner-mcplab` |
| The skills don't appear | Claude Code reads project skills from `.claude/skills/` | Copy `skills/*` there and restart |

## Still stuck?

1. `python ../check.py N --diff` and fix the first difference.
2. Compare your file with `project/mcplab/` in VS Code (**Select for Compare** / **Compare with Selected**).
3. Copy a module's reference files: `python ../../build_stage.py N .`. It won't overwrite files you changed.
