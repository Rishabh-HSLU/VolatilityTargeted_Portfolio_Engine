"""Short human-readable summaries for observability run artifacts."""

from pathlib import Path
import json
import sys


def build_run_summary(workspace_root: str | Path, run_id: str | None = None) -> str:
    """Return a compact, human-readable summary for the latest or named run."""
    run_root = Path(workspace_root) / ".run"
    if run_id is None:
        latest = run_root / "latest"
        if not latest.is_file():
            raise FileNotFoundError(".run/latest not found")
        run_id = latest.read_text(encoding="utf-8").strip()
        if not run_id:
            raise FileNotFoundError(".run/latest is empty")

    run_dir = run_root / run_id
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"manifest.json not found for run {run_id}")
    manifest = _read_json(manifest_path)

    lines = [
        f"Run: {_one_line(manifest.get('run_id', run_id), 160)}",
        f"Status: {_one_line(manifest.get('status', 'unknown'), 80)}",
        f"Git commit: {_one_line(manifest.get('git_commit', ''), 100)}",
        f"Git dirty: {manifest.get('git_dirty', 'unknown')}",
    ]
    if manifest.get("status") == "failed":
        lines.append(f"Error: {_one_line(manifest.get('error') or 'unspecified failure', 180)}")

    events_path = run_dir / "events.jsonl"
    events = []
    if events_path.is_file():
        for raw_line in events_path.read_text(encoding="utf-8").splitlines():
            if raw_line.strip():
                try:
                    events.append(json.loads(raw_line))
                except json.JSONDecodeError:
                    events.append({"stage": "invalid event record"})
    lines.extend(["Steps:", f"  {len(events)} recorded"])
    # Leave room for the cover sheet and all seven metrics, even for large logs.
    max_events = 18
    visible = events[-max_events:]
    omitted = len(events) - len(visible)
    if omitted:
        lines.append(f"  ... {omitted} earlier steps omitted")
    if not events:
        lines.append("  No steps recorded")
    for event in visible:
        stage = _one_line(event.get("stage", "unknown stage"), 90)
        flags = []
        row_in, row_out = event.get("row_in"), event.get("row_out")
        if isinstance(row_in, int) and isinstance(row_out, int) and row_out < row_in:
            flags.append(f"dropped rows ({row_in} -> {row_out})")
        null_counts = event.get("null_counts")
        if isinstance(null_counts, dict):
            missing = {name: count for name, count in null_counts.items()
                       if isinstance(count, (int, float)) and count > 0}
            if missing:
                flags.append("nulls: " + ", ".join(f"{name}={count}" for name, count in missing.items()))
        suffix = f" [FLAG: {'; '.join(flags)}]" if flags else ""
        lines.append(f"  {stage}{suffix}")

    lines.append("Trading metrics:")
    metrics_path = run_dir / "metrics.json"
    if metrics_path.is_file():
        metrics = _read_json(metrics_path)
        for field in (
            "holidays_skipped", "delistings_closed", "trades_executed",
            "trades_blocked_by_buffer", "avg_leverage", "max_leverage",
            "invalid_weight_count",
        ):
            lines.append(f"  {field}: {metrics.get(field, 'missing')}")
    else:
        lines.append("  No metrics recorded")
    return "\n".join(lines)


def _read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    return value


def _one_line(value: object, limit: int) -> str:
    text = " ".join(str(value if value is not None else "").split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def main(argv: list[str] | None = None) -> int:
    """CLI entry point; the workspace is the repository root by default."""
    arguments = sys.argv[1:] if argv is None else argv
    run_id = arguments[0] if arguments else None
    try:
        summary = build_run_summary(Path.cwd(), run_id)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        sys.stderr.write(f"inspect-run: {_one_line(exc, 200)}\n")
        return 2
    sys.stdout.write(summary)
    if not summary.endswith("\n"):
        sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
