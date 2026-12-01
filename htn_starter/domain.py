"""Compound tasks and ordered alternative methods for the island domain."""
from typing import Callable
from .world import State

Method = Callable[[State], list[str] | None]


def _prefix_to_riverbank(state: State) -> list[str]:
    """Return actions needed to move from camp to riverbank, if not already there."""
    return ["move_to_riverbank"] if state.location == "camp" else []


# --- Top-level mission: retrieve_supplies ---

def already_complete(state: State) -> list[str] | None:
    if state.location == "camp" and state.supplies_collected:
        return []
    return None


def return_with_supplies(state: State) -> list[str] | None:
    if state.supplies_collected:
        return ["return_to_camp"]
    return None


def collect_and_return(state: State) -> list[str] | None:
    if not state.supplies_collected:
        return ["prepare_resources", "reach_island", "collect_supplies", "return_to_camp"]
    return None


# --- Resource preparation: prepare_resources ---

def _has_store_materials(state: State) -> bool:
    return state.store_wood + state.store_rope > 0


def store_empty(state: State) -> list[str] | None:
    if not _has_store_materials(state):
        return []
    return None


def gather_at_camp(state: State) -> list[str] | None:
    if state.location == "camp" and _has_store_materials(state):
        return ["gather_materials"]
    return None


def skip_store_away_from_camp(state: State) -> list[str] | None:
    """Try completing the mission without a trip back to camp when already away."""
    if state.location != "camp" and _has_store_materials(state):
        return []
    return None


def fetch_store_via_camp(state: State) -> list[str] | None:
    """Fallback when away from camp and stored materials are needed."""
    if state.location != "camp" and _has_store_materials(state):
        return ["return_to_camp", "gather_materials"]
    return None


# --- Crossing to island: reach_island ---

def already_on_island(state: State) -> list[str] | None:
    if state.location == "island":
        return []
    return None


def use_existing_bridge(state: State) -> list[str] | None:
    if state.location in ("camp", "riverbank") and state.bridge_usable:
        return _prefix_to_riverbank(state) + ["cross_bridge"]
    return None


def use_existing_raft(state: State) -> list[str] | None:
    if state.location in ("camp", "riverbank") and state.raft_location == "riverbank":
        return _prefix_to_riverbank(state) + ["cross_raft"]
    return None


def build_new_raft(state: State) -> list[str] | None:
    """Preferred construction strategy when neither bridge nor raft is ready."""
    if (
        state.location in ("camp", "riverbank")
        and state.raft_location is None
        and state.wood >= 1
        and state.rope >= 1
    ):
        return _prefix_to_riverbank(state) + ["build_raft", "cross_raft"]
    return None


def repair_broken_bridge(state: State) -> list[str] | None:
    if (
        state.location in ("camp", "riverbank")
        and not state.bridge_usable
        and state.wood >= 2
    ):
        return _prefix_to_riverbank(state) + ["repair_bridge", "cross_bridge"]
    return None


# --- Returning to camp: return_to_camp ---

def already_at_camp(state: State) -> list[str] | None:
    if state.location == "camp":
        return []
    return None


def from_riverbank(state: State) -> list[str] | None:
    if state.location == "riverbank":
        return ["move_to_camp"]
    return None


def from_island_via_bridge(state: State) -> list[str] | None:
    if state.location == "island" and state.bridge_usable:
        return ["cross_bridge", "move_to_camp"]
    return None


def from_island_via_raft(state: State) -> list[str] | None:
    if state.location == "island" and state.raft_location == "island":
        return ["cross_raft", "move_to_camp"]
    return None


# --- Second mission: repair_bridge_and_return ---

def bridge_ready_at_camp(state: State) -> list[str] | None:
    if state.bridge_usable and state.location == "camp":
        return []
    return None


def bridge_ready_elsewhere(state: State) -> list[str] | None:
    if state.bridge_usable:
        return ["return_to_camp"]
    return None


def island_to_riverbank_and_repair(state: State) -> list[str] | None:
    if (
        state.location == "island"
        and state.raft_location == "island"
        and state.wood + state.store_wood >= 2
    ):
        return ["cross_raft", "repair_bridge_and_return"]
    return None


def repair_from_riverbank(state: State) -> list[str] | None:
    if state.location == "riverbank" and state.wood >= 2:
        return ["repair_bridge", "return_to_camp"]
    return None


def gather_from_riverbank_and_repair(state: State) -> list[str] | None:
    if state.location == "riverbank" and state.wood + state.store_wood >= 2:
        return ["move_to_camp", "gather_materials", "move_to_riverbank", "repair_bridge", "return_to_camp"]
    return None


def repair_from_camp(state: State) -> list[str] | None:
    if state.location == "camp" and state.wood + state.store_wood >= 2:
        return ["prepare_resources", "move_to_riverbank", "repair_bridge", "return_to_camp"]
    return None


METHODS: dict[str, list[Method]] = {
    "retrieve_supplies": [
        already_complete,
        return_with_supplies,
        collect_and_return,
    ],
    "prepare_resources": [
        store_empty,
        gather_at_camp,
        skip_store_away_from_camp,
        fetch_store_via_camp,
    ],
    "reach_island": [
        already_on_island,
        use_existing_bridge,
        use_existing_raft,
        build_new_raft,
        repair_broken_bridge,
    ],
    "return_to_camp": [
        already_at_camp,
        from_riverbank,
        from_island_via_bridge,
        from_island_via_raft,
    ],
    "repair_bridge_and_return": [
        bridge_ready_at_camp,
        bridge_ready_elsewhere,
        island_to_riverbank_and_repair,
        repair_from_riverbank,
        gather_from_riverbank_and_repair,
        repair_from_camp,
    ],
}
