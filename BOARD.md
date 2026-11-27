# Obsidian Repository Board

`make board` maintains a two-layer Obsidian vault. Machine-generated live truth
is refreshed atomically; human intuition is seeded once and thereafter owned by
people.

## Machine-Generated Live Truth (`vault/_live/`)

Every `make board` run atomically overwrites these files:

- `pipeline_status.md`: active milestone, active role from `PROGRESS.md`, and a
  health summary for every module under `src/`.
- `contract_radar.md`: contract/enforcement rule coverage. Scan root contracts
  `OBSERVABILITY.md` and `BOARD.md` as well as every module contract at
  `src/*/CONSTRAINTS.md` for `[TAG-XX]` Rule IDs. A rule from any of these
  sources without test/lint enforcement is an Orphan Rule. Orphan Rules
  (contract rules absent from tests/lints) use `[!danger]`; Ghost Rules
  (test/lint references absent from contracts) use `[!warning]`; Verified
  Rules use `[!success]`.
- `runtime_pulse.md`: the latest `.run/<run_id>/` manifest, seven-metric
  scorecard, and recent events. With no valid latest run, show a clean empty
  state.
- `<module>_status.md`: a live status for each module directory under `src/`.

Write each file through a same-directory temporary file and atomic replacement;
do not leave partial output on interruption.

## Human-Owned Intuition

- `vault/nodes/<module>.md` is seeded only when absent, once per `src/` module.
  Seed a minimal plain-English template containing
  `![[_live/<module>_status.md]]`. Never overwrite an existing node.
- `vault/Architecture.canvas` is seeded only when absent. It uses a deterministic
  left-to-right three-column grid and a separate bottom guardrails band. File
  cards have explicit, non-overlapping `x`, `y`, `width`, and `height` bounds
  with uniform horizontal and vertical spacing:
  - Column 1, Governance: `AGENTS.md`, `PROGRESS.md`, `COO.md`, and `Makefile`.
  - Column 2, Core Engine Modules: one card per `src/<module>/`, linking to
    `vault/nodes/<module>.md`, stacked vertically with uniform vertical spacing.
  - Column 3, Live Truth: `vault/_live/pipeline_status.md`,
    `vault/_live/contract_radar.md`, and `vault/_live/runtime_pulse.md`.
  - Bottom band, Global Guardrails: repository `scripts/` lints and
    `pyproject.toml`.
  Connect the columns and guardrails with concise 2–3 word verb labels, such as
  “routes & isolates”, “emits events”, “audits rules”, and “blocks pandas”.
  The canvas is seed-once: never overwrite it if present.
- `vault/theory/` and `vault/decisions/` are strictly human-owned. `make board`
  must not create, modify, or delete anything inside either directory.

Coding agents must not read or edit `vault/nodes/`, `vault/theory/`, or
`vault/decisions/`; see the repository boundary in `AGENTS.md`.

## Command

- `make board` — refreshes `vault/_live/` and seeds missing human-owned
  intuition files. No `.run/board.excalidraw` artifact is generated.
