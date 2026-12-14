# High-Level Design

## Problem and scope

A support team wants an AI assistant to work in its helpdesk. The helpdesk already has a REST API. The system exposes that API to AI hosts as an **MCP server**, controls who may do what through it, makes its tools hard to misuse, and teaches the assistant the team's procedures as **skills**. It measures all of this with 12 tasks graded from outside, and proves the server works with more than one client.

The assistant's authority is whatever the server's tools and the identity's scopes allow. It never reaches the API directly, never sees credentials, and can't run commands.

The task set models six problems seen in real integrations: missing procedure, errors the model can't use, a flaky service, a write that commits and then fails, results split over pages, and prompt injection that tries to use the server's power.

## Requirements and acceptance

| ID | Requirement | Acceptance condition |
|---|---|---|
| R1 | Speak MCP correctly | `initialize` negotiates 2025-06-18; JSON-RPC errors use the standard codes; notifications get no reply; tool failures are results with `isError` |
| R2 | Two transports | stdio (child process, one message per line) and Streamable HTTP (one endpoint, sessions, Origin check) serve the same server |
| R3 | Wrap a real API | Tools call the helpdesk REST API through one client; the server holds its own credentials |
| R4 | Authenticate and authorize | OAuth client credentials; tokens with audience, scopes and expiry; scopes only shrink; HTTP callers authenticated by bearer token and introspection; no token passthrough |
| R5 | Least privilege | Tools outside the caller's scopes are hidden *and* denied; the assistant identity has no admin scope |
| R6 | Audit | Every call recorded as JSON: who, what, allow or deny, why, duration, argument hash; never raw arguments or secrets |
| R7 | Tool contracts | Rich descriptions; strict input schemas validated before the API; output schema with structured content; errors that name the fix |
| R8 | Failure handling | Retries with backoff for transient statuses only; idempotency keys on writes; cursors for paged results |
| R9 | Skills | Portable `SKILL.md` folders, validated, listed by name and description, loaded on demand |
| R10 | Injection defence | A host guard blocks writes to records the person didn't name; scopes block actions the identity lacks |
| R11 | Interoperability | Nine checks over two transports and three identities; works with the MCP Python SDK client and Claude Code |
| R12 | Measure | 12 tasks × 6 variants × trials; independent grader; run-by-run log; input hashes in the report |
| R13 | Keep secrets out | The model key never reaches the server; client secrets only in the server's environment; `.env` never committed |

## Architecture

```mermaid
flowchart LR
    P[Person's request] --> H[Host: host.py]
    H -->|context: request, tools, resources, skills, history| M[Model: OpenAI strict schema or replay-v1]
    M -->|call_tool / read_resource / load_skill / answer| H
    H --> GD[Host guard]
    H --> SK[(skills/*/SKILL.md)]
    GD --> C[MCP client: stdio or HTTP]
    C <-->|JSON-RPC| S[MCP server: server.py]
    S --> SC[Scoped controls + audit log]
    S --> CT[Contracts: validate, retry, idempotency, pages]
    CT --> API[Helpdesk REST API: service.py]
    OA[Demo OAuth provider] -.token.-> S
    OA -.introspect.-> S
    API --> DB[(Helpdesk state)]
    DB --> G[Independent grader]
    T[Task set] --> G
    G --> R[report.json, runlog.csv, scorecard]
    CC[Claude Code / SDK client] <-->|stdio or HTTP| S
```

## Main flows

1. **Run a task:** start a fresh API (with OAuth and the task's faults), start the server as a child process with only the variables it needs, `initialize`, list tools and resources, loop up to 12 steps, snapshot the helpdesk, stop everything, grade.
2. **Tool call:** the host guard checks the target; the client sends `tools/call`; the server checks scope (deny → audit and `isError`), validates arguments against the contract, calls the API with retries and an idempotency key, and records the call.
3. **HTTP caller:** POST `/mcp` with a bearer token → Origin check → introspection (audience `mcp`) → session → the caller's scopes ∩ the server's.
4. **Skill:** the model sees names and descriptions; `load_skill` returns the body; it follows the procedure with the same tools.
5. **Benchmark:** every task under every variant in parallel, graded, written to the report and run log.

## Trade-offs and limits

- **Synthetic service.** Small and deterministic so faults reproduce. Real APIs are larger; the adapter pattern, scopes, contracts and tests transfer.
- **Demo OAuth provider.** Client credentials only, HMAC-signed tokens, secrets hashed in a file. Production uses an identity provider with asymmetric keys, and the authorization-code flow with PKCE for people.
- **JSON replies only over HTTP.** No server-sent events or server-initiated messages; enough for tools and resources.
- **The guard trusts ticket IDs in the request.** It can't stop an injection that targets the ticket the person named; scopes, review and human confirmation cover that.
- **The replay stand-in is recorded behaviour.** It always obeys injections, which is a worst case; only live runs measure a model.
