# src/data/CONSTRAINTS.md — Canonical Schema & Universe Contract

## Engine
- [DATA-01] All DataFrames in `src/data/` MUST use `polars.DataFrame`. Do not use `pandas`.

## Canonical Schema
Every standardized OHLCV table MUST have these exact 9 columns, in this exact order, with these exact dtypes:

| Column | Polars Dtype | Nulls Allowed | Notes |
|---|---|---|---|
| `date` | `pl.Date` | No | [DATA-02] Calendar date only (no timestamps, no timezones) |
| `symbol` | `pl.String` | No | [DATA-03] Non-empty uppercase ticker string |
| `open` | `pl.Float64` | Yes | [DATA-04] `null` on exchange holidays or post-delisting |
| `high` | `pl.Float64` | Yes | [DATA-04] `null` on exchange holidays or post-delisting |
| `low` | `pl.Float64` | Yes | [DATA-04] `null` on exchange holidays or post-delisting |
| `close` | `pl.Float64` | Yes | [DATA-04] `null` on exchange holidays or post-delisting |
| `volume` | `pl.Int64` | Yes | [DATA-05] Strictly 64-bit signed integer |
| `is_holiday` | `pl.Boolean` | No | [DATA-06] `True` only on single-day exchange holidays while other assets trade |
| `delist_return` | `pl.Float64` | Yes | [DATA-07] `null` on normal bars; explicit exit return on the final delisting bar |

## Structural Invariants (Enforced by `schema.py`)
1. [DATA-08] **Exact columns:** Reject missing or extra columns.
2. [DATA-09] **Ordering:** Rows MUST be sorted ascending by `("symbol", "date")`.
3. [DATA-10] **Uniqueness:** Zero duplicate `("symbol", "date")` pairs.
4. [DATA-11] **Holiday integrity:** Where `is_holiday == True`, OHLC MUST be `null` (never zero-imputed).
5. [DATA-12] **Delisting integrity:** At most one non-null `delist_return` per `symbol`.

## Dynamic Universe & Lifecycle Policy (Enforced Downstream)
- [DATA-13] **Active-universe mask ($t$):** An asset is eligible for weight allocation at time $t$ only if it has $\ge$ `min_coverage` (configurable, e.g., `0.80`–`0.90`) non-null observations over the trailing `vol_window` (configurable, e.g., `20`–`60` trading days).
- [DATA-14] **Delisting / inactivity:** On the bar where `delist_return` is non-null, realize that explicit exit return; for all dates strictly after, set target weight to `0.0`.
- [DATA-15] **Exchange holidays:** Where `is_holiday == True`, exclude that date from the asset's realized variance denominator—do not impute a `0.0` return.

## Failure Contract
- [DATA-16] Raise `SchemaValidationError(ValueError)` on any violation.
- [DATA-17] **No silent coercion:** Never silently cast `Float32` to `Float64`, drop extra columns, deduplicate rows, or fill holiday nulls with `0.0`.
