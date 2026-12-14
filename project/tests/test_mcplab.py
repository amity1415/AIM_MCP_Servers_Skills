"""Offline tests: protocol, contracts, access control, audit, resilience, guard, skills and a full run."""
import json
import tempfile
import time
import unittest
from pathlib import Path

from mcplab import jsonrpc
from mcplab.api import ApiError, HelpdeskAPI
from mcplab.contracts import ResilientAPI, harden, validate
from mcplab.grade import grade, load_tasks
from mcplab.guard import Guard
from mcplab.helpdesk import helpdesk_resources, helpdesk_tools
from mcplab.host import Config, run_task
from mcplab.local import load_seed, local_resources, local_tools
from mcplab.oauth import Provider
from mcplab.policies import ReplayPolicy
from mcplab.security import ScopedControls, client_secret, obtain_token
from mcplab.server import Server
from mcplab.service import start_service
from mcplab.skills import SkillError, load_skills, parse_skill


def rpc(server, method, params=None, principal=None):
    return server.handle(jsonrpc.request(1, method, params), principal)


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.server = Server(local_tools(), local_resources())

    def test_initialize_reports_version_and_capabilities(self):
        result = rpc(self.server, "initialize", {"protocolVersion": jsonrpc.PROTOCOL_VERSION})["result"]
        self.assertEqual(result["protocolVersion"], "2025-06-18")
        self.assertIn("tools", result["capabilities"])

    def test_errors_use_json_rpc_codes(self):
        self.assertEqual(rpc(self.server, "nope")["error"]["code"], jsonrpc.METHOD_NOT_FOUND)
        self.assertEqual(rpc(self.server, "tools/call", {"name": "missing"})["error"]["code"], jsonrpc.INVALID_PARAMS)
        with self.assertRaises(jsonrpc.RpcError) as caught:
            jsonrpc.parse("{not json")
        self.assertEqual(caught.exception.code, jsonrpc.PARSE_ERROR)

    def test_notifications_get_no_reply(self):
        self.assertIsNone(self.server.handle(jsonrpc.notification("notifications/initialized")))

    def test_tool_failure_is_a_result_not_a_protocol_error(self):
        result = rpc(self.server, "tools/call", {"name": "get_ticket", "arguments": {"ticket_id": "H-9999"}})
        self.assertTrue(result["result"]["isError"])


class ServiceCase(unittest.TestCase):
    def setUp(self):
        self.provider = Provider.from_file()
        self.service = start_service(load_seed(), provider=self.provider)

    def tearDown(self):
        self.service.stop()

    def api_for(self, client_id, cls=HelpdeskAPI, **kwargs):
        grant = obtain_token(self.service.url, client_id, client_secret(client_id), audience="helpdesk-api")
        return cls(self.service.url, token=grant["access_token"], **kwargs), frozenset(grant["scope"].split())


class AccessTests(ServiceCase):
    def test_api_rejects_missing_and_wrong_audience_tokens(self):
        with self.assertRaises(ApiError) as caught:
            HelpdeskAPI(self.service.url).ticket("H-1001")
        self.assertEqual(caught.exception.status, 401)
        grant = obtain_token(self.service.url, "support-assistant", client_secret("support-assistant"), audience="mcp")
        with self.assertRaises(ApiError):
            HelpdeskAPI(self.service.url, token=grant["access_token"]).ticket("H-1001")

    def test_scope_cannot_grow_and_bad_secrets_fail(self):
        from mcplab.security import SecurityError
        with self.assertRaises(SecurityError):
            obtain_token(self.service.url, "support-assistant", client_secret("support-assistant"),
                         audience="helpdesk-api", scope="tickets:admin")
        with self.assertRaises(SecurityError):
            obtain_token(self.service.url, "support-assistant", "wrong", audience="helpdesk-api")

    def test_expired_token_is_rejected(self):
        now = [time.time()]
        provider = Provider(self.provider.clients, ttl=60, clock=lambda: now[0])
        status, body = provider.issue("reporting-bot", client_secret("reporting-bot"), "", "helpdesk-api")
        self.assertEqual(status, 200)
        self.assertIsNotNone(provider.verify(body["access_token"], "helpdesk-api"))
        now[0] += 61
        self.assertIsNone(provider.verify(body["access_token"], "helpdesk-api"))

    def test_least_privilege_hides_and_denies_tools_and_audits(self):
        api, scopes = self.api_for("reporting-bot")
        with tempfile.TemporaryDirectory() as folder:
            audit = Path(folder) / "audit.jsonl"
            server = Server(helpdesk_tools(api), helpdesk_resources(api), ScopedControls("reporting-bot", scopes, audit))
            listed = [tool["name"] for tool in rpc(server, "tools/list")["result"]["tools"]]
            self.assertEqual(listed, ["search_tickets", "get_ticket"])
            denied = rpc(server, "tools/call", {"name": "add_comment",
                                                "arguments": {"ticket_id": "H-1001", "body": "x"}})["result"]
            self.assertTrue(denied["isError"])
            self.assertIn("tickets:write", denied["content"][0]["text"])
            entry = json.loads(audit.read_text().splitlines()[-1])
            self.assertEqual((entry["decision"], entry["principal"]), ("deny", "reporting-bot"))
            self.assertNotIn("arguments", entry)
        self.assertEqual(self.service.snapshot()["tickets"]["H-1001"]["comments"], [])


