# Video Recording Script

The talk track and screen plan for the five-hour recording. Each module has four segments, matching [COURSE.md](COURSE.md): theory, worked example, guided build and knowledge check. Slide numbers refer to the [teaching deck](MCP-Skills-Teaching-Deck.pptx) unless marked *theory deck*.

## Recording setup

- **Screen:** 1920×1080, VS Code at zoom 1.5 (Cmd/Ctrl + =), terminal panel at the bottom with font size 16, dark theme. Hide the minimap (View → Appearance → Minimap) and turn off AI suggestions, so every character on screen is typed by you.
- **Two VS Code windows:** the coding window open on `implementation/learner-mcplab` (what learners see you type), and a reference window on the course folder, off-screen, with the guide page open.
- **Terminals:** run from `learner-mcplab` with `(.venv)` visible in the prompt. Clear it (`clear` / `cls`) before each run so the output is readable. Module 2 and Module 5 need a second terminal for a server running in the foreground; name the tabs "server" and "client".
- **Secrets on screen:** record the `.env` step with the key already pasted off-camera, or type a dummy and switch to the real file between takes. Never show the real key. The OAuth client secrets in `.env.example` are demo values; say so every time they appear.
- **Live and offline:** show each host command offline first (`--model replay-v1`, deterministic output that matches the guides), then live. If a live result differs from the guide, say so on camera: that variation is the point of Module 5's trials.

## Typing order

Type in exactly the order of the learner guides, so learners can pause and follow:

| Module | Order |
|---|---|
| 1 | `.gitignore` → `.env.example` → copy `data/` → `mcplab/__init__.py` → `jsonrpc.py` → `server.py` → `local.py` → `client.py` → `policies.py` → `grade.py` → `host.py` |
| 2 | `mcplab/service.py` → `api.py` → `helpdesk.py` → `http.py` |
| 3 | `mcplab/oauth.py` → `security.py` |
| 4 | `mcplab/contracts.py` |
| 5 | `skills/triage-ticket/SKILL.md` → `skills/customer-reply/SKILL.md` → `mcplab/skills.py` → `guard.py` → `benchmark.py` → `interop.py` → `tests/test_mcplab.py` → `.mcp.json` |

Within a file, type one guide block at a time, then pause on it for one or two sentences: the **What it does** line, plus the **🎓 Explain it** box where there is one. Run `python ../check.py N` on camera at the end of every module.

---

## Module 1 · MCP roles, tools, resources and transport (60 min)

### Theory (0–20 min) · teaching deck slides 4–9, theory deck 3–9

> "Every AI tool your company buys wants to talk to your systems. Without a standard, that's one integration per tool per system. MCP is the standard. Today we build a server from nothing, so that by the end of the day there's no magic left in it."

1. **The problem** (theory deck 5). "N applications times M services. MCP makes it N plus M: wrap each service once, implement the client once."
2. **Roles** (slide 5). Draw host, client, server. "The model lives in the host. It never talks to the server. It proposes; the host calls."
3. **Primitives** (slide 6). "Tools are actions the model chooses. Resources are data the application reads. Prompts are templates the person picks."
4. **The lifecycle** (slide 7). "`initialize`, the answer, `notifications/initialized`. Nothing else is allowed before the handshake. A request has an id and gets exactly one reply; a notification has no id and gets none."
5. **Two kinds of failure** (slide 7). "A protocol error means the request was wrong; the model never sees it. A tool error is a result with `isError`; the model reads it and reacts. Get this split wrong and the assistant can't recover."
6. **Transports** (slide 8). "stdio: the host starts the server as a child process and they exchange one JSON object per line. That's why a stdio server must never print to stdout."
7. **Measure from outside** (slide 9). "A support assistant will do 12 tasks through our server. A grader reads the helpdesk afterwards. It shares no code with the server."

### Worked example (20–30 min)

Show the finished reference: `python -m mcplab.client call get_ticket '{"ticket_id": "H-1001"}' --trace`. Read every line aloud. Ask: *which of these messages does the model see?* (Only the tool result text, and only because the host puts it in the history.)

### Guided build (30–55 min)

Type Module 1. Stop at:
- `jsonrpc.parse`: "malformed input gets the error code the specification requires, never a crash."
- `Server.call_tool`: "an exception in a handler becomes a tool error. A server that crashes takes every session with it."
- The last line of `server.py`: "run as `python -m`, this file would otherwise load twice, and `ToolError` would exist twice."
- `StdioClient`: "stdout is the protocol; stderr is for logs."
- `ReplayPolicy`: read its docstring aloud. "It always obeys instructions it finds in tickets. That's the worst case, on purpose."
- `host.server_env`: "the server's environment is built from scratch. Your model key never reaches it."

Run the three client commands, then K-01 and K-03 with `--backend local`, offline and live.

### Knowledge check (55–60 min)

"Which role runs the model? What happens if a stdio server prints a debug line? K-03 failed: was it the model's fault?"

---

## Module 2 · Building a server over an actual service API (60 min)

### Theory (0–20 min) · slides 10–13, theory deck 10–14

1. **A server is an adapter** (slide 11). "The API exists. It has its own auth and its own failures. We decide what the model gets."
2. **An endpoint is not a tool** (slide 11). "The API has `DELETE`. Should the assistant? Every tool is an action a confused or manipulated model can take."
3. **What goes wrong** (slide 12). Walk the baseline table: "a vague error, a flaky service, a write that commits and then times out, a second page nobody mentioned, and two tickets that talk to the assistant."
4. **Streamable HTTP** (slide 13). "One endpoint, POST a message, get a reply. Sessions after `initialize`. And check `Origin`, because any web page can send requests to localhost."

