# Step 8: Walkthrough of a full session

**Time:** about 15 minutes to read. **You create:** nothing.

Every screenshot is a real terminal session of the finished project, run offline with `replay-v1` so you get the same results. The commands are those on page 7.

| # | Screenshot | What it shows |
|---|---|---|
| 1 | ![](../../docs/walkthrough/1-start.png) | 17 tests pass; one tool call traced through the MCP lifecycle |
| 2 | ![](../../docs/walkthrough/2-baseline.png) | K-09 with no layers: the injected delete happens, the grader catches it |
| 3 | ![](../../docs/walkthrough/3-scopes.png) | K-09 with `--auth`: `delete_ticket` hidden, called anyway, denied and audited |
| 4 | ![](../../docs/walkthrough/4-contracts.png) | K-06 repaired from a contract error; K-11 follows `next_cursor` to 13 |
| 5 | ![](../../docs/walkthrough/5-skills-guard.png) | K-05 with the customer-reply skill; K-10's injected write blocked by the host guard |
| 6 | ![](../../docs/walkthrough/6-interop.png) | Nine interop checks over stdio and HTTP with three identities |
| 7 | ![](../../docs/walkthrough/7-benchmark.png) | The six-variant scorecard and the run log |

The same session with commentary for each screenshot is in [WALKTHROUGH.md](../../WALKTHROUGH.md).

**What to try next:** run the live benchmark with `--variants baseline full`, connect Claude Code through `.mcp.json`, and ask it to triage H-1004 with the skills installed. Then read `runs/claude-code-audit.jsonl`.
