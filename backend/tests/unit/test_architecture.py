"""Giữ chiều phụ thuộc giữa các tầng: API → service → RAG → storage (xem docs/architecture/code-guide.md).

Test đọc câu lệnh import (kể cả import trong hàm) bằng ast, không chạy code.
"""
import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "app"


def imported_modules(path: Path) -> set[str]:
    modules = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
        elif isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
    return modules


def violations(folder: str, forbidden: tuple[str, ...], allowed: dict[str, set[str]] | None = None) -> list[str]:
    allowed = allowed or {}
    found = []
    for path in sorted((APP / folder).rglob("*.py")):
        name = path.relative_to(APP).as_posix()
        for module in imported_modules(path):
            if module.startswith(forbidden) and module not in allowed.get(name, set()):
                found.append(f"{name} imports {module}")
    return found


def test_text_helpers_do_not_depend_on_the_project():
    assert not {module for module in imported_modules(APP / "text.py") if module.startswith("app")}


def test_storage_does_not_import_upper_layers():
    # Nợ kiến trúc còn lại (K2 trong roadmap): Qdrant đọc cấu hình embedding từ tầng RAG.
    known = {"storage/qdrant/collections.py": {"app.rag.embeddings"},
             "storage/qdrant/vector_store.py": {"app.rag.embeddings"}}
    assert violations("storage", ("app.rag", "app.services", "app.api"), known) == []


def test_rag_does_not_import_services():
    assert violations("rag", ("app.services",)) == []
