"""Acceptance and edge-case tests for the HTN planner, greedy comparison, and missions."""
from collections import deque
from dataclasses import asdict
from pathlib import Path
import unittest

from htn_starter.actions import ACTIONS, ActionError, apply_action
from htn_starter.domain import METHODS
from htn_starter.planner import SearchLimitError, plan, plan_greedy
from htn_starter.scenarios import load_scenario
from htn_starter.trace import Trace
from htn_starter.validation import validate_plan
from htn_starter.world import State, bridge_repair_success, mission_success

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS_DIR = ROOT / "scenarios"


class PlannerTests(unittest.TestCase):
    def test_public_scenarios(self):
        paths = [p for p in sorted(SCENARIOS_DIR.glob("*.json")) if int(p.name[:2]) <= 7]
        self.assertEqual(len(paths), 7)

        plans_by_name: dict[str, list[str] | None] = {}
        for path in paths:
            scenario = load_scenario(path)
            with self.subTest(scenario=scenario.name):
                trace = Trace()
                result = plan(scenario.state, ["retrieve_supplies"], trace)
                plans_by_name[scenario.name] = result
                if scenario.expected_solvable:
                    self.assertIsNotNone(result)
                    assert result is not None
                    self.assertGreater(len(result), 0)
                    final = validate_plan(scenario.state, result)
                    self.assertTrue(mission_success(final))
                else:
                    self.assertIsNone(result)

        self.assertIn("repair_bridge", plans_by_name["02_bridge_repair"] or [])
        self.assertNotIn("build_raft", plans_by_name["02_bridge_repair"] or [])
        self.assertIn("build_raft", plans_by_name["03_new_raft"] or [])

    def test_backtracking_trace(self):
        scenario = load_scenario(SCENARIOS_DIR / "02_bridge_repair.json")
        trace = Trace()
        result = plan(scenario.state, ["retrieve_supplies"], trace)
        self.assertIsNotNone(result)
        assert result is not None
        final = validate_plan(scenario.state, result)
        self.assertTrue(mission_success(final))

        rendered = trace.render()
        raft_idx = rendered.index("reach_island -> build_new_raft")
        fail_idx = rendered.index("collect_supplies: need at least one rope")
        backtrack_idx = rendered.index("[backtrack] reach_island <- build_new_raft")
        repair_idx = rendered.index("reach_island -> repair_broken_bridge")
        self.assertLess(raft_idx, fail_idx)
        self.assertLess(fail_idx, backtrack_idx)
        self.assertLess(backtrack_idx, repair_idx)
        self.assertIn("[plan] success:", rendered)

    def test_planner_contract(self):
        # Empty task list yields empty plan without implying mission_success.
        start = State(wood=2, rope=1)
        self.assertFalse(mission_success(start))
        empty_trace = Trace()
        self.assertEqual(plan(start, [], empty_trace), [])

        # Already-completed mission yields empty plan and passes validator.
        done_state = State(location="camp", supplies_collected=True)
        done_trace = Trace()
        done_plan = plan(done_state, ["retrieve_supplies"], done_trace)
        self.assertEqual(done_plan, [])
        self.assertEqual(validate_plan(done_state, done_plan), done_state)

        # Unknown task fails cleanly with None.
        unknown_trace = Trace()
        self.assertIsNone(plan(start, ["nonexistent_task"], unknown_trace))
        self.assertIn("unknown task", unknown_trace.render())

        # Input state and task list remain unmutated across backtracking & failure.
        tasks = ["retrieve_supplies"]
        state_before = asdict(start)
        impossible = State(bridge_usable=True, rope=0)
        impossible_before = asdict(impossible)
        self.assertIsNotNone(plan(start, tasks, Trace()))
        self.assertIsNone(plan(impossible, tasks, Trace()))
        self.assertEqual(tasks, ["retrieve_supplies"])
        self.assertEqual(asdict(start), state_before)
        self.assertEqual(asdict(impossible), impossible_before)

        # Search safeguard raises SearchLimitError distinct from None failure,
        # while still backtracking out of a depth-truncated branch if an alternative succeeds.
        cyclic_methods = {"loop": [lambda _s: ["loop"]]}
        limit_trace = Trace()
        with self.assertRaises(SearchLimitError):
            plan(start, ["loop"], limit_trace, methods=cyclic_methods, max_depth=4)
        self.assertIn("aborted:", limit_trace.render())

        fallback_methods = {
            "start": [lambda _s: ["loop"], lambda _s: ["move_to_riverbank"]],
            "loop": [lambda _s: ["loop"]],
        }
        self.assertEqual(
            plan(start, ["start"], Trace(), methods=fallback_methods, max_depth=3),
            ["move_to_riverbank"],
        )

        branching_methods = {
            "branch": [lambda _s: ["branch", "branch"]],
        }
        exp_trace = Trace()
        with self.assertRaises(SearchLimitError):
            plan(start, ["branch"], exp_trace, methods=branching_methods, max_depth=50, max_expansions=5)
        self.assertIn("maximum expansions", exp_trace.render())

        with self.assertRaises(TypeError):
            plan(start, "retrieve_supplies", Trace())  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            plan(start, [], Trace(), max_depth=-1)
        with self.assertRaises(ValueError):
            plan(start, [], Trace(), max_expansions=0)

    def test_greedy_comparison(self):
        # On rope-trap scenarios (02 and 05), greedy commits to build_new_raft and fails,
        # while HTN uses the exact same METHODS order and succeeds via backtracking.
        for filename in ("02_bridge_repair.json", "05_camp_store.json"):
            scenario = load_scenario(SCENARIOS_DIR / filename)
            with self.subTest(trap=scenario.name):
                htn_trace = Trace()
                greedy_trace = Trace()
                htn_plan = plan(scenario.state, ["retrieve_supplies"], htn_trace, methods=METHODS)
                greedy_plan = plan_greedy(scenario.state, ["retrieve_supplies"], greedy_trace, methods=METHODS)

                self.assertIsNotNone(htn_plan)
                assert htn_plan is not None
                validate_plan(scenario.state, htn_plan)

                self.assertIsNone(greedy_plan)
                greedy_rendered = greedy_trace.render()
                self.assertIn("reach_island -> build_new_raft", greedy_rendered)
                self.assertIn("collect_supplies: need at least one rope", greedy_rendered)
                self.assertIn("greedy mode does not backtrack", greedy_rendered)
                self.assertNotIn("[backtrack]", greedy_rendered)

        # On scenarios without a trap, greedy matches HTN outcomes.
        for filename in (
            "01_working_bridge.json",
            "03_new_raft.json",
            "04_insufficient_rope.json",
            "06_no_rope.json",
            "07_existing_raft.json",
        ):
            scenario = load_scenario(SCENARIOS_DIR / filename)
            with self.subTest(scenario=scenario.name):
                htn_plan = plan(scenario.state, ["retrieve_supplies"], Trace())
                greedy_plan = plan_greedy(scenario.state, ["retrieve_supplies"], Trace())
                self.assertEqual(greedy_plan, htn_plan)

    def test_second_mission(self):
        cases = [
            ("already_usable_at_camp", State(location="camp", bridge_usable=True), []),
            ("already_usable_at_riverbank", State(location="riverbank", bridge_usable=True), ["move_to_camp"]),
            ("already_usable_on_island", State(location="island", bridge_usable=True), ["cross_bridge", "move_to_camp"]),
            ("repair_from_inventory", State(location="camp", wood=2), None),
            ("repair_from_store", State(location="camp", store_wood=2), None),
            ("repair_mixed_store_and_inventory", State(location="camp", wood=1, store_wood=1), None),
            ("repair_from_riverbank_via_store", State(location="riverbank", wood=1, store_wood=1), None),
            (
                "repair_starting_on_island_with_raft",
                State(location="island", wood=2, raft_location="island"),
                None,
            ),
        ]
        for label, start, exact_expected in cases:
            with self.subTest(case=label):
                result = plan(start, ["repair_bridge_and_return"], Trace())
                self.assertIsNotNone(result)
                assert result is not None
                if exact_expected is not None:
                    self.assertEqual(result, exact_expected)
                final = validate_plan(start, result, goal=bridge_repair_success)
                self.assertTrue(bridge_repair_success(final))

        # Insufficient wood cases fail cleanly with None.
        for label, start in (
            ("insufficient_at_camp", State(location="camp", wood=1, store_wood=0)),
            ("insufficient_at_riverbank", State(location="riverbank", wood=0, store_wood=1)),
            ("stranded_on_island", State(location="island", wood=2, raft_location=None)),
        ):
            with self.subTest(impossible=label):
                self.assertIsNone(plan(start, ["repair_bridge_and_return"], Trace()))

    def test_bonus_scenarios(self):
        paths = [p for p in sorted(SCENARIOS_DIR.glob("*.json")) if int(p.name[:2]) >= 8]
        self.assertEqual(len(paths), 5)
        for path in paths:
            scenario = load_scenario(path)
            with self.subTest(bonus=scenario.name):
                result = plan(scenario.state, ["retrieve_supplies"], Trace())
                if scenario.expected_solvable:
                    self.assertIsNotNone(result)
                    assert result is not None
                    final = validate_plan(scenario.state, result)
                    self.assertTrue(mission_success(final))
                else:
                    self.assertIsNone(result)

    def test_completeness_against_bfs_oracle(self):
        def bfs_solvable(start: State, goal) -> bool:
            queue = deque([start])
            seen = {start}
            while queue:
                current = queue.popleft()
                if goal(current):
                    return True
                for action in ACTIONS:
                    try:
                        nxt = apply_action(current, action)
                    except ActionError:
                        continue
                    if nxt not in seen:
                        seen.add(nxt)
                        queue.append(nxt)
            return False

        material_budgets = (
            (0, 0, 0, 0),
            (1, 1, 0, 0),
            (2, 1, 0, 0),
            (1, 2, 0, 0),
            (0, 1, 2, 0),
            (0, 0, 1, 2),
            (1, 1, 1, 0),
            (2, 2, 1, 1),
        )
        for location in ("camp", "riverbank", "island"):
            for wood, rope, store_wood, store_rope in material_budgets:
                for bridge_usable in (False, True):
                    for raft_location in (None, "riverbank", "island"):
                        for supplies_collected in (False, True):
                            state = State(
                                location=location,
                                wood=wood,
                                rope=rope,
                                store_wood=store_wood,
                                store_rope=store_rope,
                                bridge_usable=bridge_usable,
                                raft_location=raft_location,
                                supplies_collected=supplies_collected,
                            )
                            for task, goal in (
                                ("retrieve_supplies", mission_success),
                                ("repair_bridge_and_return", bridge_repair_success),
                            ):
                                expected = bfs_solvable(state, goal)
                                result = plan(state, [task], Trace())
                                self.assertEqual(result is not None, expected, (task, state))
                                if result is not None:
                                    validate_plan(state, result, goal=goal)
