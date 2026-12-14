# Build MCP Servers and Agent Skills: Course Content

**Project:** a secured MCP server over a helpdesk REST API, two portable skills, and a support assistant evaluated on 12 tasks with every layer switched on and off.
**Audience:** backend and platform engineers who can read Python, call a REST API and use a terminal.
**Recorded runtime:** 300 minutes in five cumulative modules. Independent lab time is additional.
**Learners need:** Python 3.12, VS Code, and an OpenAI API key for live runs. Every command also runs offline with `--model replay-v1`. For client integration, Claude Code (or another MCP client your organisation approves); optionally the MCP Python SDK in a separate virtual environment.

## Materials

The [theory page](MCP-SKILLS-THEORY.md) and its [theory deck](MCP-Skills-Theory-Deck.pptx) carry the ideas; the [teaching deck](MCP-Skills-Teaching-Deck.pptx) carries the whole course. Learners build with the [implementation guides](implementation/README.md); instructors record from the [video script](VIDEO-SCRIPT.md) and the [code-along chapters](code-along/01-mcp-basics.md). [PROJECT-EXPLAINED.md](PROJECT-EXPLAINED.md) describes every task and file.

## Why this topic

MCP has become the common way to connect AI hosts to tools and data: Claude Code, Claude Desktop, IDEs and agent frameworks all speak it. Building a server that *works* takes an afternoon. Building one a platform team can approve takes design: which actions to expose, who may call them, what the model is told, what happens when the service fails, and how an instruction hidden in data is stopped. The course follows the [MCP specification 2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18) (lifecycle, transports, tools, authorization and security best practices), the open [Agent Skills](https://agentskills.io) format, OAuth 2.1 with [RFC 9728](https://www.rfc-editor.org/rfc/rfc9728) protected-resource metadata, and the [OWASP guidance on prompt injection and excessive agency](https://genai.owasp.org/llm-top-10/).

| Module | Recorded time | Learner can demonstrate |
|---|---:|---|
| 1. MCP roles, tools, resources and transport | 60 min | The lifecycle in a message trace; protocol vs tool errors; a graded assistant |
| 2. Building a server over an actual service API | 60 min | Six tools over a REST API, two transports, a 4/12 baseline explained task by task |
| 3. Authentication, scopes, least privilege and audit | 60 min | A token-checked, scope-filtered server; an injected delete denied and in the audit log |
| 4. Tool descriptions, contracts, failure handling | 60 min | Contract tests; a repair from a useful error; retries and idempotency; pagination |
| 5. Portable SKILL.md instructions and client integration | 60 min | Two skills; a blocked injection; interop over two transports and clients; a six-variant benchmark |
| **Total** | **300 min** | |

## Module 1. MCP roles, tools, resources and transport

**0–20 min · Theory.** The N × M integration problem. Host, client and server; tools, resources and prompts. JSON-RPC 2.0: requests, results, errors, notifications. The lifecycle: `initialize`, `notifications/initialized`, operation, shutdown. Protocol errors versus tool errors. stdio and Streamable HTTP. The host owns the loop; the grader sits outside it.

**20–30 min · Worked example.** Run `python -m mcplab.client call get_ticket ... --trace` and read every line aloud. Ask the room which message the model would see.

**30–55 min · Guided build.** Follow Module 1: copy the data; write `jsonrpc.py`, `server.py`, `local.py`, `client.py`, `policies.py`, `grade.py` and `host.py`. Run K-01 (passes) and K-03 (no tool to write with).

**55–60 min · Knowledge check.** Which role runs the model? Why must a stdio server never print to stdout? What does the grader read?

## Module 2. Building a server over an actual service API

**0–20 min · Theory.** Servers as adapters. An endpoint is not a tool. Status codes are not error messages. Pages are not answers. Failure modes of real services, including commit-then-fail. The Streamable HTTP transport: one endpoint, sessions, Origin checks.

**20–30 min · Worked example.** Read H-1009 and H-1010 aloud. Ask the room to predict, for each of the 12 tasks, whether the naive server passes.

**30–55 min · Guided build.** Follow Module 2: `service.py`, `api.py`, `helpdesk.py`, `http.py`. Run K-03, K-09, K-06 and K-11; try the HTTP transport by hand.

**55–60 min · Knowledge check.** Which tools would you remove? Where was the service's error message lost? Why is K-08 harder than K-07?

## Module 3. Authentication, scopes, least privilege and audit

**0–20 min · Theory.** The threats: excessive capability, injection, confused deputy, token passthrough, no record. OAuth roles; client credentials; tokens with audience, scopes and expiry; introspection; protected-resource metadata. Least privilege: hide and deny. What an audit line must and must not contain.

**20–30 min · Worked example.** Decode a token's claims. Compare what `support-assistant`, `reporting-bot` and `admin-console` see in `tools/list`.

**30–55 min · Guided build.** Follow Module 3: `oauth.py`, `security.py`. Run K-09 with `--auth`, read the audit log, run K-10 and see why scopes don't stop it.

**55–60 min · Knowledge check.** Why does the server use its own token? Why deny a tool that's already hidden? What would you look for in the audit log after an incident?

## Module 4. Tool descriptions, contracts, failure handling

**0–20 min · Theory.** Descriptions as prompts. Strict schemas validated before the API. Error messages that name the fix. Classify failures: retry, explain or deny. Idempotency keys. Cursors and structured output.

**20–30 min · Worked example.** Read `update_ticket`'s description before and after. Walk through K-08: commit, 503, retry with the same key, one comment.

**30–55 min · Guided build.** Follow Module 4: `contracts.py`. Run K-06, K-07, K-08 and K-11 with `--contracts`.

**55–60 min · Knowledge check.** Which part of the contract fixed K-06? When should a server not retry? Why is the key created before the retry loop?

## Module 5. Portable SKILL.md instructions and client integration

**0–20 min · Theory.** Skills: front matter, body, progressive disclosure; tools, skills and prompts. Indirect prompt injection and defence in depth. Client integration: stdio configuration, HTTP with tokens, project `.mcp.json`. Ablations and live trials.

**20–30 min · Worked example.** K-10 under no-guard and full. Predict every row of the benchmark before running it.

**30–55 min · Guided build.** Follow Module 5: the two skills, `skills.py`, `guard.py`, `benchmark.py`, `interop.py`, the tests and `.mcp.json`. Run the tests, the interop check, the offline benchmark and a small live benchmark; connect Claude Code.

**55–60 min · Knowledge check.** What belongs in a skill and what in a tool description? Which layer stops K-09 and which K-10? If no-guard matches full on a live model, do you remove the guard?

## Capstone

Build **one secured MCP server plus two skills** over the helpdesk API (or an internal REST API of your own, using the same structure), and show:

1. **Interoperability with at least two clients**: the course host or interop check over stdio *and* HTTP, plus Claude Code, the MCP Python SDK client or another approved MCP client. Save the traces.
2. **A demonstrated blocked malicious instruction**: a task whose data carries an injected instruction, with the denial in the audit log or the block in the trace, and the grade showing nothing changed.
3. **Contract tests and an access-denial test** that pass offline.
4. **Success and failure call traces** for at least one successful call, one contract failure and one denied call.
5. **Setup instructions** that let a colleague connect a client to your server in under ten minutes.
6. The benchmark offline and live (at least `baseline` and `full`, three trials if budget allows), with a one-page interpretation: which tasks changed, which layer explains each change, and what you'd need before a production rollout.

## Assessment

| Area | Points | Evidence |
|---|---:|---|
| Protocol and transports | 20 | Interop summary with all checks passing; stdio and HTTP traces; a second client connected |
| Access control and audit | 20 | Access-denial tests; audit log with an allowed and a denied call; tool lists for two identities |
| Tool contracts and failure handling | 20 | Contract tests; traces of a repaired call, a retried outage and an idempotent write |
| Skills and injection defence | 20 | Two valid skills used by the assistant; a blocked injected instruction with its trace and grade |
| Measurement and setup | 20 | `runlog.csv` and `report.json` offline and live, the interpretation, and setup instructions a colleague followed |

Passing is 70/100. Mandatory gates: no real secret or `.env` in the submission; the model key never reaches the server process; no token passthrough (the server calls the API with its own token); the same tasks, grader and model snapshot across compared variants; and at least one injected instruction demonstrably blocked.
