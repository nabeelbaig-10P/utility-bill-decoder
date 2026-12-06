"""Every environment variable the code reads must be listed in .env.example."""

from __future__ import annotations

import ast
import re
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
ENV_EXAMPLE = SOURCE / ".env.example"


def _const_str(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _is_environ(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Attribute)
        and node.attr == "environ"
        and isinstance(node.value, ast.Name)
        and node.value.id == "os"
    )


def find_env_vars(code: str) -> set[str]:
    """Names read via os.environ[...], os.environ.get/setdefault, os.getenv, or g("NAME")."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.Subscript) and _is_environ(node.value):
            name = _const_str(node.slice)
            if name:
                found.add(name)
        elif isinstance(node, ast.Call) and node.args:
            f = node.func
            name = _const_str(node.args[0])
            if not name:
                continue
            if isinstance(f, ast.Attribute) and _is_environ(f.value) and f.attr in {"get", "setdefault", "pop"}:
                found.add(name)
            elif isinstance(f, ast.Attribute) and f.attr == "getenv" and isinstance(f.value, ast.Name) and f.value.id == "os":
                found.add(name)
            elif isinstance(f, ast.Name) and f.id == "g" and re.fullmatch(r"[A-Z][A-Z0-9_]+", name):
                found.add(name)
    return found


def code_env_vars() -> set[str]:
    names: set[str] = set()
    for folder in ("billdecoder", "app"):
        for path in (SOURCE / folder).rglob("*.py"):
            names |= find_env_vars(path.read_text(encoding="utf-8"))
    return names


def env_example_values() -> dict[str, str]:
    out: dict[str, str] = {}
    for line in ENV_EXAMPLE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def test_scanner_detects_all_read_styles() -> None:
    snippet = (
        "import os\n"
        "a = os.environ['AAA_ONE']\n"
        "b = os.environ.get('BBB_TWO', 'x')\n"
        "c = os.getenv('CCC_THREE')\n"
        "os.environ.setdefault('DDD_FOUR', '1')\n"
        "g = os.environ.get\n"
        "d = g('EEE_FIVE', 'y')\n"
        "e = other.get('not_env')\n"
    )
    assert find_env_vars(snippet) == {"AAA_ONE", "BBB_TWO", "CCC_THREE", "DDD_FOUR", "EEE_FIVE"}


def test_code_reads_some_variables() -> None:
    assert {"LLM_BACKEND", "EXTRACTOR_A"} <= code_env_vars()


def test_every_variable_read_is_in_env_example() -> None:
    missing = code_env_vars() - set(env_example_values())
    assert not missing, f"Add to .env.example: {sorted(missing)}"


def test_env_example_has_placeholder_keys_only() -> None:
    values = env_example_values()
    keys = {k: v for k, v in values.items() if k.endswith("_API_KEY")}
    assert keys, "expected *_API_KEY entries"
    for name, value in keys.items():
        assert value.startswith("your-"), f"{name} must be a 'your-...' placeholder"
    for value in values.values():
        assert not re.search(r"AIza[0-9A-Za-z_-]{20,}|sk-[A-Za-z0-9_-]{20,}", value)
