# PROGRESS.md

## Current Phase
**Obsidian-Native Board Pivot (`src/board/` + `make board`) — verified baseline**
- Active Role: `Builder`
- Status: Root contract radar coverage and three-column canvas geometry verified green.

## Completed
- [x] Sub-task 1: Canonical Schema & Types (`src/data/schema.py` — green)
- [x] Observability Piece 1: Per-Worktree Run Folder & `manifest.json` (green)
- [x] Observability Piece 2: Step-by-Step `events.jsonl` + `schema.py` hook (green)
- [x] Observability Piece 3: Trading Health Scorecard `metrics.json` (green)
- [x] Board contract pivoted from Excalidraw to the two-layer Obsidian vault.
- [x] Added Option A board falsification tests and verifier lint checks for repository boundaries.
- [x] Implemented atomic live status generation, contract radar, runtime pulse, and seed-once Obsidian nodes/canvas.
- [x] Green Obsidian board baseline: `UV_CACHE_DIR=/tmp/vol_target_uv_cache make verify` (63 passed).

## Notes / Handoff
- Repository baseline is being split into focused commits on 2026-11-27; no push performed.
- Board verification now checks only contract/boundary invariants in static lint. Dynamic coverage confirms missing nodes receive live-status embeds and pre-existing custom nodes remain byte-for-byte unchanged.
- Verifier phase re-executed on 2026-11-27: `UV_CACHE_DIR=/tmp/vol_target_uv_cache make verify-board` passed (board lint clean; 11 tests passed). The default uv cache was read-only in this environment, so verification used the documented temporary cache.
- UTC event timestamp gap: `[OBS-17]` now explicitly requires a non-empty UTC ISO-8601 timestamp, and the observability falsification matrix/test covers direct and schema-validation hook events. Red-Before-Green handoff on 2026-11-27: `UV_CACHE_DIR=/tmp/vol_target_uv_cache make verify` passed all four static lints; pytest reported 63 passed and the new `[OBS-17]` test failed because emitted records have no `timestamp`. Active Role is now `Builder` to implement the fix in `src/observability/run_envelope.py`.
- Builder fix completed on 2026-11-27: `log_step_event` now writes a UTC ISO-8601 `timestamp` on every event. Full `UV_CACHE_DIR=/tmp/vol_target_uv_cache make verify` passed all four static lints and 64 tests; active role returns to `Verifier`.
- Builder board handoff completed on 2026-11-27: contract radar now includes root `OBSERVABILITY.md` and `BOARD.md` rules alongside module constraints, with test/lint references gathered from `src/` and repository scripts. The seeded canvas now uses three left-to-right lanes, uniform non-overlapping cards, and a separate bottom guardrails band containing the repository lint and `pyproject.toml`. Active role returns to `Verifier` for confirmation.
- Verifier confirmation on 2026-11-27: `UV_CACHE_DIR=/tmp/vol_target_uv_cache make verify` passed all four static lints and 66 tests. Active role returns to `Builder`.
- COO documentation sweep on 2026-11-27: repository paths and module routing reviewed; corrected the board verifier guide to describe the implemented generator and its green permanent test suite. No non-Markdown files changed.
- Board verifier red-before-green handoff on 2026-11-27: expanded `BOARD.md` with a generalized three-column swimlane/bottom-guardrails canvas contract and root-plus-module Rule ID radar coverage; added COO vault-node distillation requirements; added root contract and canvas geometry falsification tests. `UV_CACHE_DIR=/tmp/vol_target_uv_cache make verify` passed all four static lints and reported 64 passed, 2 failed. All non-board tests passed. The root `[OBS-77]` orphan was absent from the radar, and the canvas failed its required-card geometry assertion; its file-card overlap sub-assertion passed before the required-card assertion failed. Existing seed-once, isolation, and boundary checks remained green. Active Role is now `Builder` to implement the board generator contract in `src/board/generate_board.py`.
