"""Canonical market data schema validation."""

from datetime import date

import polars as pl


class SchemaValidationError(ValueError):
    """Raised when data violates the canonical schema contract."""


def validate_schema(df):
    """Validate and return a canonical Polars OHLCV DataFrame."""
    if not isinstance(df, pl.DataFrame):
        raise SchemaValidationError("input must be a Polars DataFrame")

    expected = {
        "date": pl.Date,
        "symbol": pl.String,
        "open": pl.Float64,
        "high": pl.Float64,
        "low": pl.Float64,
        "close": pl.Float64,
        "volume": pl.Int64,
        "is_holiday": pl.Boolean,
        "delist_return": pl.Float64,
    }
    if df.columns != list(expected):
        raise SchemaValidationError("columns must match the canonical names and order")
    if df.schema != expected:
        raise SchemaValidationError("columns must have canonical dtypes")

    required = df.select(
        pl.any_horizontal(
            pl.col("date").is_null(),
            pl.col("symbol").is_null(),
            pl.col("is_holiday").is_null(),
        ).any()
    ).item()
    if required:
        raise SchemaValidationError("date, symbol, and is_holiday cannot be null")

    dates = df.get_column("date").to_list()
    symbols = df.get_column("symbol").to_list()
    if any(not isinstance(value, date) for value in dates):
        raise SchemaValidationError("date values must be calendar dates")
    if any(not value or value != value.upper() for value in symbols):
        raise SchemaValidationError("symbols must be non-empty uppercase strings")

    keys = list(zip(symbols, dates))
    if keys != sorted(keys):
        raise SchemaValidationError("rows must be sorted by symbol and date")
    if len(keys) != len(set(keys)):
        raise SchemaValidationError("symbol/date pairs must be unique")

    holiday_with_prices = df.filter(
        pl.col("is_holiday")
        & pl.any_horizontal(
            pl.col("open").is_not_null(),
            pl.col("high").is_not_null(),
            pl.col("low").is_not_null(),
            pl.col("close").is_not_null(),
        )
    ).height
    if holiday_with_prices:
        raise SchemaValidationError("holiday rows must have null OHLC values")

    delist_counts = df.group_by("symbol").agg(
        pl.col("delist_return").is_not_null().sum().alias("count")
    )
    if delist_counts.filter(pl.col("count") > 1).height:
        raise SchemaValidationError("each symbol may have at most one delist return")

    # Keep the schema module usable on its own; when an observability envelope
    # is active, record the successful validation as one pipeline step.
    try:
        from run_envelope import active_run_dir, log_step_event
    except ModuleNotFoundError:
        try:
            from src.observability.run_envelope import active_run_dir, log_step_event
        except ModuleNotFoundError:
            active_run_dir = None

    if active_run_dir is not None:
        run_dir = active_run_dir()
        if run_dir is not None:
            log_step_event(
                run_dir,
                stage="validate_schema",
                row_in=df.height,
                row_out=df.height,
                active_tickers=df.get_column("symbol").n_unique(),
                duration_ms=0,
                null_counts={
                    column: df.get_column(column).null_count()
                    for column in df.columns
                    if df.get_column(column).null_count() > 0
                },
            )

    return df