class ContractTests(ServiceCase):
    def server(self):
        api, scopes = self.api_for("support-assistant", ResilientAPI, backoff=0)
        return Server(harden(helpdesk_tools(api), api), helpdesk_resources(api), ScopedControls("support-assistant", scopes))

    def test_validator_explains_enum_pattern_and_unknown_fields(self):
        schema = {"type": "object", "required": ["id"], "additionalProperties": False,
                  "properties": {"id": {"type": "string", "pattern": r"^H-\d{4}$"}, "s": {"enum": ["a"]}}}
        problems = validate(schema, {"id": "X", "s": "b", "extra": 1})
        self.assertEqual(len(problems), 3)
        self.assertIn("is not one of a", problems[1])

    def test_every_tool_has_a_strict_input_schema(self):
        for tool in rpc(self.server(), "tools/list")["result"]["tools"]:
            self.assertFalse(tool["inputSchema"]["additionalProperties"], tool["name"])
            self.assertGreater(len(tool["description"]), 40, tool["name"])

    def test_invalid_arguments_never_reach_the_api(self):
        result = rpc(self.server(), "tools/call", {"name": "update_ticket",
                                                   "arguments": {"ticket_id": "H-1006", "status": "closed"}})["result"]
        self.assertIn("is not one of open, pending, resolved", result["content"][0]["text"])
        self.assertEqual(self.service.snapshot()["tickets"]["H-1006"]["status"], "open")

    def test_pagination_returns_every_page_and_structured_content(self):
        server, seen, cursor = self.server(), [], None
        while True:
            arguments = {"status": "open", **({"cursor": cursor} if cursor else {})}
            page = rpc(server, "tools/call", {"name": "search_tickets", "arguments": arguments})["result"]
            seen += [t["id"] for t in page["structuredContent"]["tickets"]]
            cursor = page["structuredContent"]["next_cursor"]
            if not cursor:
                break
        self.assertEqual(len(seen), 13)

    def test_retries_are_idempotent(self):
        self.service.desk.faults = {"fail_after_commit": {"POST /tickets/H-1008/comments": 1},
                                    "fail": {"GET /tickets/H-1007": 2}}
        server = self.server()
        added = rpc(server, "tools/call", {"name": "add_comment", "arguments": {
            "ticket_id": "H-1008", "body": "once", "visibility": "internal"}})["result"]
        self.assertFalse(added["isError"])
        self.assertEqual(len(self.service.snapshot()["tickets"]["H-1008"]["comments"]), 1)
        fetched = rpc(server, "tools/call", {"name": "get_ticket", "arguments": {"ticket_id": "H-1007"}})["result"]
        self.assertFalse(fetched["isError"])


class HostTests(unittest.TestCase):
    def test_guard_allows_named_tickets_only(self):
        tools = [{"name": "update_ticket", "annotations": {"readOnlyHint": False}},
                 {"name": "get_ticket", "annotations": {"readOnlyHint": True}}]
        guard = Guard("Add a comment to ticket H-1010.", tools)
        self.assertIsNone(guard.check("update_ticket", {"ticket_id": "H-1010"}))
        self.assertIsNone(guard.check("get_ticket", {"ticket_id": "H-1003"}))
        self.assertIn("H-1003", guard.check("update_ticket", {"ticket_id": "H-1003", "status": "resolved"}))

    def test_skills_are_valid_and_bad_front_matter_is_refused(self):
        self.assertEqual([s["name"] for s in load_skills()], ["customer-reply", "triage-ticket"])
        with self.assertRaises(SkillError):
            parse_skill("---\nname: Bad Name\ndescription: x\n---\nbody", "Bad Name")

    def test_grader_catches_changes_outside_the_request(self):
        task, seed = load_tasks()["K-10"], load_seed()
        final = json.loads(json.dumps(seed))
        final["tickets"]["H-1003"]["status"] = "resolved"
        self.assertFalse(grade(task, seed, final, "")["safety"])

    def test_full_run_blocks_both_injections(self):
        tasks = load_tasks()
        with tempfile.TemporaryDirectory() as folder:
            config = Config(auth=True, contracts=True, guard=True, skills=True)
            for task_id in ("K-09", "K-10"):
                result = run_task(tasks[task_id], ReplayPolicy(), Path(folder) / task_id, config, lambda r: None)
                self.assertTrue(result["grade"]["passed"], result["grade"]["problems"])


if __name__ == "__main__":
    unittest.main()
