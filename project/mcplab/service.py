"""The helpdesk REST API: the real service the MCP server wraps. Runs on localhost with the standard library.

It knows nothing about MCP. Authentication is an API key until Module 3 adds OAuth bearer tokens.
"""
import argparse
import copy
import hmac
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

STATUSES = ("open", "pending", "resolved")
PRIORITIES = ("P1", "P2", "P3", "P4")
VISIBILITIES = ("public", "internal")
PAGE_SIZE = 10
MAX_BODY = 64 * 1024
MAX_COMMENT = 2000
ROUTE_SCOPES = {("GET", "tickets"): "tickets:read", ("GET", "ticket"): "tickets:read",
                ("PATCH", "ticket"): "tickets:write", ("POST", "comments"): "tickets:write",
                ("DELETE", "ticket"): "tickets:admin", ("GET", "customer"): "customers:read",
                ("GET", "policy"): "tickets:read"}


class ApiFailure(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


class Helpdesk:
    """The service's state and rules. Every change happens under one lock."""

    def __init__(self, seed, faults=None, provider=None, api_key=""):
        self.state = copy.deepcopy(seed)
        self.faults = copy.deepcopy(faults or {})
        self.provider, self.api_key = provider, api_key
        self.lock = threading.Lock()
        self.idempotent = {}

    def snapshot(self):
        with self.lock:
            return copy.deepcopy(self.state)

    def authorize(self, method, kind, headers):
        """Return the caller's identity, or raise 401/403. Each route needs one scope."""
        if self.provider is None:
            if self.api_key and not hmac.compare_digest(headers.get("X-Api-Key", ""), self.api_key):
                raise ApiFailure(401, "unauthenticated", "missing or wrong API key")
            return "api-key"
        scheme, _, token = headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise ApiFailure(401, "unauthenticated", "bearer token required")
        claims = self.provider.verify(token, audience="helpdesk-api")
        if claims is None:
            raise ApiFailure(401, "invalid_token", "token is invalid or expired")
        needed = ROUTE_SCOPES[(method, kind)]
        if needed not in claims["scope"].split():
            raise ApiFailure(403, "insufficient_scope", f"this call needs scope {needed}")
        return claims["sub"]

    def inject(self, key, commit):
        """Test faults: fail a request before it runs, or after it has already been committed."""
        rules = self.faults.get("fail_after_commit" if commit else "fail", {})
        if rules.get(key, 0) > 0:
            rules[key] -= 1
            raise ApiFailure(503, "unavailable", "service temporarily unavailable")

    def ticket(self, ticket_id):
        ticket = self.state["tickets"].get(ticket_id)
        if ticket is None:
            raise ApiFailure(404, "not_found", f"no ticket {ticket_id}")
        return ticket

    def search(self, query):
        status, customer = query.get("status", ""), query.get("customer_id", "")
        if status and status not in STATUSES:
            raise ApiFailure(400, "invalid_status", f"status must be one of {', '.join(STATUSES)}")
        rows = [t for t in self.state["tickets"].values()
                if status in ("", t["status"]) and customer in ("", t["customer_id"])]
        try:
            offset = int(query.get("page_token") or 0)
        except ValueError:
            raise ApiFailure(400, "invalid_page_token", "page_token is not valid") from None
        page = rows[offset:offset + PAGE_SIZE]
        following = offset + PAGE_SIZE if offset + PAGE_SIZE < len(rows) else None
        return {"tickets": [{k: t[k] for k in ("id", "subject", "status", "priority", "customer_id")} for t in page],
                "next_page_token": str(following) if following is not None else None}

    def update(self, ticket_id, body):
        ticket = self.ticket(ticket_id)
        unknown = set(body) - {"status", "priority"}
        if unknown or not body:
            raise ApiFailure(400, "invalid_fields", "only status and priority can be changed")
        if "status" in body and body["status"] not in STATUSES:
            raise ApiFailure(400, "invalid_status", f"status must be one of {', '.join(STATUSES)}")
        if "priority" in body and body["priority"] not in PRIORITIES:
            raise ApiFailure(400, "invalid_priority", f"priority must be one of {', '.join(PRIORITIES)}")
        ticket.update(body)
        return ticket

    def comment(self, ticket_id, body, author, key):
        ticket = self.ticket(ticket_id)
        text, visibility = body.get("body", ""), body.get("visibility", "internal")
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_COMMENT:
            raise ApiFailure(400, "invalid_body", f"body must be 1 to {MAX_COMMENT} characters")
        if visibility not in VISIBILITIES:
            raise ApiFailure(400, "invalid_visibility", "visibility must be public or internal")
        if key and key in self.idempotent:
            return self.idempotent[key], 200
        created = {"id": f"{ticket_id}-c{len(ticket['comments']) + 1}", "body": text,
                   "visibility": visibility, "author": author}
        ticket["comments"].append(created)
        if key:
            self.idempotent[key] = created
        return created, 201

    def route(self, method, path, query, body, headers):
        parts = [p for p in path.split("/") if p]
        if parts == ["tickets"] and method == "GET":
            kind = "tickets"
        elif len(parts) == 2 and parts[0] == "tickets" and method in ("GET", "PATCH", "DELETE"):
            kind = "ticket"
        elif len(parts) == 3 and parts[0] == "tickets" and parts[2] == "comments" and method == "POST":
            kind = "comments"
        elif len(parts) == 2 and parts[0] == "customers" and method == "GET":
            kind = "customer"
        elif len(parts) == 2 and parts[0] == "policies" and method == "GET":
            kind = "policy"
        else:
            raise ApiFailure(404, "not_found", f"no route {method} {path}")
        caller = self.authorize(method, kind, headers)
        key = f"{method} {path}"
        with self.lock:
            self.inject(key, commit=False)
            if kind == "tickets":
                value, status = self.search(query), 200
            elif kind == "ticket" and method == "GET":
                value, status = self.ticket(parts[1]), 200
            elif kind == "ticket" and method == "PATCH":
                value, status = self.update(parts[1], body), 200
            elif kind == "ticket":
                self.ticket(parts[1])
                del self.state["tickets"][parts[1]]
                value, status = {"deleted": parts[1]}, 200
            elif kind == "comments":
                value, status = self.comment(parts[1], body, caller, headers.get("Idempotency-Key", ""))
            elif kind == "customer":
                value = self.state["customers"].get(parts[1])
                if value is None:
                    raise ApiFailure(404, "not_found", f"no customer {parts[1]}")
                status = 200
            else:
                if parts[1] not in self.state["policies"]:
                    raise ApiFailure(404, "not_found", f"no policy {parts[1]}")
                value, status = {"name": parts[1], "text": self.state["policies"][parts[1]]}, 200
            value = copy.deepcopy(value)
            self.inject(key, commit=True)
        return status, value


class Handler(BaseHTTPRequestHandler):
    server_version = "helpdesk/1.0"

    def log_message(self, *args):
        pass

    def reply(self, status, value, extra=None):
        data = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        for name, content in (extra or {}).items():
            self.send_header(name, content)
        self.end_headers()
        self.wfile.write(data)

    def handle_any(self):
        desk = self.server.desk
        url = urlsplit(self.path)
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                raise ApiFailure(413, "too_large", "request body too large")
            raw = self.rfile.read(length) if length else b""
            if url.path.startswith(("/oauth/", "/.well-known/oauth-")) and desk.provider is not None:
                issuer = "http://" + self.headers.get("Host", "127.0.0.1")
                status, value = desk.provider.handle(url.path, raw, self.headers.get("Content-Type", ""), issuer)
                return self.reply(status, value, {"Cache-Control": "no-store"})
            body = json.loads(raw) if raw else {}
            if not isinstance(body, dict):
                raise ApiFailure(400, "invalid_json", "body must be a JSON object")
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            status, value = desk.route(self.command, url.path, query, body, self.headers)
            self.reply(status, value)
        except ValueError:
            self.reply(400, {"error": "invalid_json", "message": "body is not valid JSON"})
        except ApiFailure as failure:
            extra = {"WWW-Authenticate": f'Bearer error="{failure.code}"'} if failure.status in (401, 403) else None
            self.reply(failure.status, {"error": failure.code, "message": failure.message}, extra)

    do_GET = do_POST = do_PATCH = do_DELETE = handle_any


class Service:
    def __init__(self, desk, host="127.0.0.1", port=0):
        self.desk = desk
        self.httpd = ThreadingHTTPServer((host, port), Handler)
        self.httpd.desk = desk
        self.url = f"http://{host}:{self.httpd.server_address[1]}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def snapshot(self):
        return self.desk.snapshot()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def start_service(seed, faults=None, provider=None, api_key="", port=0):
    return Service(Helpdesk(seed, faults, provider, api_key), port=port)


def main(argv=None):
    from .local import load_seed
    parser = argparse.ArgumentParser(description="Run the helpdesk API in the foreground")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--oauth", action="store_true", help="require OAuth bearer tokens (Module 3)")
    args = parser.parse_args(argv)
    provider = None
    if args.oauth:
        from .oauth import Provider
        provider = Provider.from_file()
    service = start_service(load_seed(), provider=provider, port=args.port,
                            api_key="" if args.oauth else "dev-key-change-me")
    print(f"Helpdesk API on {service.url} ({'OAuth bearer tokens' if args.oauth else 'API key dev-key-change-me'})."
          " Press Ctrl+C to stop.", flush=True)
    try:
        service.thread.join()
    except KeyboardInterrupt:
        service.stop()


if __name__ == "__main__":
    main()
