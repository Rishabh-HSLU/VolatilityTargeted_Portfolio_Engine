"""Reject pandas imports anywhere under src/ using Python's AST."""

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


def main() -> int:
    violations: list[str] = []
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(alias.name == "pandas" or alias.name.startswith("pandas.") for alias in node.names):
                    violations.append(f"{path.relative_to(ROOT)}:{node.lineno}: pandas import")
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module == "pandas" or node.module.startswith("pandas."):
                    violations.append(f"{path.relative_to(ROOT)}:{node.lineno}: pandas import")
    if violations:
        print("Forbidden pandas imports:\n" + "\n".join(violations))
        return 1
    print("No pandas imports found in src/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
