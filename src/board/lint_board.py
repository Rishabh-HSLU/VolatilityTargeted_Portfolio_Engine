"""Static checks for the Obsidian board verifier handoff."""

import ast
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[2]
BOARD_DIR = Path(__file__).resolve().parent


def main() -> int:
    violations: list[str] = []
    for path in sorted(BOARD_DIR.glob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError as error:
            violations.append(f"{path.name}:{error.lineno}: invalid Python syntax")
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id == "pandas":
                violations.append(f"{path.name}:{node.lineno}: pandas is forbidden")
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] == "pandas":
                        violations.append(f"{path.name}:{node.lineno}: pandas is forbidden")
            if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "pandas":
                violations.append(f"{path.name}:{node.lineno}: pandas is forbidden")

    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    if "vault/_live/" not in gitignore.splitlines():
        violations.append(".gitignore must exclude vault/_live/")
    agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    required_boundary = ("vault/theory/", "vault/decisions/", "vault/nodes/", "do not read or edit")
    if not all(term in agents for term in required_boundary):
        violations.append("AGENTS.md must declare the human-only vault ignore boundary")

    if violations:
        sys.stdout.write("Board lint violations:\n" + "\n".join(violations) + "\n")
        return 1
    sys.stdout.write("Board lint passed.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
