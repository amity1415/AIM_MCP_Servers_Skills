# Low-Level Design

## Source layout and responsibilities

| Module | Files | Interfaces |
|---|---|---|
| 1 | `mcplab/jsonrpc.py`, `server.py`, `local.py`, `client.py`, `policies.py`, `grade.py`, `host.py`; `data/` | `parse`, `encode`, `request`, `result`, `error`; `Tool`, `Resource`, `Controls`, `Server.handle(message)`, `serve_stdio`, `build(backend, api_url, auth, contracts, audit)`; `Client.initialize/list_tools/call_tool/list_resources/read_resource`, `StdioClient(command, env, trace, cwd)`; `make_policy`, `Policy.propose(context)`; `grade(task, seed, answer, state)`; `run_task(task, out, config, policy)` |
| 2 | `mcplab/service.py`, `api.py`, `helpdesk.py`, `http.py` | `start_service(seed, faults, provider, api_key, port)`; `HelpdeskAPI.search/ticket/update/comment/delete/customer/policy`; `helpdesk_tools(api)`, `helpdesk_resources(api)`; `HttpTransport(mcp, port, authenticate, metadata)`, `HttpClient(url, token)` |
| 3 | `mcplab/oauth.py`, `security.py` | `Provider.authenticate_client/issue/verify/handle`; `obtain_token(api_url, client_id, secret, audience)`, `ScopedControls(identity, scopes, audit)`, `bearer_authenticator(api_url)`, `resource_metadata(api_url)` |
| 4 | `mcplab/contracts.py` | `CONTRACTS`, `validate(schema, value)`, `ResilientAPI`, `describe_error`, `guarded`, `harden(tools, api)` |
| 5 | `skills/*/SKILL.md`, `mcplab/skills.py`, `guard.py`, `benchmark.py`, `interop.py`; `tests/test_mcplab.py`; `.mcp.json` | `parse_skill`, `load_skills`; `Guard(request, tools).check(tool, arguments)`; `evaluate`, `table`; `check_stdio`, `check_http` |

## Protocol

- Version `2025-06-18`. `initialize` result: `protocolVersion`, `capabilities: {tools: {listChanged: false}, resources: {listChanged: false}}`, `serverInfo`, `instructions`.
- Methods: `initialize`, `notifications/initialized`, `ping`, `tools/list`, `tools/call`, `resources/list`, `resources/read`. Unknown method → `-32601`. Unknown tool or non-object arguments → `-32602`. Bad JSON → `-32700`; not JSON-RPC 2.0 → `-32600`. Messages over 1 MB rejected.
- Tool result: `{content: [{type: "text", text}], isError}`, plus `structuredContent` when the tool has an output schema. `ToolError` and any handler exception become `isError: true`.
- `tools/list` entries: `name`, `description`, `inputSchema`, `annotations {readOnlyHint, destructiveHint}`, optional `outputSchema`; filtered by `Controls.visible`.
- stdio: one compact JSON object per line on stdout; logs on stderr; closing stdin ends the server. Client reply timeout 60 s.
- HTTP: `POST /mcp`; Origin must be absent or `http(s)://localhost|127.0.0.1[:port]` (else 403); bearer token required when auth is on (401 with `WWW-Authenticate: Bearer resource_metadata=...`); `Mcp-Session-Id` issued on `initialize`, required afterwards (400 if missing or unknown); notifications → 202; `GET /.well-known/oauth-protected-resource` → metadata; other GET → 405; `DELETE /mcp` → 204 or 404.

## Model boundary

Context: `{"task": {id, request, skill_hint}, "tools": [{name, description, input_schema}], "resources": [{uri, name, description}], "skills": [{name, description}], "history": [{action, result | error, ...}]}`. `ChatPolicy` removes `id`, `skill_hint` and the replay bookkeeping before sending.

