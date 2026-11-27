"""Contract tests for canonical OHLCV schema validation.

Enforces [DATA-01]–[DATA-12] and [DATA-16]. Downstream lifecycle rules
are outside this schema suite.
"""

from datetime import date, datetime

import polars as pl
import pytest

from schema import SchemaValidationError, validate_schema


def valid_frame() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "date": [date(2024, 1, 2), date(2024, 1, 3), date(2024, 1, 4)],
            "symbol": ["ABC", "ABC", "ABC"],
            "open": [10.0, None, 11.0],
            "high": [12.0, None, 12.0],
            "low": [9.0, None, 10.0],
            "close": [11.0, None, 11.5],
            "volume": [100, None, 120],
            "is_holiday": [False, True, False],
            "delist_return": [None, None, -0.25],
        },
        schema={
            "date": pl.Date,
            "symbol": pl.String,
            "open": pl.Float64,
            "high": pl.Float64,
            "low": pl.Float64,
            "close": pl.Float64,
            "volume": pl.Int64,
            "is_holiday": pl.Boolean,
            "delist_return": pl.Float64,
        },
    )


def test_happy_path_returns_unmodified_frame():
    frame = valid_frame()
    result = validate_schema(frame)
    assert result is frame
    assert result.equals(frame)


def test_rejects_non_polars_input():
    with pytest.raises(SchemaValidationError):
        validate_schema([{"symbol": "ABC"}])


@pytest.mark.parametrize("change", ["missing", "extra", "swapped"])
def test_rejects_column_contract_violations(change):
    frame = valid_frame()
    if change == "missing":
        frame = frame.drop("volume")
    elif change == "extra":
        frame = frame.with_columns(pl.lit(1).alias("extra"))
    else:
        frame = frame.select(["symbol", "date", *frame.columns[2:]])
    with pytest.raises(SchemaValidationError):
        validate_schema(frame)


@pytest.mark.parametrize(
    "column,dtype,values",
    [
        ("open", pl.Float32, [10.0, None, 11.0]),
        ("delist_return", pl.Float32, [None, None, -0.25]),
        ("volume", pl.Float64, [100.0, None, 120.0]),
        ("date", pl.Datetime, [datetime(2024, 1, 2), datetime(2024, 1, 3), datetime(2024, 1, 4)]),
    ],
)
def test_rejects_wrong_dtypes(column, dtype, values):
    frame = valid_frame().with_columns(pl.Series(column, values, dtype=dtype))
    with pytest.raises(SchemaValidationError):
        validate_schema(frame)


@pytest.mark.parametrize("column", ["date", "symbol", "is_holiday"])
def test_rejects_null_required_fields(column):
    frame = valid_frame().with_columns(pl.Series(column, [None, *valid_frame()[column].to_list()[1:]]))
    with pytest.raises(SchemaValidationError):
        validate_schema(frame)


def test_rejects_unsorted_rows():
    frame = valid_frame().reverse()
    with pytest.raises(SchemaValidationError):
        validate_schema(frame)


def test_rejects_duplicate_symbol_date_pairs():
    frame = pl.concat([valid_frame(), valid_frame().head(1)]).sort(["symbol", "date"])
    with pytest.raises(SchemaValidationError):
        validate_schema(frame)


def test_rejects_holiday_with_non_null_ohlc():
    frame = valid_frame().with_columns(pl.lit(1.0).alias("open"))
    with pytest.raises(SchemaValidationError):
        validate_schema(frame)


def test_rejects_multiple_delist_returns_for_symbol():
    frame = valid_frame().with_columns(pl.Series("delist_return", [-0.1, None, -0.25], dtype=pl.Float64))
    with pytest.raises(SchemaValidationError):
        validate_schema(frame)
