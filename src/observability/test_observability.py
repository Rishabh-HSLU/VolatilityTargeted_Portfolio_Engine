"""Contract tests for the per-worktree run envelope.

Enforces [OBS-01]–[OBS-06] via run envelope tests; [OBS-07]–[OBS-09],
[OBS-11], and [OBS-17] via event tests and schema hook; [OBS-12]–[OBS-14] via
metrics tests; and [OBS-15], [OBS-16], [OBS-18], [OBS-19] via summary
command tests.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys

import pytest

from run_envelope import run_envelope
from run_envelope import log_step_event
from run_envelope import write_trading_metrics


def read_manifest(run_dir: Path) -> dict:
    return json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))


def test_back_to_back_runs_create_distinct_folders_and_ids(tmp_path):
    with run_envelope(tmp_path, "input-a") as first:
        first_id = first.name
    with run_envelope(tmp_path, "input-b") as second:
        second_id = second.name

    assert first != second
    assert first_id != second_id
    assert (first / "manifest.json").exists()
    assert (second / "manifest.json").exists()


def test_normal_finish_writes_success_manifest_and_latest_pointer(tmp_path):
    with run_envelope(tmp_path, "dataset-sha256") as run_dir:
        initial = read_manifest(run_dir)
        assert initial["status"] == "running"
        assert initial["finished_at"] is None

    manifest = read_manifest(run_dir)
    assert manifest["status"] == "success"
    assert manifest["finished_at"] is not None
    assert manifest["error"] is None
    assert manifest["input_fingerprint"] == "dataset-sha256"
    assert (tmp_path / ".run" / "latest").read_text(encoding="utf-8").strip() == manifest["run_id"]


def test_exception_writes_failed_manifest_then_propagates(tmp_path):
    with pytest.raises(RuntimeError, match="simulated failure"):
        with run_envelope(tmp_path, "dataset-sha256") as run_dir:
            raise RuntimeError("simulated failure")

    manifest = read_manifest(run_dir)
    assert manifest["status"] == "failed"
    assert manifest["finished_at"] is not None
    assert "simulated failure" in manifest["error"]


@pytest.mark.parametrize("fingerprint", ["", "   ", None])
def test_empty_or_missing_fingerprint_is_rejected(tmp_path, fingerprint):
    with pytest.raises((TypeError, ValueError), match="fingerprint"):
        with run_envelope(tmp_path, fingerprint):
            pytest.fail("invalid fingerprint should be rejected before entering the run")


def test_run_directory_is_inside_supplied_worktree(tmp_path):
    with run_envelope(tmp_path, "dataset-sha256") as run_dir:
        assert run_dir.parent == tmp_path / ".run"
        assert run_dir.is_relative_to(tmp_path)


def _event(run_dir, stage, row_in=3, row_out=2, active_tickers=1, duration_ms=12, null_counts=None):
    log_step_event(
        run_dir,
        stage=stage,
        row_in=row_in,
        row_out=row_out,
        active_tickers=active_tickers,
        duration_ms=duration_ms,
        null_counts=null_counts or {},
    )


def test_events_are_append_only_and_preserve_step_order(tmp_path):
    with run_envelope(tmp_path, "data") as run_dir:
        _event(run_dir, "load")
        _event(run_dir, "clean")

    lines = (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    records = [json.loads(line) for line in lines]
    assert [record["stage"] for record in records] == ["load", "clean"]


def test_event_captures_row_counts_active_tickers_and_nulls(tmp_path):
    with run_envelope(tmp_path, "data") as run_dir:
        _event(
            run_dir,
            "filter",
            row_in=4,
            row_out=3,
            active_tickers=2,
            null_counts={"close": 1, "volume": 2},
        )

    record = json.loads((run_dir / "events.jsonl").read_text(encoding="utf-8"))
    assert record["row_in"] == 4
    assert record["row_out"] == 3
    assert record["active_tickers"] == 2
    assert record["null_counts"] == {"close": 1, "volume": 2}


def test_failed_later_step_preserves_prior_event(tmp_path):
    with pytest.raises(RuntimeError, match="step two failed"):
        with run_envelope(tmp_path, "data") as run_dir:
            _event(run_dir, "step-one")
            raise RuntimeError("step two failed")

    records = [
        json.loads(line)
        for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert [record["stage"] for record in records] == ["step-one"]


@pytest.mark.parametrize(
    "changes",
    [
        {"stage": ""},
        {"row_in": -1},
        {"row_out": -1},
        {"active_tickers": -1},
        {"duration_ms": -1},
    ],
)
def test_invalid_step_values_are_rejected_without_writing(tmp_path, changes):
    values = {
        "stage": "valid",
        "row_in": 3,
        "row_out": 2,
        "active_tickers": 1,
        "duration_ms": 12,
        "null_counts": {},
    }
    values.update(changes)
    with run_envelope(tmp_path, "data") as run_dir:
        with pytest.raises((TypeError, ValueError), match="stage|row_in|row_out|active_tickers|duration_ms"):
            log_step_event(run_dir, **values)
        assert not (run_dir / "events.jsonl").exists()


def test_schema_validation_records_event_only_during_active_run(tmp_path):
    import polars as pl
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
    from schema import validate_schema

    frame = pl.DataFrame(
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
        }
    )
    validate_schema(frame)
    with run_envelope(tmp_path, "data") as run_dir:
        validate_schema(frame)

    event = json.loads((run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert event["stage"] == "validate_schema"
    assert event["row_in"] == event["row_out"] == 0


def test_every_event_has_utc_iso8601_timestamp_including_schema_hook(tmp_path):
    """Falsify [OBS-17] for direct events and schema-validation hook events."""
    import polars as pl

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
    from schema import validate_schema

    frame = pl.DataFrame(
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
        }
    )
    with run_envelope(tmp_path, "data") as run_dir:
        _event(run_dir, "direct-step")
        validate_schema(frame)

    records = [
        json.loads(line)
        for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert [record["stage"] for record in records] == ["direct-step", "validate_schema"]
    for record in records:
        timestamp = record.get("timestamp")
        assert isinstance(timestamp, str) and timestamp.strip()
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        assert parsed.tzinfo is not None
        assert parsed.utcoffset() == timezone.utc.utcoffset(parsed)


def _write_metrics(**changes):
    values = {
        "holidays_skipped": 2,
        "delistings_closed": 1,
        "trades_executed": 7,
        "trades_blocked_by_buffer": 3,
        "avg_leverage": 0.8,
        "max_leverage": 1.2,
        "invalid_weight_count": 0,
    }
    values.update(changes)
    return write_trading_metrics(**values)


def test_valid_scorecard_writes_all_required_fields_as_json(tmp_path):
    expected = {
        "holidays_skipped": 2,
        "delistings_closed": 1,
        "trades_executed": 7,
        "trades_blocked_by_buffer": 3,
        "avg_leverage": 0.8,
        "max_leverage": 1.2,
        "invalid_weight_count": 0,
    }
    with run_envelope(tmp_path, "fixture") as run_dir:
        path = _write_metrics(**expected)

    assert path == run_dir / "metrics.json"
    assert json.loads(path.read_text(encoding="utf-8")) == expected


def test_known_trading_fixture_records_exact_metrics(tmp_path):
    with run_envelope(tmp_path, "fixture") as run_dir:
        path = _write_metrics(
            holidays_skipped=4,
            delistings_closed=2,
            trades_executed=9,
            trades_blocked_by_buffer=5,
            avg_leverage=0.625,
            max_leverage=1.5,
            invalid_weight_count=1,
        )

    assert json.loads(path.read_text(encoding="utf-8")) == {
        "holidays_skipped": 4,
        "delistings_closed": 2,
        "trades_executed": 9,
        "trades_blocked_by_buffer": 5,
        "avg_leverage": 0.625,
        "max_leverage": 1.5,
        "invalid_weight_count": 1,
    }
    assert (run_dir / "metrics.json").exists()


@pytest.mark.parametrize("field", ["avg_leverage", "max_leverage"])
@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_leverage_is_rejected_without_file(tmp_path, field, value):
    with run_envelope(tmp_path, "fixture") as run_dir:
        with pytest.raises(ValueError, match="finite"):
            _write_metrics(**{field: value})
        assert not (run_dir / "metrics.json").exists()


@pytest.mark.parametrize(
    "changes",
    [
        {"holidays_skipped": -1},
        {"delistings_closed": -1},
        {"trades_executed": -1},
        {"trades_blocked_by_buffer": -1},
        {"invalid_weight_count": -1},
        {"max_leverage": 0.7},
    ],
)
def test_impossible_metrics_are_rejected_without_file(tmp_path, changes):
    with run_envelope(tmp_path, "fixture") as run_dir:
        with pytest.raises(ValueError, match="non-negative|max_leverage"):
            _write_metrics(**changes)
        assert not (run_dir / "metrics.json").exists()


def test_scorecard_overwrite_replaces_file_without_temp_debris(tmp_path):
    with run_envelope(tmp_path, "fixture") as run_dir:
        first_path = _write_metrics(trades_executed=3)
        second_path = _write_metrics(trades_executed=8)

    assert first_path == second_path == run_dir / "metrics.json"
    assert json.loads(second_path.read_text(encoding="utf-8"))["trades_executed"] == 8
    assert sorted(path.name for path in run_dir.iterdir()) == ["manifest.json", "metrics.json"]


def _inspect_run(tmp_path, run_id=None):
    script = Path(__file__).with_name("inspect_run.py")
    command = [sys.executable, str(script)]
    if run_id is not None:
        command.append(run_id)
    return subprocess.run(command, cwd=tmp_path, capture_output=True, text=True)


def _fixture_run(tmp_path, *, status="success", error=None, event_count=1, metrics=True):
    run_id = "20261126T120000.000000Z-test"
    run_dir = tmp_path / ".run" / run_id
    run_dir.mkdir(parents=True)
    manifest = {
        "run_id": run_id, "status": status, "git_commit": "abc1234",
        "git_dirty": False, "error": error,
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    records = [
        {"stage": f"stage-{index}", "row_in": 10, "row_out": 10,
         "active_tickers": 2, "null_counts": {}}
        for index in range(event_count)
    ]
    (run_dir / "events.jsonl").write_text(
        "".join(json.dumps(record) + "\n" for record in records), encoding="utf-8"
    )
    if metrics:
        scorecard = {
            "holidays_skipped": 2, "delistings_closed": 1, "trades_executed": 7,
            "trades_blocked_by_buffer": 3, "avg_leverage": 0.8,
            "max_leverage": 1.2, "invalid_weight_count": 0,
        }
        (run_dir / "metrics.json").write_text(json.dumps(scorecard), encoding="utf-8")
    (tmp_path / ".run" / "latest").write_text(run_id + "\n", encoding="utf-8")
    return run_id


def test_inspect_run_summarizes_healthy_run_and_all_metrics(tmp_path):
    _fixture_run(tmp_path)
    result = _inspect_run(tmp_path)
    assert result.returncode == 0
    assert "success" in result.stdout
    assert "stage-0" in result.stdout
    for field in (
        "holidays_skipped", "delistings_closed", "trades_executed",
        "trades_blocked_by_buffer", "avg_leverage", "max_leverage",
        "invalid_weight_count",
    ):
        assert field in result.stdout
    assert len(result.stdout.splitlines()) <= 40


def test_inspect_run_spotlights_crash_and_absent_metrics(tmp_path):
    run_id = _fixture_run(tmp_path, status="failed", error="bad input", metrics=False)
    result = _inspect_run(tmp_path, run_id)
    assert result.returncode == 0
    assert "failed" in result.stdout
    assert "bad input" in result.stdout
    assert "stage-0" in result.stdout
    assert "no metrics" in result.stdout.lower()


def test_inspect_run_flags_row_drops_and_nulls(tmp_path):
    run_id = _fixture_run(tmp_path)
    event_path = tmp_path / ".run" / run_id / "events.jsonl"
    event_path.write_text(json.dumps({
        "stage": "clean", "row_in": 10, "row_out": 8,
        "active_tickers": 2, "null_counts": {"close": 1},
    }) + "\n", encoding="utf-8")
    result = _inspect_run(tmp_path, run_id)
    assert result.returncode == 0
    assert "clean" in result.stdout
    assert "drop" in result.stdout.lower()
    assert "null" in result.stdout.lower()


def test_inspect_run_output_stays_bounded_for_large_event_logs(tmp_path):
    run_id = _fixture_run(tmp_path, event_count=150)
    result = _inspect_run(tmp_path, run_id)
    assert result.returncode == 0
    assert len(result.stdout.splitlines()) <= 40
    assert "150" in result.stdout or "stage-149" in result.stdout


def test_inspect_run_missing_latest_has_short_clean_error(tmp_path):
    result = _inspect_run(tmp_path)
    assert result.returncode != 0
    message = result.stderr + result.stdout
    assert "latest" in message.lower()
    assert "not found" in message.lower() or "does not exist" in message.lower()
    assert "traceback" not in message.lower()
    assert len(message.splitlines()) <= 3
