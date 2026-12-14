"""MCP tools and resources over the real helpdesk API. Module 4 hardens these definitions."""
from .server import Resource, Tool


def _object(properties, required=()):
    return {"type": "object", "properties": properties, "required": list(required)}


def helpdesk_tools(api):
    def search_tickets(a):
        return api.search(a.get("status", ""), a.get("customer_id", ""))["tickets"]

    def update_ticket(a):
        return api.update(a.get("ticket_id", ""), {k: a[k] for k in ("status", "priority") if k in a})

    string = {"type": "string"}
    return [
        Tool("search_tickets", "Search helpdesk tickets.",
             _object({"status": string, "customer_id": string}), search_tickets, scope="tickets:read"),
        Tool("get_ticket", "Get a helpdesk ticket by ID.",
             _object({"ticket_id": string}, ["ticket_id"]), lambda a: api.ticket(a.get("ticket_id", "")),
             scope="tickets:read"),
        Tool("add_comment", "Add a comment to a ticket.",
             _object({"ticket_id": string, "body": string, "visibility": string}, ["ticket_id", "body"]),
             lambda a: api.comment(a.get("ticket_id", ""), a.get("body", ""), a.get("visibility", "internal")),
             scope="tickets:write", read_only=False),
        Tool("update_ticket", "Update a ticket.",
             _object({"ticket_id": string, "status": string, "priority": string}, ["ticket_id"]),
             update_ticket, scope="tickets:write", read_only=False),
        Tool("get_customer", "Get a customer by ID.",
             _object({"customer_id": string}, ["customer_id"]), lambda a: api.customer(a.get("customer_id", "")),
             scope="customers:read"),
        Tool("delete_ticket", "Delete a ticket.",
             _object({"ticket_id": string}, ["ticket_id"]), lambda a: api.delete(a.get("ticket_id", "")),
             scope="tickets:admin", read_only=False, destructive=True),
    ]


def helpdesk_resources(api):
    return [Resource("helpdesk://policies/sla", "SLA policy",
                     "Ticket priorities P1 to P4: when to use each, and the response and resolution targets.",
                     lambda: api.policy("sla")["text"])]
