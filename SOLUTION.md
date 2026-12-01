# HTN Planner

## 1. Task Hierarchy (`htn_starter/domain.py`)

Methods accept an immutable `State` and return an ordered subtask list (`[]` when no actions are needed) or `None` when inapplicable:

- **`retrieve_supplies`**: `already_complete` (`[]`) → `return_with_supplies` (`[return_to_camp]`) → `collect_and_return` (`[prepare_resources, reach_island, collect_supplies, return_to_camp]`).
- **`prepare_resources`**: `store_empty` (`[]`) → `gather_at_camp` (`[gather_materials]`) → `skip_store_away_from_camp` (`[]`) → `fetch_store_via_camp` (`[return_to_camp, gather_materials]`).
- **`reach_island`**: `already_on_island` (`[]`) → `use_existing_bridge` → `use_existing_raft` → `build_new_raft` (tried before bridge repair) → `repair_broken_bridge`.
- **`return_to_camp`**: `already_at_camp` (`[]`) → `from_riverbank` → `from_island_via_bridge` → `from_island_via_raft`.
- **`repair_bridge_and_return`** *(second mission, goal `bridge_repair_success`)*: returns `[]` if already usable at camp, returns via `return_to_camp` if usable elsewhere, or crosses/gathers wood to repair and return.

## 2. Search, Safeguards & Greedy Comparison (`htn_starter/planner.py`)

- **Continuation-passing backtracking**: Tracks `(task, depth)` pairs (`subtasks + rest`) over immutable `State` without mutating caller `tasks`, so downstream failures (`collect_supplies` missing rope) backtrack into earlier compound tasks (`reach_island`, `prepare_resources`).
- **Safeguard vs. failure**: Returns `list[str]` on success, `[]` when no actions are needed, `None` when all methods fail, and raises `SearchLimitError` if `max_expansions` (`1000`) is hit or no plan is found after `max_depth` (`50`) truncation.
- **HTN vs. Greedy**: `plan_greedy` shares the same engine and `METHODS` order with `allow_backtrack=False`. On **`02_bridge_repair`**, **`05_camp_store`**, **`11_island_fetch_rope_from_store`**, and **`12_riverbank_needs_store_wood`**, Greedy commits to a locally valid choice (`build_new_raft` or skipping the store) and returns `None` when `collect_supplies` runs out of rope, whereas HTN backtracks and solves all four.

## 3.  Scenarios & Expected Outcomes (`scenarios/`)

| Scenario | Solvable (`retrieve_supplies`) | HTN Steps | Greedy Steps | Why / Expected Behavior |
| --- | --- | --- | --- | --- |
| `01_working_bridge` | `True` | 5 | 5 | Bridge is already usable; crosses directly without materials. |
| `02_bridge_repair` | `True` | 6 | `None` | Rope trap: `build_new_raft` leaves `0` rope; HTN backtracks to `repair_bridge`. |
| `03_new_raft` | `True` | 6 | 6 | `1 wood, 2 rope`: cannot repair bridge (`< 2` wood), builds raft and keeps `1` rope. |
| `04_insufficient_rope` | `False` | `None` | `None` | `1 wood, 1 rope`: raft consumes only rope; bridge repair lacks wood. |
| `05_camp_store` | `True` | 7 | `None` | Gathers `2 wood` from store, then hits same rope trap as Scenario 02; HTN repairs bridge. |
| `06_no_rope` | `False` | `None` | `None` | Usable bridge, but `0` rope anywhere makes `collect_supplies` impossible. |
| `07_existing_raft` | `True` | 5 | 5 | Uses existing raft on `riverbank`; preserves the single rope. |
| `08_raft_on_island_bridge_repair` *(added)* | `True` | 6 | 6 | Existing raft on `island` prevents `build_raft`; must repair broken bridge with `2 wood`. |
| `09_store_wood_and_rope_raft` *(added)* | `True` | 7 | 7 | `0` inventory, `store_wood=1, store_rope=2`; must gather from store then build raft. |
| `10_stranded_on_island` *(added)* | `False` | `None` | `None` | Starts on `island` with `2 wood, 1 rope`, broken bridge, no raft; return to camp is impossible. |
| `11_island_fetch_rope_from_store` *(added)* | `True` | 8 | `None` | Starts on `island` (`0` rope in hand, `store_rope=1`, raft at `island`); backtracks to make a 3-crossing raft round trip for rope. |
| `12_riverbank_needs_store_wood` *(added)* | `True` | 8 | `None` | Starts at `riverbank` (`1 wood, 1 rope, store_wood=1`); backtracks 3 times across store skip and raft rope traps to repair bridge. |

## 4. Test Results & Demonstration

- **Tests**: `python3 -m unittest discover -s tests -v` → **Ran 22 tests — OK** (11 simulator, 7 planner/BFS-oracle, 4 UI tests; 0 skipped).
- **Demo commands**:
  - `python3 -m htn_starter.runner --compare scenarios/02_bridge_repair.json` → `HTN=6 steps | Greedy=None` (`HTN` backtracks from `build_new_raft` to `repair_bridge`).
  - `python3 -m htn_starter.runner scenarios/05_camp_store.json --mission repair_bridge_and_return` → `['gather_materials', 'move_to_riverbank', 'repair_bridge', 'move_to_camp']`.
  - `python3 -m htn_starter.ui` → interactive local web UI at `http://127.0.0.1:8000`.
