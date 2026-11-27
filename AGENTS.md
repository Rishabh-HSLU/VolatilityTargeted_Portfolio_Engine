# AGENTS.md — Volatility-Targeted Portfolio Engine

## What This System Is
A multi-asset systematic portfolio engine built incrementally from raw OHLCV data to buffered, volatility-targeted positions and strict NAV accounting.

## Repository Map

```text
vol-target-engine/
├── AGENTS.md                 # Entry map: purpose, commands, global boundaries
├── COO.md                    # Repository documentation sweep procedure
├── PROGRESS.md               # Current milestone, active role, and next action
├── OBSERVABILITY.md          # Contract: per-worktree run legibility
├── BOARD.md                  # Contract: Obsidian-native repository board
├── Makefile                  # Standardized commands (setup, local & global verify)
├── pyproject.toml            # Dependencies and tool config (Polars, pytest)
├── scripts/
│   └── lint_no_pandas.py      # Global repository-wide AST lint
├── src/
│   ├── data/                 # Module: Canonical schema & universe contract
│   │   ├── CONSTRAINTS.md    # Read before editing src/data/: schema & lifecycle rules
│   │   ├── VERIFY.md         # Verification routing and current status
│   │   ├── schema.py         # Implementation (Builder scope)
│   │   ├── lint_data.py      # Local AST lint (Verifier scope)
│   │   └── test_schema.py    # Local pytest suite (Verifier scope)
│   ├── observability/        # Run envelope, event log, and trading metrics
│       ├── VERIFY.md         # Read as Verifier: checks and active falsification matrix
│       ├── run_envelope.py   # Run envelope and event logging implementation
│       ├── inspect_run.py    # Short run summary builder and CLI
│       ├── lint_observability.py # Local AST lint (Verifier scope)
│       └── test_observability.py # Local pytest suite (Verifier scope)
│   └── board/                # Obsidian vault board generator
│       ├── VERIFY.md         # Static and dynamic verification contract
│       ├── generate_board.py # Board generator (Builder scope)
│       ├── lint_board.py     # Local AST lint (Verifier scope)
│       └── test_board.py     # Local pytest suite (Verifier scope)
├── .gitignore                # Excludes runtime artifacts such as .run/
├── vault/                    # Obsidian board: live truth and human-owned intuition
│   ├── _live/                # Machine-generated; git-ignored
│   ├── nodes/                # Seed-once human intuition nodes
│   ├── theory/               # Strictly human-owned
│   ├── decisions/            # Strictly human-owned
│   └── Architecture.canvas   # Seed-once human-owned architecture canvas
└── uv.lock                   # Locked uv dependency resolution
```

There is currently no top-level `tests/` directory; automated tests live beside
their modules. Runtime runs create the git-ignored `.run/` directory in the
worktree.

The `scripts/` directory currently contains `lint_no_pandas.py`. Read
`src/data/CONSTRAINTS.md` before changing the canonical data contract,
`OBSERVABILITY.md` for run artifacts, `BOARD.md` for the Obsidian board
contract, and the relevant module `VERIFY.md` when working in a verifier role.
`COO.md` describes documentation gardening. `PROGRESS.md` records the active
phase and role.

## Commands (via `uv`)
- `make setup`       — run `uv sync` to initialize environment
- `make verify-data` — run local lint + tests for `src/data/` via `uv run`
- `make verify-observability` — run local lint + tests for `src/observability/`
- `make verify-board` — run local lint + tests for `src/board/`
- `make inspect-run` — summarize `.run/latest` (or `RUN_ID=<id> make inspect-run`)
- `make lint`        — run all local and global static AST lints via `uv run`
- `make test`        — run all local and global pytest suites via `uv run`
- `make verify`      — run full lint + test (must exit 0 to declare done)
- `make board`       — refresh `vault/_live/` and seed missing Obsidian files via `uv`

## Non-Negotiable Boundaries
1. **Environment:** Use `uv` exclusively (`uv sync` / `uv run`). Do not use `pip` or `conda`.
2. **Engine:** Polars only (`pandas` is banned repo-wide).
3. **Pattern-Level Role Isolation:** Check `PROGRESS.md` for your active role.
   - *Verifier* owns `VERIFY.md`, `test_*.py`, `lint_*.py` (local and global), and unimplemented stubs.
   - *Builder* owns implementation files only (e.g., `schema.py`) and MUST NOT modify any `VERIFY.md`, `test_*.py`, or `lint_*.py` file—even inside `src/`. Any Builder diff touching those files is an automatic failure.
4. **Update with Code:** Update `PROGRESS.md` before ending a session.
5. **Human-Owned Vault Boundary:** Coding agents must ignore `vault/theory/`,
   `vault/decisions/`, and `vault/nodes/`; do not read or edit these
   human-only intuition files. The board generator may seed missing
   `vault/nodes/` files according to `BOARD.md`, but agents must not inspect or
   change their contents. `vault/_live/` is machine-generated output.
