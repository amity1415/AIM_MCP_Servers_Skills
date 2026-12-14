# Implementation: build the whole project yourself, step by step

**Start here.** This folder is where you build the MCP Servers and Agent Skills project from an empty folder, one module at a time. When you finish, your folder `implementation/learner-mcplab` is a working replica of the finished reference in `project/`, and a checker and a comparator prove it.

The guides assume **no prior setup**: they show what to install, which folder to open, what to type in which file, which command to run and what you should see. Every terminal command is given for **macOS** and for **Windows (PowerShell)**.

---

## What's in this folder

```text
MCP-Servers-Agent-Skills/               the course folder
├── project/                            the finished answer key: read it, never edit it
├── build_stage.py                      emergency helper: copies one module's reference files
└── implementation/                     ← you are here
    ├── README.md                       this page
    ├── check.py                        the progress checker (run it after every module)
    ├── compare.py                      the comparator: your finished build vs project/
    ├── guide/
    │   ├── 00-setup.md                 install Python + VS Code, create your workspace
    │   ├── 01-module-1-mcp-basics.md
    │   ├── 02-module-2-service-api.md
    │   ├── 03-module-3-auth-audit.md
    │   ├── 04-module-4-contracts.md
    │   ├── 05-module-5-skills-clients.md
    │   ├── 06-finish-and-compare.md
    │   ├── 07-run-the-finished-project.md
    │   ├── 08-walkthrough.md
    │   ├── COMMANDS-macOS-vs-Windows.md
    │   └── TROUBLESHOOTING.md
    └── learner-mcplab/               ← YOUR CODE goes here (you create it in Step 0)
```

## The route

| # | Guide | Time | You create | At the end you can… |
|---|---|---|---|---|
| 0 | [Setup](guide/00-setup.md) | 30–45 min | the workspace and virtual environment | run Python in VS Code |
| 1 | [MCP roles, tools, resources and transport](guide/01-module-1-mcp-basics.md) | 60 min | `data/`*, `jsonrpc.py`, `server.py`, `local.py`, `client.py`, `policies.py`, `grade.py`, `host.py` | trace the protocol; grade an assistant on any task |
| 2 | [Building a server over an actual service API](guide/02-module-2-service-api.md) | 60 min | `service.py`, `api.py`, `helpdesk.py`, `http.py` | write through MCP over a real API, on two transports |
| 3 | [Authentication, scopes, least privilege and audit](guide/03-module-3-auth-audit.md) | 60 min | `oauth.py`, `security.py` | deny and audit an injected delete |
| 4 | [Tool descriptions, contracts, failure handling](guide/04-module-4-contracts.md) | 60 min | `contracts.py` | repair calls, survive outages, write once, read every page |
| 5 | [Portable SKILL.md instructions and client integration](guide/05-module-5-skills-clients.md) | 60 min | two skills, `skills.py`, `guard.py`, `benchmark.py`, `interop.py`, tests, `.mcp.json` | block injections; benchmark; connect Claude Code |
| 6 | [Finish and compare](guide/06-finish-and-compare.md) | 15 min | nothing | prove your project matches the original |
| 7 | [Run the finished project](guide/07-run-the-finished-project.md) | 20 min | nothing | use every command, live and offline |
| 8 | [Walkthrough](guide/08-walkthrough.md) | 15 min to read | nothing | see a full session, with screenshots |

\* copied from `project/`, not typed: the helpdesk seed, the tasks, the demo OAuth clients and the recorded sessions must be byte-for-byte identical so your results are comparable.

**Teaching or want the deeper why?** Every module page opens with *Teaching notes for this module* and has **🎓 Explain it** boxes between the code blocks: the reasoning and questions to ask the room. The background is in [MCP-SKILLS-THEORY.md](../MCP-SKILLS-THEORY.md) (with a matching theory deck) and [PROJECT-EXPLAINED.md](../PROJECT-EXPLAINED.md).

## How every module works

1. **Read** the idea (a few short paragraphs).
2. **Type** each file, block by block. Under every block is a plain-English explanation; each file ends with a *Show the complete file* section.
3. **Check** your files (same command on Mac and Windows, from inside `learner-mcplab`):
   ```bash
   python ../check.py 1
   ```
   It shows `[ OK ]` or `[FAIL]` for every file, with the first line that differs, then runs the module offline. It needs no API key and never reads `.env`.
4. **Run** the module's commands, offline first, then live.
5. **Reflect** on the questions before moving on.

## The three rules

1. **Type your code only in `implementation/learner-mcplab`.** Never edit anything in `project/`.
2. **Run every command from inside `learner-mcplab`**, with `(.venv)` at the start of the prompt.
3. **Never share your `.env` file** or paste your API key anywhere except into `.env`.

## How this relates to the other course files

- The [video recording script](../VIDEO-SCRIPT.md) uses exactly this folder and file order.
- The [code-along chapters](../code-along/01-mcp-basics.md) have the same code as whole listings, for instructors.
- [STEP-BY-STEP.md](../STEP-BY-STEP.md) and [BUILD.md](../BUILD.md) are shorter checklists of the same build.
- [COURSE.md](../COURSE.md) has the module plan, the capstone and the assessment.

**Begin with [Step 0: Setup](guide/00-setup.md).**
