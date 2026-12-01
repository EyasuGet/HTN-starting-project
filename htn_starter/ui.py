"""Zero-dependency local web UI and JSON API for the HTN planner."""
import argparse
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from typing import Any, Callable
import webbrowser

from .actions import apply_action
from .planner import SearchLimitError, plan, plan_greedy
from .runner import MISSIONS
from .scenarios import load_scenario
from .trace import Trace
from .validation import PlanValidationError, validate_plan
from .world import State

PACKAGE_DIR = Path(__file__).resolve().parent
SCENARIOS_DIR = PACKAGE_DIR.parent / "scenarios"
STATIC_DIR = (PACKAGE_DIR / "static").resolve()
INDEX_HTML_PATH = STATIC_DIR / "index.html"
MAX_BODY_BYTES = 65_536

STATIC_MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
}


def parse_trace_lines(lines: list[str]) -> list[dict[str, Any]]:
    """Parse formatted Trace lines into structured entries with depth and event type."""
    entries: list[dict[str, Any]] = []
    for raw in lines:
        stripped = raw.lstrip(" ")
        depth = (len(raw) - len(stripped)) // 2
        if stripped.startswith("[") and "] " in stripped:
            event, detail = stripped[1:].split("] ", 1)
        else:
            event, detail = "info", stripped
        entries.append({"depth": depth, "event": event, "detail": detail, "raw": raw})
    return entries


def list_scenarios(scenarios_dir: Path = SCENARIOS_DIR) -> list[dict[str, Any]]:
    """Load all scenario JSON files sorted by filename."""
    items: list[dict[str, Any]] = []
    for path in sorted(scenarios_dir.glob("*.json")):
        scenario = load_scenario(path)
        items.append(
            {
                "id": path.name,
                "name": scenario.name,
                "expected_solvable": scenario.expected_solvable,
                "state": asdict(scenario.state),
            }
        )
    return items


def _replay_steps(start: State, actions: list[str]) -> list[dict[str, Any]]:
    steps = [{"step": 0, "action": "start", "state": asdict(start)}]
    current = start
    for index, action in enumerate(actions, 1):
        current = apply_action(current, action)
        steps.append({"step": index, "action": action, "state": asdict(current)})
    return steps


def _evaluate_planner(
    start: State,
    mission: str,
    goal: Callable[[State], bool],
    planner_fn: Callable[..., list[str] | None],
    *,
    max_depth: int,
    max_expansions: int,
) -> dict[str, Any]:
    trace = Trace()
    try:
        actions = planner_fn(
            start,
            [mission],
            trace,
            max_depth=max_depth,
            max_expansions=max_expansions,
        )
    except SearchLimitError as exc:
        return {
            "status": "limit_exceeded",
            "plan": None,
            "steps": [],
            "final_state": None,
            "validated": False,
            "error": str(exc),
            "trace": parse_trace_lines(trace.lines),
        }

    if actions is None:
        return {
            "status": "failed",
            "plan": None,
            "steps": [],
            "final_state": None,
            "validated": False,
            "error": None,
            "trace": parse_trace_lines(trace.lines),
        }

    try:
        final = validate_plan(start, actions, goal=goal)
    except PlanValidationError as exc:
        return {
            "status": "invalid",
            "plan": actions,
            "steps": [],
            "final_state": None,
            "validated": False,
            "error": str(exc),
            "trace": parse_trace_lines(trace.lines),
        }

    return {
        "status": "solved",
        "plan": actions,
        "steps": _replay_steps(start, actions),
        "final_state": asdict(final),
        "validated": True,
        "error": None,
        "trace": parse_trace_lines(trace.lines),
    }


def run_planning_request(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate an API planning request and execute both HTN and greedy planners."""
    if not isinstance(payload, dict):
        raise ValueError("request body must be a JSON object")

    mission = payload.get("mission", "retrieve_supplies")
    if not isinstance(mission, str) or mission not in MISSIONS:
        raise ValueError(f"unknown mission: {mission!r}")

    raw_state = payload.get("state")
    if not isinstance(raw_state, dict):
        raise ValueError("state must be a JSON object")
    try:
        start = State(**raw_state)
    except TypeError as exc:
        raise ValueError(f"invalid state fields: {exc}") from exc

    max_depth = payload.get("max_depth", 50)
    max_expansions = payload.get("max_expansions", 1000)
    if type(max_depth) is not int or max_depth < 0:
        raise ValueError("max_depth must be a nonnegative integer")
    if type(max_expansions) is not int or max_expansions < 1:
        raise ValueError("max_expansions must be a positive integer")

    goal = MISSIONS[mission]
    htn_result = _evaluate_planner(
        start,
        mission,
        goal,
        plan,
        max_depth=max_depth,
        max_expansions=max_expansions,
    )
    greedy_result = _evaluate_planner(
        start,
        mission,
        goal,
        plan_greedy,
        max_depth=max_depth,
        max_expansions=max_expansions,
    )

    return {
        "mission": mission,
        "start_state": asdict(start),
        "htn": htn_result,
        "greedy": greedy_result,
    }


class HTNRequestHandler(BaseHTTPRequestHandler):
    """Serve the static UI page and JSON endpoints for scenarios and planning."""

    server_version = "HTNPlannerUI/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress default stderr logging during tests; interactive server keeps output quiet.
        return

    def _send_bytes(self, status: HTTPStatus, content_type: str, data: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status: HTTPStatus, payload: Any) -> None:
        body = json.dumps(payload).encode("utf-8")
        self._send_bytes(status, "application/json; charset=utf-8", body)

    def _serve_static(self, rel_path: str) -> None:
        target = (STATIC_DIR / rel_path).resolve()
        if not target.is_relative_to(STATIC_DIR) or not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"not found: /static/{rel_path}"})
            return
        content_type = STATIC_MIME_TYPES.get(target.suffix)
        if content_type is None:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"unsupported asset type: {target.suffix}"})
            return
        self._send_bytes(HTTPStatus.OK, content_type, target.read_bytes())

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            html = INDEX_HTML_PATH.read_bytes()
            self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", html)
            return
        if path.startswith("/static/"):
            self._serve_static(path.removeprefix("/static/"))
            return
        if path == "/api/scenarios":
            self._send_json(HTTPStatus.OK, {"scenarios": list_scenarios(), "missions": list(MISSIONS)})
            return
        if path == "/favicon.ico":
            self.send_response(HTTPStatus.NO_CONTENT)
            self.end_headers()
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"not found: {path}"})

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        if path != "/api/plan":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"not found: {path}"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid Content-Length"})
            return
        if length < 0 or length > MAX_BODY_BYTES:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "request body too large or invalid"})
            return

        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
            response = run_planning_request(payload)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"invalid JSON: {exc}"})
            return
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self._send_json(HTTPStatus.OK, response)


def create_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    """Create the local HTTP server bound to the requested host and port."""
    return ThreadingHTTPServer((host, port), HTNRequestHandler)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Listen port (default: 8000)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser window automatically")
    args = parser.parse_args()

    server = create_server(args.host, args.port)
    actual_host, actual_port = server.server_address[:2]
    url = f"http://{actual_host}:{actual_port}"
    print(f"HTN Planner Studio running at {url} (press Ctrl+C to stop)")

    if not args.no_browser:
        threading.Timer(0.25, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down UI server.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
