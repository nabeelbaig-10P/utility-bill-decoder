"""Build dist/submission.zip with exactly output/, source/ and demo/ (no secrets, venvs or caches).

Usage (from source/): .venv/bin/python -m tools.package_submission
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

INCLUDE = ("output", "source", "demo")
EXCLUDE_PARTS = {".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "node_modules", ".git", ".idea", "dist"}
EXCLUDE_NAMES = {".env"}


OUTPUT_SUFFIXES = {".csv", ".xlsx", ".json"}  # the portal rejects anything else inside output/


def _skip(rel: Path) -> bool:
    if rel.parts and rel.parts[0] == "output" and rel.suffix.lower() not in OUTPUT_SUFFIXES:
        return True
    return bool(set(rel.parts) & EXCLUDE_PARTS) or rel.name in EXCLUDE_NAMES or rel.suffix == ".pyc"


def build_zip(repo_root: Path, out_zip: Path) -> Path:
    repo_root, out_zip = Path(repo_root), Path(out_zip)
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    if out_zip.exists():
        out_zip.unlink()
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for top in INCLUDE:
            base = repo_root / top
            if not base.is_dir():
                continue
            for path in sorted(base.rglob("*")):
                rel = path.relative_to(repo_root)
                if path.is_file() and not _skip(rel):
                    z.write(path, rel.as_posix())
    return out_zip


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    out = build_zip(root, root / "dist" / "submission.zip")
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
    print(f"{out}  ({out.stat().st_size / 1e6:.1f} MB, {len(names)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
