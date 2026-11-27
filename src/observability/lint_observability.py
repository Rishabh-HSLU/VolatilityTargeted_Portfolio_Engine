"""Static checks for repository boundaries ([OBS-02], [OBS-10])."""

import ast
from pathlib import Path
import sys


MODULE_DIR = Path(__file__).resolve().parent
REPO_ROOT = MODULE_DIR.parents[1]
DATA_DIR = REPO_ROOT / "src" / "data"


def main() -> int:
    violations: list[str] = []
    ignore_file = REPO_ROOT / ".gitignore"
    if not ignore_file.exists() or ".run/" not in ignore_file.read_text(encoding="utf-8").splitlines():
        violations.append(".gitignore must list .run/")

    for path in sorted((*MODULE_DIR.glob("*.py"), *DATA_DIR.glob("*.py"))):
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print":
                violations.append(f"{path.name}:{node.lineno}: bare print() is forbidden")
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                value = node.value
                if "/" + "tmp" in value or (value.startswith("/" + "home/") or value.startswith("/" + "Users/")):
                    violations.append(f"{path.name}:{node.lineno}: hardcoded absolute path")

    if violations:
        sys.stdout.write("Observability lint violations:\n" + "\n".join(violations) + "\n")
        return 1
    sys.stdout.write("Observability lint passed.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
