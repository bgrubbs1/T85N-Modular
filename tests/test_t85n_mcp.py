"""All exposed MCP tools are tested with both mocks and local stdio."""
import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import t85n_store as store
from t85n_mcp import OfflineTools, TOOL_NAMES

ROOT = Path(__file__).resolve().parents[1]


class MCPTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "fixture.db"
        store.create_store(self.db)
        store.create_session(self.db, "fixture-a", "simulated", "synthetic A", 0)
        store.create_session(self.db, "fixture-b", "recorded", "operator supplied", 0)
        store.append_samples(self.db, "fixture-a", [{"timestamp_ms":1,"signal":"fixture.voltage",
                                                     "unit":"V","value":12.5,"channel":"synthetic"}])
        store.append_dtcs(self.db,"fixture-a",[{"timestamp_ms":1,"code":"P0000",
                                               "status":"observed","channel":"synthetic"}])
        self.view = OfflineTools(self.db)

    def test_all_store_tools_use_the_locked_db(self):
        fixtures = (
            ("list_sessions", (200,), (), {"limit":128,"source":None}),
            ("session_summary", ("fixture-a",), ("fixture-a",), {}),
            ("query_signals", ("fixture-a","fixture.voltage",1,9,300), ("fixture-a",),
             {"signal":"fixture.voltage","start_ms":1,"end_ms":9,"limit":128}),
            ("session_snapshot", ("fixture-a",), ("fixture-a",), {"limit":128}),
            ("compare_sessions", ("fixture-a","fixture-b","fixture.voltage"),
             ("fixture-a","fixture-b","fixture.voltage"), {"unit":None}),
            ("read_dtcs", ("fixture-a",0), ("fixture-a",), {"limit":1}),
            ("capture_status", ("fixture-a",), ("fixture-a",), {"limit":128}),
            ("capture_quality", ("fixture-a",), ("fixture-a",), {"limit":128}),
            ("storage_health", (), (), {"source":None}),
        )
        for name,call_args,expected_args,expected_kwargs in fixtures:
            with self.subTest(name=name), patch.object(store,name,return_value={"ok":True}) as mock:
                self.assertEqual(getattr(self.view,name)(*call_args),{"ok":True})
                mock.assert_called_once_with(self.db.resolve(),*expected_args,**expected_kwargs)

    def test_passive_and_synthetic_profile(self):
        self.assertEqual(self.view.get_access_policy()["default"],"passive")
        self.assertFalse(self.view.get_access_policy()["synthetic_review_opt_in"])
        self.assertEqual(self.view.get_access_policy()["live_vehicle_actions"],"denied")
        synthetic=OfflineTools(self.db,"synthetic-review")
        self.assertTrue(synthetic.get_access_policy()["synthetic_review_opt_in"])
        self.assertEqual(synthetic.get_access_policy()["live_vehicle_actions"],"denied")
        self.assertEqual([row["id"] for row in synthetic.list_sessions()["sessions"]],["fixture-a"])
        self.assertEqual(synthetic.session_summary("fixture-a")["session"]["source"],"simulated")
        self.assertEqual(synthetic.session_summary("fixture-b")["error"],"profile_denied")
        self.assertEqual(synthetic.query_signals("fixture-b")["error"],"profile_denied")
        self.assertEqual(synthetic.read_dtcs("fixture-b")["error"],"profile_denied")
        self.assertEqual(synthetic.session_snapshot("fixture-b")["error"],"profile_denied")
        self.assertEqual(synthetic.capture_status("fixture-b")["error"],"profile_denied")
        self.assertEqual(synthetic.capture_quality("fixture-b")["error"],"profile_denied")
        self.assertEqual(synthetic.compare_sessions("fixture-a","fixture-b","fixture.voltage")["error"],
                         "profile_denied")
        self.assertEqual(synthetic.storage_health()["sessions"],1)
        with self.assertRaises(ValueError):
            OfflineTools(self.db,"active")

    def test_errors_hide_paths(self):
        with patch.object(store,"storage_health",side_effect=OSError("secret /private/path")):
            self.assertEqual(self.view.storage_health(),{"error":"store_error",
                                                        "message":"Recorded data query failed"})
        with patch.object(store,"storage_health",side_effect=ValueError("secret file://private/path")):
            self.assertEqual(self.view.storage_health(),{"error":"invalid_request",
                                                        "message":"Invalid request or missing session"})

    def test_stdio_tools_and_read_only_db(self):
        before=self.db.read_bytes()
        asyncio.run(self._stdio())
        self.assertEqual(self.db.read_bytes(),before)

    async def _stdio(self):
        params=StdioServerParameters(command=sys.executable,
            args=[str(ROOT/"mcp"/"t85n_mcp.py"),"--db",str(self.db),"--profile","passive"])
        arguments={
            "list_sessions": {}, "session_summary":{"session_id":"fixture-a"},
            "query_signals":{"session_id":"fixture-a"}, "session_snapshot":{"session_id":"fixture-a"},
            "compare_sessions":{"left_session":"fixture-a","right_session":"fixture-b",
                                "signal":"fixture.voltage"},
            "read_dtcs":{"session_id":"fixture-a"},
            "capture_status":{"session_id":"fixture-a"},
            "capture_quality":{"session_id":"fixture-a"},
            "storage_health":{}, "get_access_policy":{},
        }
        async with stdio_client(params) as (reader,writer), ClientSession(reader,writer) as session:
            await session.initialize()
            self.assertEqual({tool.name for tool in (await session.list_tools()).tools},set(TOOL_NAMES))
            for name, args in arguments.items():
                result=await session.call_tool(name,args)
                self.assertFalse(result.is_error,name)
                payload=result.structured_content
                if payload is None:
                    payload=json.loads(result.content[0].text)
                self.assertIsInstance(payload,dict,name)
                self.assertNotIn("error",payload,name)
                if name=="get_access_policy":
                    self.assertEqual(payload["live_vehicle_actions"],"denied")
                else:
                    self.assertFalse(payload["hardware_validated"])

if __name__=="__main__":
    unittest.main()
