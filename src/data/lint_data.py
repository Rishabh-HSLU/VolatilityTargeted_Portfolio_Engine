"""AST checks for prohibited schema coercion and backfilling ([DATA-17])."""

import ast
from pathlib import Path
import sys


DATA_DIR = Path(__file__).resolve().parent
FORBIDDEN_NAMES = {"Float32", "float32", "bfill", "backward_fill"}
FORBIDDEN_METHODS = {"cast", "fill_null", "unique", "drop"}


def main() -> int:
    violations: list[str] = []
    # Contract tests must name forbidden dtypes to prove they are rejected.
    for path in sorted(DATA_DIR.glob("*.py")):
        if path.name.startswith("test_"):
            continue
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
                violations.append(f"{path.name}:{node.lineno}: forbidden name {node.id}")
            elif isinstance(node, ast.Attribute):
                if node.attr in FORBIDDEN_NAMES:
                    violations.append(f"{path.name}:{node.lineno}: forbidden name {node.attr}")
                if path.name == "schema.py" and node.attr in FORBIDDEN_METHODS:
                    violations.append(f"{path.name}:{node.lineno}: forbidden method {node.attr}()")
    if violations:
        sys.stdout.write("Data lint violations:\n" + "\n".join(violations) + "\n")
        return 1
    sys.stdout.write("Data lint passed.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
