import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "app"
FORBIDDEN = {
    "api/part.py": ("sqlalchemy", "app.repos"),
    "api/supplier.py": ("sqlalchemy", "app.repos"),
    "api/delivery.py": ("sqlalchemy", "app.repos"),
    "api/workshop.py": ("sqlalchemy", "app.repos"),
    "api/issue.py": ("sqlalchemy", "app.repos"),
    "api/system.py": ("sqlalchemy", "app.repos"),
    "api/deps.py": ("sqlalchemy",),
    "services": ("fastapi", "starlette", "app.api"),
    "repos": ("fastapi", "starlette", "app.api", "app.services"),
    "core": ("app.",),
}


def imports(path: Path) -> list[str]:
    names: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


def test_forbidden_imports() -> None:
    errors = []
    for target, banned in FORBIDDEN.items():
        path = ROOT / target
        for file in [path] if path.is_file() else path.glob("*.py"):
            errors += [
                f"{file.relative_to(ROOT.parent).as_posix()}: {name}"
                for name in imports(file)
                if name.startswith(banned)
            ]
    assert not errors, "заборонені імпорти: " + ", ".join(errors)
