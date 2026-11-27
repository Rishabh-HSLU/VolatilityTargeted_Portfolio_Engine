"""Generate the Obsidian-native live repository board."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

RULE_ID = re.compile(r"\b[A-Z][A-Z0-9]*-\d+\b")
METRICS = (
    "holidays_skipped", "delistings_closed", "trades_executed",
    "trades_blocked_by_buffer", "avg_leverage", "max_leverage",
    "invalid_weight_count",
)


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def _read(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return default


def _phase(root: Path) -> tuple[str, str]:
    text = _read(root / "PROGRESS.md")
    phase_match = re.search(r"## Current Phase\s*(.*?)(?=\n## |\Z)", text, re.S)
    phase = phase_match.group(1).strip() if phase_match else "Phase not recorded"
    role_match = re.search(r"Active Role:\s*`?([^`\n*]+)", phase)
    role = role_match.group(1).strip() if role_match else "Role not recorded"
    heading = re.search(r"\*\*(.*?)\*\*", phase)
    milestone = heading.group(1).strip() if heading else phase.splitlines()[0].strip()
    return milestone or "Phase not recorded", role


def _module_health(module: Path) -> str:
    sources = list(module.glob("*.py"))
    if not sources:
        return "No Python sources found"
    tests = list(module.glob("test_*.py"))
    return f"{len(sources)} Python source file(s); {'tests present' if tests else 'no local tests'}"


def _radar(root: Path) -> str:
    contracts: dict[str, str] = {}
    enforced: set[str] = set()
    references: set[str] = set()
    contract_paths = [root / "OBSERVABILITY.md", root / "BOARD.md"]
    contract_paths.extend((root / "src").glob("*/CONSTRAINTS.md"))
    for contract in sorted(contract_paths):
        for line in _read(contract).splitlines():
            match = RULE_ID.search(line)
            if match:
                contracts[match.group()] = line.strip()
    code_paths = list((root / "src").rglob("*.py"))
    scripts = root / "scripts"
    if scripts.is_dir():
        code_paths.extend(scripts.rglob("*.py"))
    for path in sorted(code_paths):
        body = _read(path)
        ids = set(RULE_ID.findall(body))
        if path.name.startswith(("test_", "lint_")):
            references.update(ids)
            enforced.update(ids)
    rows = ["# Contract Radar", "", "Rules found in repository contracts and their test/lint references.", ""]
    for rule, description in sorted(contracts.items()):
        if rule in enforced:
            callout = "success"
        else:
            callout = "danger"
        rows.extend((f"> [!{callout}] {rule}", f"> {description}", ""))
    for rule in sorted(references - contracts.keys()):
        rows.extend((f"> [!warning] {rule}", "> Referenced by test or lint code, but absent from module contracts.", ""))
    if not contracts and not references:
        rows.append("No contract rules or test/lint references found.")
    return "\n".join(rows).rstrip() + "\n"


def _runtime_pulse(root: Path) -> str:
    latest = _read(root / ".run/latest").strip()
    run_id = Path(latest).name if latest and latest not in {".", ".."} else ""
    run_dir = root / ".run" / run_id if run_id else None
    manifest_path = run_dir / "manifest.json" if run_dir else None
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path else None
        if not isinstance(manifest, dict):
            manifest = None
    except (OSError, ValueError, UnicodeError):
        manifest = None
    if not manifest:
        return "# Runtime Pulse\n\nNo run recorded.\n"
    rows = ["# Runtime Pulse", "", f"Run: `{manifest.get('run_id', run_id)}`", "", f"Status: {manifest.get('status', 'unknown')}", "", "## Trading metrics", ""]
    try:
        metrics: Any = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        metrics = None
    if isinstance(metrics, dict):
        rows.extend(f"- `{name}`: {metrics.get(name, 'not recorded')}" for name in METRICS)
    else:
        rows.append("No metrics recorded.")
    rows.extend(("", "## Recent events", ""))
    events_text = _read(run_dir / "events.jsonl")
    events = []
    for line in events_text.splitlines():
        try:
            value = json.loads(line)
            if isinstance(value, dict):
                events.append(value)
        except ValueError:
            continue
    for event in events[-10:]:
        rows.append(f"- {event.get('stage', 'step')}: {json.dumps(event, sort_keys=True, ensure_ascii=False)}")
    if not events:
        rows.append("No events recorded.")
    return "\n".join(rows) + "\n"


def _canvas(modules: list[str]) -> str:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    clusters = ["Governance", "Core Engine Modules", "Live Truth", "Global Guardrails"]
    col_x = (0, 440, 880)
    max_rows = max(4, len(modules), 3)
    col_height = 70 + max_rows * 82
    positions = [(0, 0), (440, 0), (880, 0), (0, col_height + 80)]
    cluster_sizes = [(380, col_height), (380, col_height), (380, col_height), (1260, 170)]
    for index, (label, (x, y), (width, height)) in enumerate(zip(clusters, positions, cluster_sizes)):
        nodes.append({"id": f"cluster{index}", "type": "group", "label": label, "x": x, "y": y, "width": width, "height": height, "color": "5"})
    entries = [
        ("AGENTS.md", "Governance", "Repository guidance"),
        ("PROGRESS.md", "Governance", "Active phase"),
        ("COO.md", "Governance", "Documentation sweep"),
        ("Makefile", "Governance", "Project commands"),
    ]
    entries.extend((f"vault/nodes/{name}.md", "Core Engine Modules", f"{name} module") for name in modules)
    entries.extend((f"vault/_live/{name}", "Live Truth", name.removesuffix(".md").replace("_", " ")) for name in ("pipeline_status.md", "contract_radar.md", "runtime_pulse.md"))
    entries.extend((file, "Global Guardrails", label) for file, label in (
        ("scripts/lint_no_pandas.py", "No pandas lint"),
        ("pyproject.toml", "Engine configuration"),
    ))
    id_for: dict[str, str] = {}
    row_for_cluster: dict[str, int] = {}
    for i, (file, cluster, label) in enumerate(entries):
        node_id = f"node{i}"
        id_for[file] = node_id
        row = row_for_cluster.get(cluster, 0)
        row_for_cluster[cluster] = row + 1
        x = col_x[clusters.index(cluster)] + 25 if cluster != "Global Guardrails" else 25 + row * 610
        y = (45 + row * 82) if cluster != "Global Guardrails" else col_height + 105
        width = 330 if cluster != "Global Guardrails" else 560
        cluster_id = f"cluster{clusters.index(cluster)}"
        nodes.append({"id": node_id, "type": "file", "file": file, "x": x, "y": y, "width": width, "height": 56, "label": label})
        edge_label = {
            "Governance": "routes work",
            "Core Engine Modules": "emits status",
            "Live Truth": "shows health",
            "Global Guardrails": "blocks drift",
        }[cluster]
        edges.append({"id": f"edge{i}", "fromNode": cluster_id, "fromSide": "right", "toNode": node_id, "toSide": "left", "label": edge_label})
    return json.dumps({"nodes": nodes, "edges": edges}, indent=2) + "\n"


def generate_board(root: Path) -> None:
    """Refresh generated live truth and seed absent human-owned board files."""
    root = Path(root)
    src = root / "src"
    modules = sorted(path for path in src.iterdir() if path.is_dir()) if src.is_dir() else []
    names = [path.name for path in modules]
    live = root / "vault/_live"
    milestone, role = _phase(root)
    pipeline = ["# Pipeline Status", "", f"**Active milestone:** {milestone}", f"**Active role:** {role}", "", "## Module health", ""]
    pipeline.extend(f"- **{module.name}:** {_module_health(module)}" for module in modules)
    outputs = {
        "pipeline_status.md": "\n".join(pipeline) + "\n",
        "contract_radar.md": _radar(root),
        "runtime_pulse.md": _runtime_pulse(root),
    }
    outputs.update({f"{module.name}_status.md": f"# {module.name} status\n\n{_module_health(module)}.\n" for module in modules})
    for name, content in outputs.items():
        _atomic_write(live / name, content)

    nodes_dir = root / "vault/nodes"
    for module in names:
        node = nodes_dir / f"{module}.md"
        if not node.exists():
            _atomic_write(node, f"# {module.capitalize()}\n\n![[_live/{module}_status.md]]\n")
    canvas = root / "vault/Architecture.canvas"
    if not canvas.exists():
        _atomic_write(canvas, _canvas(names))


if __name__ == "__main__":
    generate_board(Path(__file__).resolve().parents[2])
