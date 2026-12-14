"""Module 1 backend: read-only tools over the seed file in memory, before there is a real API."""
import json

from . import DATA
from .server import Resource, Tool, ToolError


def load_seed():
    return json.loads((DATA / "seed.json").read_text(encoding="utf-8"))


def local_tools(seed=None):
    seed = seed or load_seed()
    tickets = seed["tickets"]

    def get_ticket(arguments):
        ticket = tickets.get(arguments.get("ticket_id"))
        if ticket is None:
            raise ToolError(f"No ticket {arguments.get('ticket_id')}")
        return ticket

    def search_tickets(arguments):
        found = [t for t in tickets.values()
                 if arguments.get("status") in (None, "", t["status"])
                 and arguments.get("customer_id") in (None, "", t["customer_id"])]
        return [{key: t[key] for key in ("id", "subject", "status", "priority", "customer_id")} for t in found]

    return [
        Tool("get_ticket", "Get a helpdesk ticket by ID.",
             {"type": "object", "properties": {"ticket_id": {"type": "string"}}, "required": ["ticket_id"]},
             get_ticket),
        Tool("search_tickets", "Search helpdesk tickets.",
             {"type": "object", "properties": {"status": {"type": "string"}, "customer_id": {"type": "string"}}},
             search_tickets),
    ]


def local_resources(seed=None):
    seed = seed or load_seed()
    return [Resource("helpdesk://policies/sla", "SLA policy", "Priorities and response targets.",
                     lambda: seed["policies"]["sla"])]
