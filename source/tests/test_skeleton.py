import importlib
import pytest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]


def test_packages_import():
    for name in ("billdecoder", "app"):
        mod = importlib.import_module(name)
        assert mod.__file__ is not None, f"{name} is a namespace package, needs __init__.py"


def test_required_dirs_exist():
    for d in ["prompts", "eval", "cache", "logs", "docs", "docs/ai"]:
        assert (SOURCE / d).is_dir(), d
    assert (SOURCE / "docs" / "decisions.md").is_file()


def test_gitignore_keeps_cache_and_logs():
    path = SOURCE.parent / ".gitignore"
    if not path.is_file():
        pytest.skip("no repo-root .gitignore in a ZIP submission layout")
    text = path.read_text()
    for must_ignore in [".env", ".venv/", "__pycache__/", ".pytest_cache/", "dist/", "*.zip"]:
        assert must_ignore in text
    lines = {ln.strip().strip("/") for ln in text.splitlines()}
    assert not lines & {"cache", "logs", "source/cache", "source/logs", "*.jsonl", "*.json"}
