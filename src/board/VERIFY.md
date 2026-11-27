# Obsidian Board Verification Contract

This suite is the permanent falsification record for the implemented Option A
board generator. The Verifier owns this contract, `test_board.py`, and
`lint_board.py`; `generate_board.py` implements the contract.

## Static lint

Run `uv run python src/board/lint_board.py`. It parses board Python sources,
rejects pandas, and checks that `.gitignore` excludes `vault/_live/` and
`AGENTS.md` declares the human-only ignore boundary.

## Dynamic falsification matrix

`test_board.py` runs the public `generate_board(root)` entry point against
isolated repository fixtures. These cases are the ongoing automated
verification record; the baseline is green (11 tests passed on 2026-11-27):

| Case | Falsification condition |
|---|---|
| Live file set | Pipeline, radar, runtime pulse, and every source module status file are absent or incomplete. |
| Atomic generation | Any required live file is missing/empty, or generation leaves temporary files behind. |
| Pipeline status | Active milestone/role or module health summary is missing. |
| Radar callouts and full-repository coverage | Verified, orphan, and ghost rules do not use `[!success]`, `[!danger]`, and `[!warning]`; an unreferenced Rule ID from root contracts (`OBSERVABILITY.md`, `BOARD.md`) or module contracts (`src/*/CONSTRAINTS.md`) is not under danger. |
| Runtime pulse | Latest manifest, all seven scorecard metrics, or recent events are omitted; missing run data is not a clean empty state. |
| Seed-once nodes | Missing module node is not seeded with its live-status embed; a custom existing node changes byte-for-byte. |
| Canvas geometry | No two file-card bounds overlap; Governance cards are strictly left of Core Engine cards, which are strictly left of Live Truth cards. The required governance, per-module, live-truth, and guardrail cards are present. |
| Seed-once canvas | Missing canvas is not seeded with the three-column swimlane and bottom guardrails band, links to nodes/live files, and concise labeled flow edges; a custom existing canvas changes byte-for-byte. |
| Human directory isolation | Files and directory contents in `vault/theory/` and `vault/decisions/` are created, changed, or removed. |

Do not read human node, theory, or decision content in verifier tooling. The
fixtures create their own controlled files to verify preservation and isolation.
