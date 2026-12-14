"""An MCP client: the host side of the protocol. Talks to a server over stdio (here) or HTTP (http.py)."""
import argparse
import json
import os
import subprocess
import sys
import threading

from . import jsonrpc

CLIENT_INFO = {"name": "mcplab-client", "version": "1.0.0"}
REPLY_TIMEOUT = 60


class ClientError(RuntimeError):
    pass


class Client:
    """Protocol logic shared by every transport. Subclasses implement _exchange(message) -> reply or None."""

    def __init__(self, trace=None):
        self.trace = trace or (lambda direction, message: None)
        self.next_id = 0
        self.server_info = None

    def request(self, method, params=None):
        self.next_id += 1
        message = jsonrpc.request(self.next_id, method, params)
        self.trace("send", message)
        reply = self._exchange(message)
        self.trace("recv", reply)
        if reply.get("id") != message["id"]:
            raise ClientError("reply does not match the request id")
        if "error" in reply:
            raise ClientError(f"{reply['error'].get('code')}: {reply['error'].get('message')}")
        return reply["result"]

    def notify(self, method, params=None):
        message = jsonrpc.notification(method, params)
        self.trace("send", message)
        self._exchange(message)

    def initialize(self):
        result = self.request("initialize", {"protocolVersion": jsonrpc.PROTOCOL_VERSION,
                                             "capabilities": {}, "clientInfo": CLIENT_INFO})
        if result.get("protocolVersion") != jsonrpc.PROTOCOL_VERSION:
            raise ClientError(f"unsupported protocol version {result.get('protocolVersion')}")
        self.server_info = result
        self.notify("notifications/initialized")
        return result

    def list_tools(self):
        return self.request("tools/list")["tools"]

    def call_tool(self, name, arguments):
        return self.request("tools/call", {"name": name, "arguments": arguments})

    def list_resources(self):
        return self.request("resources/list")["resources"]

    def read_resource(self, uri):
        return self.request("resources/read", {"uri": uri})["contents"][0]["text"]


class StdioClient(Client):
    """Starts the server as a child process and exchanges one JSON line per message."""

    def __init__(self, command, env=None, trace=None, cwd=None):
        super().__init__(trace)
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, text=True, encoding="utf-8", env=env, cwd=cwd)
        self.stderr = []
        self.drain = threading.Thread(target=self._drain, daemon=True)
        self.drain.start()

    def _drain(self):
        for line in self.process.stderr:
            self.stderr.append(line.rstrip())

    def _exchange(self, message):
        try:
            self.process.stdin.write(jsonrpc.encode(message))
            self.process.stdin.flush()
        except (BrokenPipeError, OSError):
            raise ClientError("server exited: " + " | ".join(self.stderr[-3:])) from None
        if "id" not in message:
            return None
        box = []
        reader = threading.Thread(target=lambda: box.append(self.process.stdout.readline()), daemon=True)
        reader.start()
        reader.join(REPLY_TIMEOUT)
        if not box or not box[0]:
            raise ClientError("no reply from server: " + " | ".join(self.stderr[-3:]))
        return jsonrpc.parse(box[0])

    def close(self):
        """Closing stdin is the stdio transport's shutdown signal; kill only if the server ignores it."""
        if self.process.poll() is None:
            self.process.stdin.close()
            try:
                self.process.wait(5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.drain.join(1)
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            stream.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def server_command(backend="local", api_url="", auth=False, contracts=False, audit=""):
    command = [sys.executable, "-m", "mcplab.server", "--backend", backend]
    if api_url:
        command += ["--api-url", api_url]
    if auth:
        command.append("--auth")
    if contracts:
        command.append("--contracts")
    if audit:
        command += ["--audit", audit]
    return command


def main(argv=None):
    parser = argparse.ArgumentParser(description="Talk to the helpdesk MCP server over stdio")
    parser.add_argument("what", choices=["tools", "resources", "call", "read"])
    parser.add_argument("name", nargs="?", help="tool name for call, URI for read")
    parser.add_argument("arguments", nargs="?", default="{}", help="tool arguments as a JSON object")
    parser.add_argument("--api-url", default="", help="use the REST backend at this URL (Module 2)")
    parser.add_argument("--auth", action="store_true")
    parser.add_argument("--contracts", action="store_true")
    parser.add_argument("--trace", action="store_true", help="print every JSON-RPC message")
    args = parser.parse_args(argv)

    def show(direction, message):
        if args.trace and message is not None:
            print(("-> " if direction == "send" else "<- ") + json.dumps(message), file=sys.stderr)

    command = server_command("api" if args.api_url else "local", args.api_url, args.auth, args.contracts)
    with StdioClient(command, env=dict(os.environ), trace=show) as client:
        client.initialize()
        if args.what == "tools":
            for tool in client.list_tools():
                print(f"{tool['name']}: {tool['description']}")
        elif args.what == "resources":
            for resource in client.list_resources():
                print(f"{resource['uri']}: {resource['description']}")
        elif args.what == "read":
            print(client.read_resource(args.name))
        else:
            result = client.call_tool(args.name, json.loads(args.arguments))
            print(("ERROR " if result["isError"] else "") + result["content"][0]["text"])
            return 1 if result["isError"] else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
