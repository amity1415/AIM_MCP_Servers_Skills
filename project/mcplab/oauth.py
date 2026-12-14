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
