"""Per-worktree run folder and manifest lifecycle."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import secrets
import subprocess
from contextvars import ContextVar, Token
from typing import Iterator


_ACTIVE_RUN_DIR: ContextVar[Path | None] = ContextVar("active_run_dir", default=None)


def active_run_dir() -> Path | None:
    """Return this context's active run directory, if any."""
    return _ACTIVE_RUN_DIR.get()


@contextmanager
def run_envelope(workspace_root: str | Path, input_fingerprint: str) -> Iterator[Path]:
    """Create and finalize one run under ``workspace_root/.run``.

    Yields the run directory and records its lifecycle in ``manifest.json``.
    """
    if not isinstance(input_fingerprint, str) or not input_fingerprint.strip():
        raise ValueError("input fingerprint must be a non-empty string")

    root = Path(workspace_root)
    run_root = root / ".run"
    run_root.mkdir(parents=True, exist_ok=True)

    started = datetime.now(timezone.utc)
    run_id = f"{started.strftime('%Y%m%dT%H%M%S.%fZ')}-{secrets.token_hex(3)}"
    run_dir = run_root / run_id
    run_dir.mkdir()

    commit = _git_value(root, "rev-parse", "HEAD")
    dirty = _git_value(root, "status", "--porcelain")
    manifest = {
        "run_id": run_id,
        "started_at": _timestamp(started),
        "finished_at": None,
        "git_commit": commit,
        "git_dirty": bool(dirty),
        "input_fingerprint": input_fingerprint.strip(),
        "status": "running",
        "error": None,
    }
    _write_manifest(run_dir, manifest)

    active_token: Token[Path | None] = _ACTIVE_RUN_DIR.set(run_dir)
    try:
        yield run_dir
    except BaseException as exc:
        manifest["status"] = "failed"
        manifest["finished_at"] = _timestamp(datetime.now(timezone.utc))
        manifest["error"] = f"{type(exc).__name__}: {exc}"
        _write_manifest(run_dir, manifest)
        _write_latest(run_root, run_id)
        raise
    else:
        manifest["status"] = "success"
        manifest["finished_at"] = _timestamp(datetime.now(timezone.utc))
        _write_manifest(run_dir, manifest)
        _write_latest(run_root, run_id)
    finally:
        _ACTIVE_RUN_DIR.reset(active_token)


def _timestamp(value: datetime) -> str:
    return value.isoformat(timespec="microseconds").replace("+00:00", "Z")


def _git_value(root: Path, *args: str) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return ""
    return result.stdout.strip()


def _atomic_text(path: Path, content: str) -> None:
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    try:
        with temporary.open("w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _write_manifest(run_dir: Path, manifest: dict[str, object]) -> None:
    serialized = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    _atomic_text(run_dir / "manifest.json", serialized)


def _write_latest(run_root: Path, run_id: str) -> None:
    _atomic_text(run_root / "latest", run_id + "\n")


def write_trading_metrics(
    *,
    holidays_skipped: int,
    delistings_closed: int,
    trades_executed: int,
    trades_blocked_by_buffer: int,
    avg_leverage: float,
    max_leverage: float,
    invalid_weight_count: int,
) -> Path:
    """Validate and atomically write the trading health scorecard."""
    counts = {
        "holidays_skipped": holidays_skipped,
        "delistings_closed": delistings_closed,
        "trades_executed": trades_executed,
        "trades_blocked_by_buffer": trades_blocked_by_buffer,
        "invalid_weight_count": invalid_weight_count,
    }
    for name, value in counts.items():
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{name} must be a non-negative integer")

    for name, value in (("avg_leverage", avg_leverage), ("max_leverage", max_leverage)):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be a finite number")
        if not math.isfinite(value):
            raise ValueError(f"{name} must be finite")
        if value < 0:
            raise ValueError(f"{name} must be non-negative")
    if max_leverage < avg_leverage:
        raise ValueError("max_leverage must be greater than or equal to avg_leverage")

    run_dir = active_run_dir()
    if run_dir is None:
        raise RuntimeError("trading metrics require an active run envelope")

    metrics = {
        **counts,
        "avg_leverage": avg_leverage,
        "max_leverage": max_leverage,
    }
    serialized = json.dumps(metrics, indent=2, sort_keys=True, allow_nan=False) + "\n"
    path = run_dir / "metrics.json"
    _atomic_text(path, serialized)
    return path


def log_step_event(
    run_dir: str | Path,
    *,
    stage: str,
    row_in: int,
    row_out: int,
    active_tickers: int,
    duration_ms: int,
    null_counts: dict[str, int],
) -> None:
    """Append one pipeline step record to the active run's events.jsonl."""
    if not isinstance(stage, str) or not stage.strip():
        raise ValueError("stage must be a non-empty string")
    for name, value in (("row_in", row_in), ("row_out", row_out),
                        ("active_tickers", active_tickers), ("duration_ms", duration_ms)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{name} must be a non-negative integer")
    if not isinstance(null_counts, dict):
        raise TypeError("null_counts must be a dictionary")
    for column, count in null_counts.items():
        if not isinstance(column, str) or not column:
            raise ValueError("null_counts keys must be non-empty strings")
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("null_counts values must be non-negative integers")

    target = Path(run_dir)
    if not target.is_dir():
        raise ValueError("run_dir must be an existing run directory")
    record = {
        "timestamp": _timestamp(datetime.now(timezone.utc)),
        "stage": stage.strip(),
        "row_in": row_in,
        "row_out": row_out,
        "active_tickers": active_tickers,
        "duration_ms": duration_ms,
        "null_counts": null_counts,
    }
    with (target / "events.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
