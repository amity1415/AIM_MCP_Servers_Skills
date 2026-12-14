# Module 3: Authentication, scopes, least privilege and audit

Authentication says **who** is calling; authorization says **what they may do**. In OAuth, a client gets an **access token** from an authorization server; the token carries **scopes** and an **audience** (the API it's for), and the API checks both on every request. **Least privilege** means each identity gets only the scopes its job needs: the support assistant can read and write tickets but not delete them. An MCP server sits between two trust boundaries: callers authenticate *to* it, and it authenticates *to* the API with its **own** credentials. It must never forward a caller's token to the API (token passthrough). An **audit log** records every decision, so you can answer 'who did what' after the fact.

Type or copy each listing into your learner folder in this order. The [learner guide](../implementation/guide/03-module-3-auth-audit.md) has the same code split into smaller blocks, with macOS and Windows commands.

## `mcplab/oauth.py`

A **demo** authorization server, small enough to read in one sitting. It issues and checks signed tokens. In production you'd use your identity provider; the moving parts are the same.

```python
"""A demo OAuth 2.1 authorization server: client credentials, signed tokens with scopes, introspection.

Good enough to learn the moving parts on localhost. In production use your identity provider instead.
"""
import base64
import hashlib
import hmac
import json
import secrets
import time
from urllib.parse import parse_qs

from . import DATA

TOKEN_TTL = 900


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class Provider:
    def __init__(self, clients, signing_key=None, ttl=TOKEN_TTL, clock=time.time):
        self.clients, self.ttl, self.clock = clients, ttl, clock
        self.key = signing_key or secrets.token_bytes(32)

    @classmethod
    def from_file(cls, path=DATA / "clients.json"):
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def authenticate_client(self, client_id, secret):
        client = self.clients.get(client_id)
        digest = hashlib.sha256((secret or "").encode()).hexdigest()
        if client is None or not hmac.compare_digest(digest, client["secret_sha256"]):
            return None
        return client

    def issue(self, client_id, secret, scope, audience):
        """Return (status, body) for a client credentials grant. Scopes can only shrink, never grow."""
        client = self.authenticate_client(client_id, secret)
        if client is None:
            return 401, {"error": "invalid_client"}
        if audience not in client["audiences"]:
            return 400, {"error": "invalid_target", "error_description": f"{client_id} may not call {audience}"}
        requested = scope.split() if scope else client["scopes"]
        if not set(requested) <= set(client["scopes"]):
            return 400, {"error": "invalid_scope", "error_description": "requested scope exceeds the client's grant"}
        now = int(self.clock())
        claims = {"iss": "mcplab-demo", "sub": client_id, "aud": audience, "scope": " ".join(requested),
                  "iat": now, "exp": now + self.ttl, "jti": secrets.token_hex(8)}
        head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
        body = _b64(json.dumps(claims, separators=(",", ":")).encode())
        signature = _b64(hmac.new(self.key, f"{head}.{body}".encode(), hashlib.sha256).digest())
        return 200, {"access_token": f"{head}.{body}.{signature}", "token_type": "Bearer",
                     "expires_in": self.ttl, "scope": claims["scope"]}

    def verify(self, token, audience):
        """The claims of a valid, unexpired token for this audience, or None."""
        try:
            head, body, signature = token.split(".")
            expected = _b64(hmac.new(self.key, f"{head}.{body}".encode(), hashlib.sha256).digest())
            if not hmac.compare_digest(signature, expected):
                return None
            if json.loads(_unb64(head)).get("alg") != "HS256":
                return None
            claims = json.loads(_unb64(body))
        except (ValueError, TypeError):
            return None
        if claims.get("aud") != audience or claims.get("exp", 0) <= self.clock():
            return None
        return claims

    def handle(self, path, raw, content_type, issuer):
        if path == "/.well-known/oauth-authorization-server":
            return 200, {"issuer": issuer, "token_endpoint": issuer + "/oauth/token",
                         "introspection_endpoint": issuer + "/oauth/introspect",
                         "grant_types_supported": ["client_credentials"],
                         "token_endpoint_auth_methods_supported": ["client_secret_post"]}
        form = json.loads(raw or b"{}") if "json" in content_type else \
            {k: v[0] for k, v in parse_qs(raw.decode(errors="replace")).items()}
        if path == "/oauth/token":
            if form.get("grant_type") != "client_credentials":
                return 400, {"error": "unsupported_grant_type"}
            return self.issue(form.get("client_id", ""), form.get("client_secret", ""),
                              form.get("scope", ""), form.get("audience", ""))
        if path == "/oauth/introspect":
            if self.authenticate_client(form.get("client_id", ""), form.get("client_secret", "")) is None:
                return 401, {"error": "invalid_client"}
            claims = self.verify(form.get("token", ""), form.get("audience", ""))
            return 200, ({"active": True, **claims} if claims else {"active": False})
        return 404, {"error": "not_found"}
```

**How it works**

- **`Top of the file`**: **What it does:** imports and a 15-minute token lifetime. Short-lived tokens limit the damage of a leak.
- **`_b64`**: Base64url without padding, as JSON Web Tokens use.
- **`_unb64`**: The reverse.
- **`Provider`**: The authorization server.

## `mcplab/security.py`

The MCP server's side of security: its own credentials, scope checks per tool, the audit log, and token checks for HTTP callers.

```python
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
```

**How it works**

- **`Top of the file`**: **What it does:** the four scopes, where each demo client's secret is read from, and the documented demo values used when `.env` doesn't set them.
- **`SecurityError`**: Raised when authentication can't be completed.
- **`client_secret`**: A demo client's secret: from the environment if set, else the demo value.
- **`client_credentials`**: The server's own identity, from `MCP_CLIENT_ID` and `MCP_CLIENT_SECRET`. The host sets them in the server's environment; they never appear on a command line, where other users of the machine could see them.
- **`_post_form`**: POSTs a form to the provider and turns HTTP errors into `SecurityError`.
- **`obtain_token`**: The client credentials grant: identity, secret and the audience you want a token for.
- **`ScopedControls`**: Least privilege in the server.
- **`bearer_authenticator`**: For the HTTP transport: checks a caller's token by **introspection** at the provider, requires the audience `mcp`, and returns the caller's identity and scopes.
- **`resource_metadata`**: The protected-resource metadata document: which authorization server issues tokens for this server, and which scopes exist. Clients discover it from the `401` response.

## Check and run

macOS and Windows (inside the activated virtual environment):

```bash
python ../check.py 3
```

- The deletion is denied (K-09): `python -m mcplab.host K-09 --auth --out runs/m3-k09 --model replay-v1`
- Read the audit log: `python -c "print(open('runs/m3-k09/audit.jsonl').read())"`
- Scopes don't stop K-10: `python -m mcplab.host K-10 --auth --out runs/m3-k10 --model replay-v1`

## Knowledge check

- Why does the server get its own token for the API instead of using the caller's?
- The tool list already hides `delete_ticket`. Why must the server still check the scope on every call?
- What would you look for in the audit log after a customer complains a ticket vanished?
- Which scope would you give a reporting dashboard, and what would it see in `tools/list`?
