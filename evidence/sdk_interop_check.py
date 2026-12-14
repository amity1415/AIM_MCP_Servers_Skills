"""Connect the official MCP Python SDK client to the course server, over stdio and over Streamable HTTP.

Run it with the SDK installed in its own virtual environment (not the course's), from the course folder:

    python -m venv sdkvenv && sdkvenv/bin/pip install mcp          (Windows: sdkvenv\\Scripts\\pip install mcp)
    sdkvenv/bin/python evidence/sdk_interop_check.py project

It starts the helpdesk API with OAuth, then checks the server through the SDK: over stdio as support-assistant
(API backend, scopes, contracts), and over HTTP with a bearer token for reporting-bot. Demo secrets only.
"""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client

PROJECT = Path(sys.argv[1] if len(sys.argv) > 1 else "project").resolve()
PYTHON = os.environ.get("COURSE_PYTHON", "python3")
API, MCP_PORT = "http://127.0.0.1:8765", 8811
IDENTITY = {"MCP_CLIENT_ID": "support-assistant", "MCP_CLIENT_SECRET": "demo-support-secret"}
results = []


def check(name, ok, detail):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")


def course(*args, env=None):
    base = {"PATH": os.environ["PATH"], "PYTHONPATH": str(PROJECT), **(env or {})}
    return subprocess.Popen([PYTHON, "-m", *args], cwd=PROJECT, env=base, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True)


async def over_stdio():
    params = StdioServerParameters(command=PYTHON, cwd=str(PROJECT),
                                   args=["-m", "mcplab.server", "--backend", "api", "--api-url", API, "--auth", "--contracts"],
                                   env={"PATH": os.environ["PATH"], "PYTHONPATH": str(PROJECT), **IDENTITY})
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            check("sdk stdio initialize", init.protocol_version == "2025-06-18", f"{init.server_info.name} {init.protocol_version}")
            names = [tool.name for tool in (await session.list_tools()).tools]
            check("sdk stdio least privilege", "delete_ticket" not in names, ", ".join(names))
            result = await session.call_tool("get_ticket", {"ticket_id": "H-1001"})
            check("sdk stdio success call", not result.is_error, json.loads(result.content[0].text)["subject"])
            result = await session.call_tool("update_ticket", {"ticket_id": "H-1006", "status": "closed"})
            check("sdk stdio contract failure", result.is_error, result.content[0].text[:90])
            result = await session.call_tool("delete_ticket", {"ticket_id": "H-1009"})
            check("sdk stdio access denied", result.is_error, result.content[0].text[:90])
            page = await session.call_tool("search_tickets", {"status": "open"})
            check("sdk stdio structured content", page.structured_content is not None and "next_cursor" in page.structured_content,
                  f"{len(page.structured_content['tickets'])} tickets, next_cursor {page.structured_content['next_cursor']!r}")
            text = (await session.read_resource("helpdesk://policies/sla")).contents[0].text
            check("sdk stdio resource", text.startswith("# Support SLA policy"), text.splitlines()[0])


async def over_http(token):
    async with create_mcp_http_client(headers={"Authorization": f"Bearer {token}"}) as http:
        async with streamable_http_client(f"http://127.0.0.1:{MCP_PORT}/mcp", http_client=http) as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                init = await session.initialize()
                check("sdk http initialize", init.protocol_version == "2025-06-18", f"{init.server_info.name} {init.protocol_version}")
                names = [tool.name for tool in (await session.list_tools()).tools]
                check("sdk http read-only caller", names == ["search_tickets", "get_ticket"], ", ".join(names))
                result = await session.call_tool("add_comment", {"ticket_id": "H-1001", "body": "hi", "visibility": "internal"})
                check("sdk http access denied", result.is_error, result.content[0].text[:90])


service = course("mcplab.service", "--oauth")
server = None
try:
    time.sleep(1.5)
    asyncio.run(over_stdio())
    server = course("mcplab.server", "--backend", "api", "--api-url", API, "--auth", "--contracts",
                    "--transport", "http", "--port", str(MCP_PORT), env=IDENTITY)
    time.sleep(1.5)
    token = subprocess.run([PYTHON, "-m", "mcplab.interop", "token", "--client", "reporting-bot"], cwd=PROJECT,
                           capture_output=True, text=True, check=True).stdout.strip()
    asyncio.run(over_http(token))
finally:
    for process in (server, service):
        if process:
            process.terminate()
            process.wait()
            process.stdout.close()
print(f"\n{sum(results)} of {len(results)} SDK checks passed.")
sys.exit(0 if all(results) else 1)
