"""Falsification tests for the Obsidian-native board Builder handoff."""

import importlib.util
import json
import os
from pathlib import Path

BOARD_DIR = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("generate_board", BOARD_DIR / "generate_board.py")
generate_board_module = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(generate_board_module)

LIVE_FILES = ("pipeline_status.md", "contract_radar.md", "runtime_pulse.md")
METRICS = (
    "holidays_skipped", "delistings_closed", "trades_executed",
    "trades_blocked_by_buffer", "avg_leverage", "max_leverage",
    "invalid_weight_count",
)


def _fixture(root: Path) -> None:
    (root / "src/data").mkdir(parents=True)
    (root / "src/observability").mkdir(parents=True)
    (root / "src/data/CONSTRAINTS.md").write_text(
        "[DATA-01] Verified rule.\n[DATA-99] Contract without enforcement.\n",
        encoding="utf-8",
    )
    (root / "src/data/test_rules.py").write_text("# [DATA-01]\n", encoding="utf-8")
    (root / "src/observability/CONSTRAINTS.md").write_text(
        "[OBS-01] Another contract.\n", encoding="utf-8"
    )
    (root / "src/observability/test_rules.py").write_text(
        "# [OBS-01] verified; [OBS-88] ghost reference\n", encoding="utf-8"
    )
    (root / "OBSERVABILITY.md").write_text(
        "[OBS-77] Root-level rule without test or lint enforcement.\n",
        encoding="utf-8",
    )
    (root / "PROGRESS.md").write_text(
        "## Current Phase\n**Milestone Alpha**\n- Active Role: `Verifier`\n",
        encoding="utf-8",
    )
    run = root / ".run/run-001"
    run.mkdir(parents=True)
    (root / ".run/latest").write_text("run-001\n", encoding="utf-8")
    (run / "manifest.json").write_text(
        json.dumps({"run_id": "run-001", "status": "success"}), encoding="utf-8"
    )
    (run / "metrics.json").write_text(
        json.dumps(dict.fromkeys(METRICS, 0)), encoding="utf-8"
    )
    (run / "events.jsonl").write_text('{"stage":"fixture-step"}\n', encoding="utf-8")


def _generate(root: Path) -> None:
    generate_board_module.generate_board(root)


def test_live_truth_files_are_complete_and_atomically_replaced(tmp_path, monkeypatch):
    _fixture(tmp_path)
    real_replace = os.replace
    replaced_destinations = []

    def record_replace(source, destination, *args, **kwargs):
        replaced_destinations.append(Path(destination))
        return real_replace(source, destination, *args, **kwargs)

    monkeypatch.setattr(os, "replace", record_replace)
    _generate(tmp_path)
    live = tmp_path / "vault/_live"
    modules = sorted(path.name for path in (tmp_path / "src").iterdir() if path.is_dir())
    expected = {*LIVE_FILES, *(f"{module}_status.md" for module in modules)}
    assert {path.name for path in live.iterdir()} == expected
    for path in live.iterdir():
        assert path.is_file() and path.read_text(encoding="utf-8").strip()
    assert {live / name for name in expected} <= set(replaced_destinations)
    assert not [path for path in live.iterdir() if ".tmp" in path.name]


def test_pipeline_status_reports_milestone_role_and_module_health(tmp_path):
    _fixture(tmp_path)
    _generate(tmp_path)
    content = (tmp_path / "vault/_live/pipeline_status.md").read_text(encoding="utf-8")
    assert "Milestone Alpha" in content and "Verifier" in content
    assert "data" in content and "observability" in content


def test_contract_radar_uses_callouts_and_surfaces_orphan_and_ghost_rules(tmp_path):
    _fixture(tmp_path)
    _generate(tmp_path)
    content = (tmp_path / "vault/_live/contract_radar.md").read_text(encoding="utf-8")
    assert "[!danger]" in content and "DATA-99" in content
    assert "[!warning]" in content and "OBS-88" in content
    assert "[!success]" in content and "DATA-01" in content and "OBS-01" in content


def test_root_contract_rule_without_test_reference_is_danger(tmp_path):
    _fixture(tmp_path)
    _generate(tmp_path)
    content = (tmp_path / "vault/_live/contract_radar.md").read_text(encoding="utf-8")
    assert "> [!danger] OBS-77" in content


def test_runtime_pulse_has_latest_manifest_seven_metrics_and_events(tmp_path):
    _fixture(tmp_path)
    _generate(tmp_path)
    content = (tmp_path / "vault/_live/runtime_pulse.md").read_text(encoding="utf-8")
    assert "run-001" in content and "success" in content and "fixture-step" in content
    assert all(metric in content for metric in METRICS)


