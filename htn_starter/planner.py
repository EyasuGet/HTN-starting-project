"""Recursive HTN planner with backtracking and a greedy baseline."""
from collections.abc import Mapping, Sequence
from .actions import ACTIONS, ActionError, apply_action
from .domain import METHODS, Method
from .trace import Trace
from .world import State


class SearchLimitError(RuntimeError):
    """Raised when planning stops due to a search safeguard rather than ordinary failure."""


def _run_planner(
    state: State,
    tasks: Sequence[str],
    trace: Trace,
    *,
    methods: Mapping[str, Sequence[Method]],
    allow_backtrack: bool,
    max_depth: int,
    max_expansions: int,
) -> list[str] | None:
    if isinstance(tasks, (str, bytes)):
        raise TypeError("tasks must be a sequence of task names, not a string")
    if type(max_depth) is not int or max_depth < 0:
        raise ValueError("max_depth must be a nonnegative integer")
    if type(max_expansions) is not int or max_expansions < 1:
        raise ValueError("max_expansions must be a positive integer")

    agenda: list[tuple[str, int]] = [(task, 0) for task in tasks]
    expansions = 0
    depth_limit_hit = False

    def search(current: State, pending: list[tuple[str, int]]) -> list[str] | None:
        nonlocal expansions, depth_limit_hit
        if not pending:
            return []

        task, depth = pending[0]
        rest = pending[1:]

        if depth > max_depth:
            depth_limit_hit = True
            trace.record(
                "condition_failed",
                f"search safeguard: maximum depth ({max_depth}) exceeded at {task!r}",
                depth=depth,
            )
            return None

        if isinstance(task, str) and task in ACTIONS:
            try:
                next_state = apply_action(current, task)
            except ActionError as exc:
                trace.record("condition_failed", f"action {exc}", depth=depth)
                return None
            tail = search(next_state, rest)
            if tail is None:
                return None
            return [task] + tail

        if isinstance(task, str) and task in methods:
            expansions += 1
            if expansions > max_expansions:
                msg = f"maximum expansions ({max_expansions}) exceeded at {task!r}"
                trace.record("condition_failed", f"search safeguard: {msg}", depth=depth)
                raise SearchLimitError(msg)

            trace.record("expand", task, depth=depth)
            for method in methods[task]:
                subtasks = method(current)
                if subtasks is None:
                    trace.record(
                        "condition_failed",
                        f"{task} -> {method.__name__}: condition not met",
                        depth=depth,
                    )
                    continue
                if isinstance(subtasks, (str, bytes)) or not isinstance(subtasks, Sequence):
                    raise TypeError(f"{method.__name__} must return a list of task names or None")

                trace.record("method", f"{task} -> {method.__name__} => {subtasks}", depth=depth)
                next_pending = [(sub, depth + 1) for sub in subtasks] + rest
                result = search(current, next_pending)
                if result is not None:
                    return result

                if not allow_backtrack:
                    trace.record(
                        "condition_failed",
                        f"{task} <- {method.__name__} failed; greedy mode does not backtrack",
                        depth=depth,
                    )
                    return None

                trace.record(
                    "backtrack",
                    f"{task} <- {method.__name__} failed; backtracking",
                    depth=depth,
                )
            return None

        trace.record("condition_failed", f"unknown task: {task!r}", depth=depth)
        return None

    try:
        plan_actions = search(state, agenda)
    except SearchLimitError as exc:
        trace.record("plan", f"aborted: {exc}", depth=0)
        raise

    if plan_actions is None:
        if depth_limit_hit:
            msg = f"maximum search depth ({max_depth}) exceeded without finding a plan"
            trace.record("plan", f"aborted: {msg}", depth=0)
            raise SearchLimitError(msg)
        trace.record("plan", "failure: no valid plan found", depth=0)
        return None

    trace.record("plan", f"success: {plan_actions}", depth=0)
    return plan_actions


def plan(
    state: State,
    tasks: Sequence[str],
    trace: Trace,
    *,
    methods: Mapping[str, Sequence[Method]] = METHODS,
    max_depth: int = 50,
    max_expansions: int = 1000,
) -> list[str] | None:
    """Recursively decompose tasks with backtracking and return primitive actions, or None."""
    return _run_planner(
        state,
        tasks,
        trace,
        methods=methods,
        allow_backtrack=True,
        max_depth=max_depth,
        max_expansions=max_expansions,
    )


def plan_greedy(
    state: State,
    tasks: Sequence[str],
    trace: Trace,
    *,
    methods: Mapping[str, Sequence[Method]] = METHODS,
    max_depth: int = 50,
    max_expansions: int = 1000,
) -> list[str] | None:
    """Decompose tasks using the first applicable method at each step without backtracking."""
    return _run_planner(
        state,
        tasks,
        trace,
        methods=methods,
        allow_backtrack=False,
        max_depth=max_depth,
        max_expansions=max_expansions,
    )
