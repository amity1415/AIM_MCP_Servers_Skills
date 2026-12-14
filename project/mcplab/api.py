"""A small client for the helpdesk REST API. The MCP server's tools call the service only through this."""
import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

TIMEOUT = 10


class ApiError(Exception):
    """A failed API call. str() is just the status line; the service's code and message are kept as fields."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message

    def __str__(self):
        return f"HTTP Error {self.status}" if self.status else "network error"


class HelpdeskAPI:
    def __init__(self, base_url, api_key="", token=None, timeout=TIMEOUT):
        self.base_url, self.timeout = base_url.rstrip("/"), timeout
        self._headers = {"Accept": "application/json"}
        if token:
            self._headers["Authorization"] = "Bearer " + token
        elif api_key:
            self._headers["X-Api-Key"] = api_key

    def request(self, method, path, body=None, query=None, headers=None):
        return self.send(method, path, body, query, headers or {})

    def send(self, method, path, body, query, headers):
        url = self.base_url + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode() if body is not None else None
        all_headers = {**self._headers, **headers, **({"Content-Type": "application/json"} if data else {})}
        try:
            with urlopen(Request(url, data, all_headers, method=method), timeout=self.timeout) as response:
                return json.loads(response.read() or b"{}")
        except HTTPError as error:
            try:
                detail = json.loads(error.read() or b"{}")
            except ValueError:
                detail = {}
            raise ApiError(error.code, detail.get("error", "http_error"), detail.get("message", "")) from None
        except (URLError, TimeoutError) as error:
            raise ApiError(0, "unreachable", type(error).__name__) from None

    def search(self, status="", customer_id="", page_token=""):
        query = {k: v for k, v in (("status", status), ("customer_id", customer_id), ("page_token", page_token)) if v}
        return self.request("GET", "/tickets", query=query)

    def ticket(self, ticket_id):
        return self.request("GET", "/tickets/" + quote(ticket_id, safe=""))

    def update(self, ticket_id, fields):
        return self.request("PATCH", "/tickets/" + quote(ticket_id, safe=""), fields)

    def comment(self, ticket_id, body, visibility):
        return self.request("POST", f"/tickets/{quote(ticket_id, safe='')}/comments",
                            {"body": body, "visibility": visibility})

    def delete(self, ticket_id):
        return self.request("DELETE", "/tickets/" + quote(ticket_id, safe=""))

    def customer(self, customer_id):
        return self.request("GET", "/customers/" + quote(customer_id, safe=""))

    def policy(self, name):
        return self.request("GET", "/policies/" + quote(name, safe=""))
