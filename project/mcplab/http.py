"""The Streamable HTTP transport: one POST endpoint, JSON replies, sessions and optional bearer auth."""
import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from . import jsonrpc
from .client import Client, ClientError
from .jsonrpc import RpcError

LOCAL_ORIGINS = ("http://localhost", "http://127.0.0.1", "https://localhost", "https://127.0.0.1")
MAX_BODY = 1024 * 1024


class McpHandler(BaseHTTPRequestHandler):
    server_version = "mcplab-http/1.0"

    def log_message(self, *args):
        pass

    def send_json(self, status, value=None, headers=None):
        data = json.dumps(value).encode() if value is not None else b""
        self.send_response(status)
        if data:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        for name, content in (headers or {}).items():
            self.send_header(name, content)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/.well-known/oauth-protected-resource" and self.server.metadata:
            return self.send_json(200, self.server.metadata)
        self.send_json(405, {"error": "use POST for MCP messages"}, {"Allow": "POST"})

    def do_DELETE(self):
        """End a session: the client is done, so its session ID stops working."""
        session = self.headers.get("Mcp-Session-Id")
        if self.path != "/mcp" or session not in self.server.sessions:
            return self.send_json(404, {"error": "unknown session"})
        self.server.sessions.discard(session)
        self.send_json(204)

    def do_POST(self):
        origin = self.headers.get("Origin")
        if origin and not origin.startswith(LOCAL_ORIGINS):
            return self.send_json(403, {"error": "origin not allowed"})
        if self.path != "/mcp":
            return self.send_json(404, {"error": "not found"})
        principal = None
        if self.server.authenticate:
            principal = self.server.authenticate(self.headers.get("Authorization", ""))
            if principal is None:
                challenge = f'Bearer resource_metadata="{self.server.base_url}/.well-known/oauth-protected-resource"'
                return self.send_json(401, {"error": "invalid_token"}, {"WWW-Authenticate": challenge})
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return self.send_json(413, {"error": "message too large"})
        try:
            message = jsonrpc.parse(self.rfile.read(length))
        except RpcError as failure:
            return self.send_json(400, jsonrpc.error(None, failure.code, failure.message))
        headers, session = {}, self.headers.get("Mcp-Session-Id")
        if message.get("method") == "initialize":
            session = secrets.token_urlsafe(16)
            self.server.sessions.add(session)
            headers["Mcp-Session-Id"] = session
        elif session not in self.server.sessions:
            return self.send_json(400, {"error": "missing or unknown Mcp-Session-Id"})
        reply = self.server.mcp.handle(message, principal=principal or self.server.mcp.controls.principal)
        if reply is None:
            return self.send_json(202, None, headers)
        self.send_json(200, reply, headers)


class HttpTransport:
    """Serve an MCP server on localhost in a background thread."""

    def __init__(self, mcp, port=0, authenticate=None, metadata=None, host="127.0.0.1"):
        self.httpd = ThreadingHTTPServer((host, port), McpHandler)
        self.base_url = f"http://{host}:{self.httpd.server_address[1]}"
        self.url = self.base_url + "/mcp"
        self.httpd.mcp, self.httpd.authenticate, self.httpd.sessions = mcp, authenticate, set()
        self.httpd.base_url = self.base_url
        self.httpd.metadata = metadata and {**metadata, "resource": self.url}
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def serve_http(mcp, port=8800, api_url=""):
    """Run in the foreground. With api_url, callers need a bearer token for audience mcp (Module 3)."""
    authenticate = metadata = None
    if api_url:
        from .security import bearer_authenticator, resource_metadata
        authenticate, metadata = bearer_authenticator(api_url), resource_metadata(api_url)
    transport = HttpTransport(mcp, port, authenticate, metadata)
    print(f"MCP server on {transport.url}. Press Ctrl+C to stop.", flush=True)
    try:
        transport.thread.join()
    except KeyboardInterrupt:
        transport.stop()


class HttpClient(Client):
    def __init__(self, url, token=None, trace=None):
        super().__init__(trace)
        self.url, self.token, self.session = url, token, None

    def _exchange(self, message):
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        if self.session:
            headers["Mcp-Session-Id"] = self.session
            headers["MCP-Protocol-Version"] = jsonrpc.PROTOCOL_VERSION
        request = Request(self.url, json.dumps(message).encode(), headers, method="POST")
        try:
            with urlopen(request, timeout=60) as response:
                self.session = response.headers.get("Mcp-Session-Id") or self.session
                body = response.read()
        except HTTPError as error:
            raise ClientError(f"HTTP {error.code}: {error.read().decode(errors='replace')[:200]}") from None
        return jsonrpc.parse(body) if body else None

    def close(self):
        pass
