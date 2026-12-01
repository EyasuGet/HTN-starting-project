"""CLI for the HTN planner, greedy comparison, and independent plan validation."""
import argparse
from pathlib import Path
from typing import Callable
from .planner import SearchLimitError, plan, plan_greedy
from .scenarios import Scenario, load_scenario
from .trace import Trace
from .validation import PlanValidationError, validate_plan
from .world import State, bridge_repair_success, display, mission_success

DEFAULT = Path(__file__).resolve().parent.parent / "scenarios/02_bridge_repair.json"
MISSIONS: dict[str, Callable[[State], bool]] = {
    "retrieve_supplies": mission_success,
    "repair_bridge_and_return": bridge_repair_success,
}


def _run_single(
    scenario: Scenario,
    mission: str,
    goal: Callable[[State], bool],
    planner_fn: Callable[[State, list[str], Trace], list[str] | None],
    *,
    label: str | None = None,
    check_expected: bool = True,
) -> tuple[int, str]:
    if label:
        print(f"\n=== {label} ===")
    trace = Trace()
    try:
        result = planner_fn(scenario.state, [mission], trace)
    except NotImplementedError as exc:
        print(f"\nUNFINISHED — {exc}")
        print("Simulator is ready. Passing simulator tests does not verify the unfinished planner.")
        return 2, "unfinished"
    except SearchLimitError as exc:
        print(f"\nSearch safeguard stopped planning: {exc}")
        return 1, "limit_exceeded"
    finally:
        print(f"\nPlanning trace:\n{trace.render()}")

    if result is None:
        print("Planner reported failure (None).")
        rc = 1 if (check_expected and scenario.expected_solvable) else 0
        return rc, "None"

    try:
        final = validate_plan(scenario.state, result, goal=goal)
    except PlanValidationError as exc:
        print(f"Invalid plan: {exc}")
        return 1, "invalid"

    print(f"Validated plan ({len(result)} steps): {result}\n{display(final)}")
    if check_expected and not scenario.expected_solvable:
        print("Unexpected success: inspect the scenario's expected result.")
        return 1, f"{len(result)} steps (unexpected)"
    return 0, f"{len(result)} steps"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", nargs="?", type=Path, default=DEFAULT)
    parser.add_argument(
        "--mission",
        choices=tuple(MISSIONS),
        default="retrieve_supplies",
        help="Compound mission task to plan (default: retrieve_supplies)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--greedy",
        action="store_true",
        help="Run the greedy (non-backtracking) planner instead of HTN",
    )
    mode.add_argument(
        "--compare",
        action="store_true",
        help="Run and compare both HTN and greedy planners on the scenario",
    )
    args = parser.parse_args()

    try:
        scenario = load_scenario(args.scenario)
    except (OSError, ValueError, TypeError) as exc:
        print(f"Scenario error: {exc}")
        return 1

    print(
        f"Scenario: {scenario.name} | Mission: {args.mission} "
        f"(expected retrieve_supplies solvable: {scenario.expected_solvable})"
    )
    print(display(scenario.state))

    goal = MISSIONS[args.mission]
    check_expected = args.mission == "retrieve_supplies"

    if args.compare:
        htn_rc, htn_summary = _run_single(
            scenario, args.mission, goal, plan,
            label="HTN Planner (with backtracking)",
            check_expected=check_expected,
        )
        greedy_rc, greedy_summary = _run_single(
            scenario, args.mission, goal, plan_greedy,
            label="Greedy Planner (no backtracking)",
            check_expected=False,
        )
        print(
            f"\nComparison summary ({scenario.name} / {args.mission}): "
            f"HTN={htn_summary} | Greedy={greedy_summary}"
        )
        return htn_rc or greedy_rc

    if args.greedy:
        rc, _ = _run_single(
            scenario, args.mission, goal, plan_greedy,
            check_expected=False,
        )
        return rc

    rc, _ = _run_single(
        scenario, args.mission, goal, plan,
        check_expected=check_expected,
    )
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
