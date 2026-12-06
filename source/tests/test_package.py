import zipfile

from tools.package_submission import build_zip


def make_tree(root):
    for rel in ["output/level1.csv", "output/level2.csv", "demo/script.md", "source/README.md",
                "source/.env.example", "source/.env", "source/.venv/lib/x.py", "source/billdecoder/__pycache__/a.pyc",
                "source/.pytest_cache/v", "source/node_modules/n.js", "source/cache/llm/ab/abc.json",
                "train/bills/a.png", "dist/old.zip", ".git/config"]:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x")


def test_output_folder_has_only_csv_xlsx_json(tmp_path):
    make_tree(tmp_path)
    (tmp_path / "output" / "run_report.md").write_text("x")
    (tmp_path / "output" / "extra.json").write_text("{}")
    out = build_zip(tmp_path, tmp_path / "dist" / "submission.zip")
    names = [n for n in zipfile.ZipFile(out).namelist() if n.startswith("output/")]
    assert sorted(names) == ["output/extra.json", "output/level1.csv", "output/level2.csv"]


def test_zip_contains_only_submission_folders_and_no_secrets(tmp_path):
    make_tree(tmp_path)
    out = build_zip(tmp_path, tmp_path / "dist" / "submission.zip")
    names = set(zipfile.ZipFile(out).namelist())
    assert {"output/level1.csv", "output/level2.csv", "demo/script.md", "source/README.md",
            "source/.env.example", "source/cache/llm/ab/abc.json"} <= names
    assert not any(n.endswith("/.env") or n == "source/.env" for n in names)
    for bad in (".venv", "__pycache__", ".pytest_cache", "node_modules", "train/", "dist/", ".git/"):
        assert not any(bad in n for n in names), bad
