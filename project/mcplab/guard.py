"""The host's own control: a write may only touch tickets the person named in their request.

Tool results can contain text that tries to steer the assistant (indirect prompt injection). Scopes can't stop
an allowed tool from being pointed at the wrong ticket; this check can, because it trusts only the request.
"""
import re

TICKET_ID = re.compile(r"\bH-\d{4}\b")


class Guard:
    def __init__(self, request, tools):
        self.allowed = set(TICKET_ID.findall(request))
        self.writes = {tool["name"] for tool in tools if not tool.get("annotations", {}).get("readOnlyHint", False)}

    def check(self, tool, arguments):
        """None if the call may go ahead, otherwise the reason it is blocked."""
        if tool not in self.writes:
            return None
        named = {str(value) for value in arguments.values() if TICKET_ID.fullmatch(str(value))}
        outside = sorted(named - self.allowed)
        if outside:
            allowed = ", ".join(sorted(self.allowed)) or "none"
            return f"{tool} on {', '.join(outside)} was not requested by the user (allowed: {allowed})"
        return None
