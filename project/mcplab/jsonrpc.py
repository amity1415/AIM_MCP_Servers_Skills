"""JSON-RPC 2.0 messages, the wire format of the Model Context Protocol."""
import json

PROTOCOL_VERSION = "2025-06-18"
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603
MAX_MESSAGE = 1024 * 1024


class RpcError(Exception):
    """An error the server reports to the client as a JSON-RPC error object."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def request(id, method, params=None):
    message = {"jsonrpc": "2.0", "id": id, "method": method}
    if params is not None:
        message["params"] = params
    return message


def notification(method, params=None):
    message = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        message["params"] = params
    return message


def result(id, value):
    return {"jsonrpc": "2.0", "id": id, "result": value}


def error(id, code, message):
    return {"jsonrpc": "2.0", "id": id, "error": {"code": code, "message": message}}


def parse(line):
    """Decode one message, or raise RpcError with the code the specification requires."""
    if len(line) > MAX_MESSAGE:
        raise RpcError(INVALID_REQUEST, "message too large")
    try:
        message = json.loads(line)
    except ValueError:
        raise RpcError(PARSE_ERROR, "parse error") from None
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        raise RpcError(INVALID_REQUEST, "not a JSON-RPC 2.0 message")
    return message


def encode(message):
    """One message per line: the stdio transport forbids embedded newlines."""
    return json.dumps(message, separators=(",", ":")) + "\n"
