# Observability Contract

## Purpose
Make every engine run legible to coding agents without bloating context or mixing results across git worktrees.

## Piece 1: Per-Worktree Run Folder & Cover Sheet (`manifest.json`)

1. [OBS-01] **One folder per run inside the current worktree**
   - Every run creates a new folder at `.run/<run_id>/` inside the active workspace root.
   - Never write run artifacts to `/tmp` or a shared global directory.
   - *Why:* Prevents runs from different git branches or worktrees from mixing together.

2. [OBS-02] **Keep `.run/` out of Git**
   - `.run/` must be listed in `.gitignore`.
   - *Why:* Temporary run notes must never leak into commits or pull requests.

3. [OBS-03] **Unique, time-sortable Run ID**
   - Each `<run_id>` must be time-sortable and unique even when two runs start in the same second (for example, UTC timestamp + short random suffix).
   - *Why:* Prevents fast back-to-back runs from overwriting each other.

4. [OBS-04] **Latest-run pointer**
   - Maintain a small `.run/latest` pointer (text file or symlink) referencing the most recent `<run_id>`.
   - *Why:* Lets agents and future inspection commands find the newest run instantly without guessing.

5. [OBS-05] **Cover sheet (`manifest.json`)**
   - Every run folder must contain a `manifest.json` with these exact fields:
     - `run_id`: The folder's unique ID.
     - `started_at`: UTC start timestamp.
     - `finished_at`: UTC finish timestamp (`null` while running).
     - `git_commit`: Current git commit hash (plus a `git_dirty` true/false flag for uncommitted changes).
     - `input_fingerprint`: Short identifier or hash of the input data/config. Must not be empty or silently defaulted.
     - `status`: One of `"running"`, `"success"`, or `"failed"`.
     - `error`: Short error summary if `"failed"`, otherwise `null`.
   - *Why:* Stops an agent from debugging yesterday's run or assuming a crashed run succeeded.

6. [OBS-06] **Safe (atomic) file updates**
   - Write `manifest.json` to a temporary file in the same run folder and rename it into place.
   - *Why:* If the engine crashes mid-write, the agent never reads a broken, half-written JSON file.


## Piece 2: Step-by-Step Check-In / Check-Out Log (`events.jsonl`)

1. [OBS-07] **One line per step inside the active run folder**
   - Every time a pipeline step finishes, append **one single JSON line** to `.run/<run_id>/events.jsonl`.
   - Never overwrite earlier lines in the file.
   - *Why:* If the engine crashes on step 3, steps 1 and 2 are already safely saved so the agent can see exactly where things broke.

2. [OBS-08] **Required fields on every line**
   - [OBS-17] `timestamp`: A non-empty UTC ISO-8601 timestamp for when the step finished. It must parse as a timezone-aware timestamp with a UTC offset of `0` (for example, `2026-11-27T12:34:56.123456+00:00` or `2026-11-27T12:34:56.123456Z`).
   - `stage`: Short, non-empty name of the step (for example, `"data.schema_validation"`).
   - `row_in`: Number of rows entering the step (integer, 0 or greater).
   - `row_out`: Number of rows leaving the step (integer, 0 or greater).
   - `active_tickers`: Number of unique stocks/tickers remaining after the step (integer, 0 or greater).
   - `null_counts`: Map of column name to missing (`null`) value count after the step.
   - `duration_ms`: Time the step took in milliseconds (0 or greater).
   - *Why:* Makes silent Polars row drops, missing tickers, sudden `null` spikes, and slowdowns immediately visible.

3. [OBS-09] **No silent guessing or invalid numbers**
   - An empty `stage` name, negative counts (`row_in`, `row_out`, `active_tickers`, `duration_ms`), or non-integer row/null counts must raise a clear error.
   - *Why:* Bad or silently defaulted log numbers are worse than no logs at all.

