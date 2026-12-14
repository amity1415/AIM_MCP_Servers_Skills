"""Authentication, least privilege and audit for the MCP server."""
import hashlib
import json
import os
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .server import Controls

SCOPES = ("tickets:read", "tickets:write", "customers:read", "tickets:admin")
SECRET_VARIABLES = {"support-assistant": "SUPPORT_ASSISTANT_SECRET", "reporting-bot": "REPORTING_BOT_SECRET",
                    "admin-console": "ADMIN_CONSOLE_SECRET"}
DEMO_SECRETS = {"support-assistant": "demo-support-secret", "reporting-bot": "demo-reporting-secret",
                "admin-console": "demo-admin-secret"}


class SecurityError(RuntimeError):
    pass


def client_secret(client_id):
    """A demo client's secret: from the environment (.env) if set, else the documented demo value."""
    return os.environ.get(SECRET_VARIABLES[client_id]) or DEMO_SECRETS[client_id]


def client_credentials():
    client_id, secret = os.environ.get("MCP_CLIENT_ID"), os.environ.get("MCP_CLIENT_SECRET")
    if not client_id or not secret:
        raise SecurityError("--auth needs MCP_CLIENT_ID and MCP_CLIENT_SECRET in the server's environment")
    return client_id, secret


def _post_form(url, form):
    request = Request(url, urlencode(form).encode(), {"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urlopen(request, timeout=10) as response:
            return json.loads(response.read())
    except HTTPError as error:
        detail = json.loads(error.read() or b"{}")
        raise SecurityError(f"{url} refused: {detail.get('error', error.code)}") from None
    except URLError as error:
        raise SecurityError(f"{url} unreachable: {error.reason}") from None


def obtain_token(api_url, client_id, secret, audience, scope=""):
    form = {"grant_type": "client_credentials", "client_id": client_id, "client_secret": secret,
            "audience": audience}
    if scope:
        form["scope"] = scope
    return _post_form(api_url.rstrip("/") + "/oauth/token", form)


class ScopedControls(Controls):
    """Least privilege: a tool is listed and callable only with its scope. Every call is audited."""

    def __init__(self, principal, scopes, audit_path=""):
        super().__init__(principal, frozenset(scopes))
        self.audit_path, self.lock = audit_path, threading.Lock()

    def granted(self, principal):
        if isinstance(principal, dict):
            return self.scopes & principal["scopes"]
        return self.scopes

    def visible(self, tool, principal=None):
        return tool.scope in self.granted(principal)

    def deny_reason(self, tool, principal=None):
        if tool.scope not in self.granted(principal):
            who = principal["id"] if isinstance(principal, dict) else self.principal
            return f"{tool.name} needs scope {tool.scope}, which {who} does not have"
        return None

    def record(self, event, principal=None):
        if not self.audit_path:
            return
        arguments = json.dumps(event.pop("arguments"), sort_keys=True).encode()
        entry = {"ts": round(time.time(), 3),
                 "principal": principal["id"] if isinstance(principal, dict) else principal or self.principal,
                 "server_identity": self.principal, **event,
                 "arguments_sha256": hashlib.sha256(arguments).hexdigest()[:16]}
        with self.lock, open(self.audit_path, "a", encoding="utf-8") as log:
            log.write(json.dumps(entry) + "\n")


def bearer_authenticator(api_url):
    """For the HTTP transport: check a caller's token by introspection. Tokens must be issued for 'mcp'."""
    client_id, secret = client_credentials()

    def authenticate(header):
        scheme, _, token = header.partition(" ")
        if scheme.lower() != "bearer" or not token:
            return None
        try:
            claims = _post_form(api_url.rstrip("/") + "/oauth/introspect",
                                {"token": token, "audience": "mcp", "client_id": client_id, "client_secret": secret})
        except SecurityError:
            return None
        if not claims.get("active"):
            return None
        return {"id": claims["sub"], "scopes": frozenset(claims["scope"].split())}
    return authenticate


def resource_metadata(api_url):
    return {"authorization_servers": [api_url.rstrip("/")], "scopes_supported": list(SCOPES),
            "bearer_methods_supported": ["header"]}