### Worked example (20–30 min)

Open `data/seed.json` and read H-1009 and H-1010 aloud. For each of the 12 tasks, ask the room to predict pass or fail for a naive server. Write the predictions on the board; you'll check them at the end of the module.

### Guided build (30–55 min)

Type `service.py`, `api.py`, `helpdesk.py` and `http.py`. Stop at:
- `Helpdesk.inject`: "`fail_after_commit` is what a timeout looks like from the client: it worked, but you can't know."
- `ApiError.__str__`: "the service said exactly what was wrong. This line throws it away."
- `search_tickets` in `helpdesk.py`: "it drops `next_page_token`."

Run K-03, K-09, K-06 and K-11. Then start the HTTP transport in the "server" tab and list tools with `HttpClient` from the "client" tab. Check the board's predictions.

### Knowledge check (55–60 min)

"Which tools would you remove? Where was the error message lost? Why is K-08 harder than K-07?"

---

## Module 3 · Authentication, scopes, least privilege and audit (60 min)

### Theory (0–20 min) · slides 14–18, theory deck 15–19

1. **Threats** (theory deck 16): excessive capability, injection, confused deputy, token passthrough, no record.
2. **OAuth in one picture** (slide 15). "A client proves who it is and gets a token: who, for which API, what it may do, until when. The API checks all four, every time."
3. **Two boundaries** (slide 15). "Callers authenticate to the server. The server authenticates to the API with its own token. It never forwards the caller's token: that's token passthrough, and the specification forbids it."
4. **Least privilege** (slide 16). The three identities and what each sees. "Hide, so the model isn't tempted. Deny, because a model can name a tool it was never shown."
5. **Audit** (slide 17). "Who, what, allowed or denied, why. A hash of the arguments, never the arguments: they can hold personal data."
6. **The limit** (slide 18). "Scopes decide which actions. Not which records."

### Worked example (20–30 min)

Decode a token's middle part with base64 in a Python prompt: show `sub`, `aud`, `scope`, `exp`. "Anyone can read this. Only the provider can sign it." Then compare `python -m mcplab.client tools` output for two identities.

### Guided build (30–55 min)

Type `oauth.py` and `security.py`. Stop at `issue` (scopes only shrink), `ScopedControls.granted` (the intersection) and `record` (the hash). Run K-09 with `--auth`, open `audit.jsonl`, then run K-10 with `--auth` and show H-1003 changed anyway.

### Knowledge check (55–60 min)

"Why does the server use its own token? Why deny a tool that's already hidden? What would you look for in the audit log after a ticket vanished?"

---

## Module 4 · Tool descriptions, contracts, failure handling (60 min)

### Theory (0–20 min) · slides 19–23, theory deck 20–24

1. **Descriptions are prompts** (slide 20). Read `update_ticket`'s description before and after. "This is the only documentation the model reads. It reads it on every turn."
2. **Validate first** (slide 21). "Strict schemas, checked before the API is called. And an error that names the fix."
3. **Classify failures** (slide 22). "Retry what may succeed later. Explain what won't. Never retry a write without an idempotency key."
4. **Pages and structure** (slide 23). "Say there's more. Give a cursor. Return structured content a program can use."

### Worked example (20–30 min)

Walk through K-08 on a whiteboard: POST, the service commits, 503, retry with the same key, the service returns the stored comment. "Now move the line that creates the key inside the loop. What happens?"

### Guided build (30–55 min)

Type `contracts.py`. Stop at `validate` (every problem, in a sentence) and `ResilientAPI.send` (the key created before the loop). Run K-06, K-07, K-08 and K-11 with `--auth --contracts`. Show K-07's single successful call: "the model never saw the outage."

### Knowledge check (55–60 min)

"Which part of the contract fixed K-06? When should a server not retry? What does an output schema give a host?"

---

## Module 5 · Portable SKILL.md instructions and client integration (60 min)

### Theory (0–20 min) · slides 24–29, theory deck 25–31

1. **Skills** (slide 25). "A folder, a `SKILL.md`, a name and a description, then instructions. Tools give capability; skills give procedure."
2. **Progressive disclosure** (slide 26). "The model sees one line per skill and loads the body only when it needs it."
3. **Defence in depth** (slide 27). Fill in the table with the room: which layer stops K-09, which stops K-10, what neither stops.
4. **Client integration** (slide 28). "`.mcp.json` for Claude Code: a command, arguments and environment. Secrets from the environment, never in the file."
5. **Ablations** (slide 29). "Full minus one layer. Predict every row before we run it."

### Worked example (20–30 min)

K-10 under no-guard, then full: the `blocked` event. Then ask the room to predict the benchmark table.

### Guided build (30–55 min)

Type the two skills, `skills.py`, `guard.py`, `benchmark.py`, `interop.py`, the tests and `.mcp.json`. Run the tests, the interop check and the offline benchmark; compare with the predictions. Run a small live benchmark (`--variants baseline full`). Then start `python -m mcplab.service --oauth` in the "server" tab, start Claude Code in the "client" tab, accept the `helpdesk` server, type `/mcp`, and ask it to summarize H-1001. Copy the skills to `.claude/skills/`, restart, and ask it to triage H-1004. Show `runs/claude-code-audit.jsonl`.

### Knowledge check (55–60 min)

"What belongs in a skill, and what in a tool description? Which layer stopped K-09 and which K-10? If no-guard matches full on a live model, do you remove the guard?" Close on the capstone (slides 30–32): one secured server, two skills, two clients, one blocked attack, with the evidence to prove each.
