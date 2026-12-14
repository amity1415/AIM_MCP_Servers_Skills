# Build MCP Servers and Agent Skills

**5 hours · backend and platform engineers.** Expose a real service to AI hosts safely. You build a Model Context Protocol server over a helpdesk REST API, secure it with OAuth scopes, least privilege and an audit log, harden its tools with contracts and failure handling, and teach the assistant your team's procedures with portable `SKILL.md` skills. A support assistant does 12 tasks through it, graded from outside, and the same server works over stdio and HTTP with the MCP Python SDK and Claude Code.

**New to MCP?** Read [MCP-SKILLS-THEORY.md](MCP-SKILLS-THEORY.md) first: the ideas from zero, with a glossary, myths, check questions and a 30-minute teaching plan. Present it with [MCP-Skills-Theory-Deck.pptx](MCP-Skills-Theory-Deck.pptx); each section of the page is marked with its slide number. Then read [PROJECT-EXPLAINED.md](PROJECT-EXPLAINED.md): the service, every task, what the grader checks and what each file adds.

**Start building with [implementation/README.md](implementation/README.md):** a beginner, step-by-step guide that builds the whole project module by module in `implementation/learner-mcplab`, with macOS and Windows commands, a progress checker and a comparator.

| Module | You build | Learner can demonstrate |
|---|---|---|
| [1. MCP roles, tools, resources and transport](code-along/01-mcp-basics.md) | JSON-RPC, an MCP server and stdio client, two tools and a resource, the model boundary, an independent grader, the host | The handshake in a trace; a graded assistant on 12 tasks |
| [2. Building a server over an actual service API](code-along/02-service-api.md) | A helpdesk REST API, its client, six tools, the Streamable HTTP transport | Writes through MCP; a measured baseline of 4/12 and why the rest fail |
| [3. Authentication, scopes, least privilege and audit](code-along/03-auth-audit.md) | A demo OAuth provider, server credentials, scope checks, bearer auth over HTTP, an audit log | An injected delete denied and audited |
| [4. Tool descriptions, contracts, failure handling](code-along/04-contracts.md) | Descriptions, strict schemas, validation, retries, idempotency keys, pagination, structured output | A repaired call, a survived outage, one comment not two, every page counted |
| [5. Portable SKILL.md instructions and client integration](code-along/05-skills-clients.md) | Two skills, a host guard, interop checks, Claude Code configuration, tests, a six-variant benchmark | 12/12 against 4/12, every layer justified; 9/9 interop checks |

Also in this repository: the [course plan and assessment](COURSE.md), the [project brief](PROJECT-BRIEF.md), the [high-level](HLD.md) and [low-level](LLD.md) designs, the [build guide](BUILD.md), the learner [checklist](STEP-BY-STEP.md), the [video recording script](VIDEO-SCRIPT.md), a [walkthrough with screenshots](WALKTHROUGH.md), [verified results](evidence/VERIFICATION.md), the [teaching deck](MCP-Skills-Teaching-Deck.pptx) and the [theory deck](MCP-Skills-Theory-Deck.pptx).

## Run the finished reference

Use Python 3.12. No packages are needed.

**macOS** (Terminal)
```bash
cd project
python3.12 -m unittest discover -s tests -v
python3.12 -m mcplab.interop check --out runs/interop
python3.12 -m mcplab.benchmark --out runs/offline --model replay-v1
cp .env.example .env        # then add your key after OPENAI_API_KEY=
python3.12 -m mcplab.host K-09 --auth --contracts --guard --skills --out runs/k09
python3.12 -m mcplab.benchmark --out runs/live-small --variants baseline full
```

**Windows** (PowerShell)
```powershell
cd project
py -3.12 -m unittest discover -s tests -v
py -3.12 -m mcplab.interop check --out runs/interop
py -3.12 -m mcplab.benchmark --out runs/offline --model replay-v1
Copy-Item .env.example .env        # then add your key after OPENAI_API_KEY=
py -3.12 -m mcplab.host K-09 --auth --contracts --guard --skills --out runs/k09
py -3.12 -m mcplab.benchmark --out runs/live-small --variants baseline full
```

The tests, the interop check and the offline benchmark need no key. `--model replay-v1` works on every host and benchmark command. Use a fresh `--out` folder for each run. To connect Claude Code, see [Module 5](implementation/guide/05-module-5-skills-clients.md).

The OAuth client secrets in `.env.example` are **demo values** for the course's local provider only. Never reuse them, and never put real secrets in this repository.
