"""Tests for the stdlib HTTP UI server and JSON planning API."""
from dataclasses import asdict
import json
import threading
import unittest
import urllib.error
import urllib.request

from htn_starter.ui import create_server, list_scenarios, parse_trace_lines, run_planning_request
from htn_starter.world import State


class UIServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = create_server("127.0.0.1", 0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.05},
            daemon=True,
        )
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def _request(self, path: str, method: str = "GET", body: bytes | None = None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=body, method=method)
        if body is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=3) as resp:
                return resp.status, resp.headers.get("Content-Type", ""), resp.read().decode("utf-8")
        except urllib.error.HTTPError as err:
            with err:
                return err.code, err.headers.get("Content-Type", ""), err.read().decode("utf-8")

    def test_index_and_scenarios_endpoints(self):
        status, ctype, html = self._request("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn("Island Supplies", html)
        self.assertIn("/static/app.js", html)

        for asset_path, expected_ctype in (
            ("/static/styles.css", "text/css"),
            ("/static/app.js", "application/javascript"),
            ("/static/components/mapView.js", "application/javascript"),
            ("/static/components/playback.js", "application/javascript"),
            ("/static/components/sandbox.js", "application/javascript"),
            ("/static/components/traceExplorer.js", "application/javascript"),
        ):
            status, ctype, _ = self._request(asset_path)
            self.assertEqual(status, 200, asset_path)
            self.assertIn(expected_ctype, ctype, asset_path)

        status, ctype, raw = self._request("/api/scenarios")
        self.assertEqual(status, 200)
        self.assertIn("application/json", ctype)
        data = json.loads(raw)
        self.assertEqual(len(data["scenarios"]), 12)
        self.assertEqual(set(data["missions"]), {"retrieve_supplies", "repair_bridge_and_return"})

    def test_plan_endpoint_htn_vs_greedy_and_replay_steps(self):
        sc2 = next(s for s in list_scenarios() if s["name"] == "02_bridge_repair")
        payload = json.dumps({"mission": "retrieve_supplies", "state": sc2["state"]}).encode("utf-8")
        status, _, raw = self._request("/api/plan", method="POST", body=payload)
        self.assertEqual(status, 200)
        data = json.loads(raw)

        self.assertEqual(data["htn"]["status"], "solved")
        self.assertTrue(data["htn"]["validated"])
        self.assertEqual(len(data["htn"]["plan"]), 6)
        self.assertEqual(len(data["htn"]["steps"]), 7)
        self.assertEqual(data["htn"]["steps"][-1]["state"]["supplies_collected"], True)
        self.assertTrue(any(e["event"] == "backtrack" for e in data["htn"]["trace"]))

        self.assertEqual(data["greedy"]["status"], "failed")
        self.assertIsNone(data["greedy"]["plan"])
        self.assertFalse(any(e["event"] == "backtrack" for e in data["greedy"]["trace"]))

    def test_second_mission_and_safeguard_distinction(self):
        state = asdict(State(location="camp", store_wood=2))
        res = run_planning_request({"mission": "repair_bridge_and_return", "state": state})
        self.assertEqual(res["htn"]["status"], "solved")
        self.assertEqual(res["htn"]["plan"], ["gather_materials", "move_to_riverbank", "repair_bridge", "move_to_camp"])

        limited = run_planning_request(
            {"mission": "retrieve_supplies", "state": asdict(State(wood=2, rope=1)), "max_depth": 1}
        )
        self.assertEqual(limited["htn"]["status"], "limit_exceeded")
        self.assertIn("maximum search depth", limited["htn"]["error"])

    def test_error_handling_and_trace_parser(self):
        status, _, raw = self._request("/api/plan", method="POST", body=b"{bad json")
        self.assertEqual(status, 400)
        self.assertIn("invalid JSON", json.loads(raw)["error"])

        bad_state = json.dumps({"mission": "retrieve_supplies", "state": {"wood": -1}}).encode("utf-8")
        status, _, raw = self._request("/api/plan", method="POST", body=bad_state)
        self.assertEqual(status, 400)
        self.assertIn("nonnegative integer", json.loads(raw)["error"])

        status, _, _ = self._request("/missing")
        self.assertEqual(status, 404)

        status, _, _ = self._request("/static/../ui.py")
        self.assertEqual(status, 404)

        parsed = parse_trace_lines(["  [backtrack] reach_island <- build_new_raft failed"])
        self.assertEqual(parsed[0]["depth"], 1)
        self.assertEqual(parsed[0]["event"], "backtrack")