4. [OBS-10] **No `print()` statements for step tracking**
   - Pipeline code in `src/` must record step progress through this event logger, never via bare `print()`.
   - *Why:* Keeps terminal output clean and puts all step history in one predictable file.

5. [OBS-11] **First real hook (`src/data/schema.py`)**
   - Schema validation must support an optional event-logging hook so that when a run folder is active, it records its own check-in/check-out line into `events.jsonl`—without breaking any existing calls that don't pass a run folder.
   - *Why:* Proves Piece 2 works on a real pipeline step right away, not just on fake test data.


## Piece 3: Trading Health Scorecard (`metrics.json`)

1. [OBS-12] **One scorecard per run inside the active run folder**
   - Save a single JSON file at `.run/<run_id>/metrics.json` using the same safe (atomic) temp-file-and-rename write used for `manifest.json`.
   - *Why:* Ensures the agent always reads a complete, valid scorecard and never a half-written file.

2. [OBS-13] **Required trading health fields**
   - `holidays_skipped`: Count of market holiday rows properly excluded from volatility math (integer, 0 or greater).
   - `delistings_closed`: Count of delisted stocks cleanly exited using `delist_return` (integer, 0 or greater).
   - `trades_executed`: Count of trades actually executed (integer, 0 or greater).
   - `trades_blocked_by_buffer`: Count of trades stopped by the buffer band (integer, 0 or greater).
   - `avg_leverage`: Average portfolio leverage across the run (finite number, 0.0 or greater).
   - `max_leverage`: Peak portfolio leverage across the run (finite number, greater than or equal to `avg_leverage`).
   - `invalid_weight_count`: Count of `NaN` or `Infinity` values found in final weights (integer, 0 or greater).
   - *Why:* Catches "green tests, broken finance" bugs—like a buffer blocking 100% of trades, leverage spiking out of control, or delistings vanishing silently.

3. [OBS-14] **No silent `NaN`, `Infinity`, or impossible numbers**
   - Reject any `NaN` or `Infinity` in `avg_leverage` or `max_leverage` instead of writing non-standard JSON or quietly turning them into `0.0`.
   - Reject negative counts, non-integer counts, or `max_leverage` lower than `avg_leverage`.
   - *Why:* A scorecard that silently hides broken math defeats the entire point of legibility.


## Piece 4: Short Summary Command (`inspect-run`)

1. [OBS-15] **One standard command**
   - Expose a single `uv`-native command wired to `make inspect-run` in the `Makefile`.
   - By default, it reads `.run/latest`. It must also accept a specific `<run_id>` if the user or agent wants to check an older run.
   - *Why:* Gives every fresh agent session one predictable way to check a run without writing throwaway scripts.

2. [OBS-16] **Three-part summary screen**
   - **Cover sheet (`manifest.json`):** Show `run_id`, `status`, `git_commit` (plus whether the repo had uncommitted changes), and the `error` text if the run failed.
   - **Step check (`events.jsonl`):** Summarize the pipeline steps and clearly flag any step that dropped rows (`row_out` less than `row_in`) or introduced missing (`null`) values.
   - **Trading scorecard (`metrics.json`):** Show the 7 trading health numbers if `metrics.json` exists. If the run crashed before writing metrics, clearly state that no metrics were recorded instead of failing.
   - *Why:* Puts the full picture on one screen so the agent spots crashes, silent data drops, or broken trading math in two seconds.

3. **[OBS-18] Strictly short output (40 lines max)**
   - Even if a run has 100+ lines in `events.jsonl`, the summary output must never exceed 40 lines.
   - *Why:* Protects the agent's context window from getting flooded by huge logs.

4. **[OBS-19] Clean errors on missing runs**
   - If `.run/latest` does not exist, or the requested run folder is missing `manifest.json`, exit with a non-zero code and a short, plain error message (no raw Python traceback).
   - *Why:* Tells the agent immediately that no run exists yet instead of dumping confusing stack traces.