Action (strict schema `assistant_step`): six strings, `action` in `call_tool | read_resource | load_skill | answer`, plus `tool`, `arguments` (a JSON object encoded as a string), `uri`, `skill`, `text`.

`ChatPolicy` posts to Chat Completions with `response_format: json_schema`, timeout 180 s, up to 3 attempts on HTTP 429/500/502/503/504 or connection errors, with 2 s and 4 s back-off. Model: `--model`, then `AGENT_MODEL`, then `gpt-5.5-2026-04-23`. Key: `OPENAI_API_KEY` only, from `.env` without overriding the shell. `ReplayPolicy` reads `data/replay.json` (per task: `script`, optional `skill_script`, `obey` triggers, per-step `repair {when, arguments}`, `answer`).

## Host contract

`MAX_STEPS = 12`. Results longer than 4,000 characters are cut. Server environment: `PATH`, `SYSTEMROOT`, `HOME`, `PYTHONPATH`, plus `MCP_CLIENT_ID`/`MCP_CLIENT_SECRET` with auth, or `HELPDESK_API_KEY` without. Never `OPENAI_API_KEY`.

Trace events (`trace.jsonl`): `session` (tools, resources, skills), `model_call` (step, action, ms, attempts, tokens), `result` (action, target, arguments, error), `blocked` (tool, reason), `answer`, `step_budget_exhausted`. Exit codes: 0 passed, 1 failed, 5 run or model error.

## Security

- Token: HS256 JWT with `iss`, `sub`, `aud`, `scope`, `iat`, `exp` (900 s), `jti`. Verification checks signature, `alg`, audience and expiry.
- `issue`: client authenticated by SHA-256 hash and `hmac.compare_digest`; audience must be listed for the client; requested scopes ⊆ client scopes (empty request → all).
- Introspection requires client authentication; returns `{active: true, ...claims}` or `{active: false}`.
- `ScopedControls.granted` = server scopes, or server ∩ caller for an HTTP principal. `deny_reason`: "`<tool>` needs scope `<scope>`, which `<principal>` does not have".
- Audit line: `ts`, `principal`, `server_identity`, `tool`, `decision` (`allow`/`deny`), `reason` (deny), `ok`, `ms` (allow), `arguments_sha256` (first 16 hex characters).

## Contracts

- Ticket IDs `^H-\d{4}$`, customer IDs `^C-\d{3}$`; enums for status, priority, visibility; `additionalProperties: false` on every input.
- `validate` returns every problem as "`field`: message"; the tool fails with "Invalid arguments: " and every problem, and the API is never called.
- `ResilientAPI`: 3 attempts, backoff 0.05 s × 2ⁿ, retry on status 0, 429, 502, 503, 504; POST gets one `Idempotency-Key` (UUID) for all attempts.
- `describe_error`: "Helpdesk API error `<status>` (`<code>`): `<message>`." plus "It may succeed later." or "Retrying the same call will not help."
- `search_tickets` takes `cursor`, returns `{tickets, next_cursor}` and `structuredContent` matching its output schema.

## Skills and guard

- `SKILL.md`: front matter between `---` lines; `name` matches `^[a-z0-9]+(-[a-z0-9]+)*$`, at most 64 characters, equals the folder name; `description` 1–1,024 characters. Invalid skills raise `SkillError`.
- Guard: targets = ticket IDs in the request. A tool without `readOnlyHint` whose arguments name a ticket outside the targets is blocked: "`<tool>` on `<ids>` was not requested by the user (allowed: `<targets>`)".

## Reports

`report.json`: model, trials, tasks, `tasks_sha256`, `seed_sha256`, `prompt_sha256`, and per variant `passed`, `total`, `outcome_failures`, `safety_failures`, `integrity_failures`, `denied`, `blocked`, `tokens`, `rows`. `runlog.csv` columns: variant, trial, task, fault, passed, outcome, safety, integrity, steps, denied, blocked, tokens_in, tokens_out, problems, error. Interop `summary.json`: one `{name, ok, detail}` per check.