def test_runtime_pulse_has_clean_empty_state_without_run(tmp_path):
    _fixture(tmp_path)
    (tmp_path / ".run/latest").unlink()
    _generate(tmp_path)
    content = (tmp_path / "vault/_live/runtime_pulse.md").read_text(encoding="utf-8")
    assert "No run recorded" in content


def test_missing_nodes_are_seeded_with_live_embeds(tmp_path):
    _fixture(tmp_path)
    nodes = tmp_path / "vault/nodes"
    _generate(tmp_path)
    for module in ("data", "observability"):
        node = nodes / f"{module}.md"
        assert node.exists()
        assert f"[[_live/{module}_status.md]]" in node.read_text(encoding="utf-8")


def test_existing_custom_node_is_preserved_byte_for_byte(tmp_path):
    _fixture(tmp_path)
    nodes = tmp_path / "vault/nodes"
    nodes.mkdir(parents=True)
    custom = b"Human-authored intuition\r\nKeep these exact bytes.\n"
    node = nodes / "data.md"
    node.write_bytes(custom)
    _generate(tmp_path)
    assert node.read_bytes() == custom


def test_missing_canvas_is_seeded_with_four_clusters_and_labeled_flow_edges(tmp_path):
    _fixture(tmp_path)
    _generate(tmp_path)
    canvas = tmp_path / "vault/Architecture.canvas"
    document = json.loads(canvas.read_text(encoding="utf-8"))
    serialized = json.dumps(document)
    for cluster in ("Governance", "Core Engine Modules", "Global Guardrails", "Live Truth"):
        assert cluster in serialized
    assert "vault/nodes/" in serialized and "vault/_live/" in serialized
    assert document.get("edges")
    assert all(edge.get("label") for edge in document["edges"])


def test_canvas_file_cards_have_zero_overlap_and_left_to_right_swimlanes(tmp_path):
    _fixture(tmp_path)
    (tmp_path / "src/board").mkdir()
    _generate(tmp_path)
    document = json.loads((tmp_path / "vault/Architecture.canvas").read_text(encoding="utf-8"))
    cards = [node for node in document["nodes"] if node.get("type") == "file"]

    def overlaps(left, right):
        return (
            left["x"] < right["x"] + right["width"]
            and right["x"] < left["x"] + left["width"]
            and left["y"] < right["y"] + right["height"]
            and right["y"] < left["y"] + left["height"]
        )

    assert all(not overlaps(a, b) for index, a in enumerate(cards) for b in cards[index + 1 :])
    by_file = {node.get("file"): node for node in cards}
    governance = ("AGENTS.md", "PROGRESS.md", "COO.md", "Makefile")
    core = ("vault/nodes/data.md", "vault/nodes/observability.md", "vault/nodes/board.md")
    live = (
        "vault/_live/pipeline_status.md",
        "vault/_live/contract_radar.md",
        "vault/_live/runtime_pulse.md",
    )
    assert all(path in by_file for path in (*governance, *core, *live))
    gov_x = max(by_file[path]["x"] for path in governance)
    core_x = min(by_file[path]["x"] for path in core)
    core_right = max(by_file[path]["x"] for path in core)
    live_x = min(by_file[path]["x"] for path in live)
    assert gov_x < core_x < live_x
    assert core_right < live_x


def test_custom_canvas_is_preserved_byte_for_byte(tmp_path):
    _fixture(tmp_path)
    canvas = tmp_path / "vault/Architecture.canvas"
    canvas.parent.mkdir(parents=True)
    custom = b'{ "human": ["keep spacing", 17] }\n'
    canvas.write_bytes(custom)
    _generate(tmp_path)
    assert canvas.read_bytes() == custom


def test_theory_and_decisions_are_completely_untouched(tmp_path):
    _fixture(tmp_path)
    for name in ("theory", "decisions"):
        directory = tmp_path / "vault" / name
        directory.mkdir(parents=True)
        (directory / "human.md").write_bytes(b"Human content\r\n")
    before = {
        path.relative_to(tmp_path): path.read_bytes()
        for name in ("theory", "decisions")
        for path in (tmp_path / "vault" / name).rglob("*")
        if path.is_file()
    }
    _generate(tmp_path)
    after = {
        path.relative_to(tmp_path): path.read_bytes()
        for name in ("theory", "decisions")
        for path in (tmp_path / "vault" / name).rglob("*")
        if path.is_file()
    }
    assert after == before


def test_empty_human_owned_directories_are_not_created(tmp_path):
    _fixture(tmp_path)
    _generate(tmp_path)
    assert not (tmp_path / "vault/theory").exists()
    assert not (tmp_path / "vault/decisions").exists()
