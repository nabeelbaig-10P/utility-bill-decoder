import csv
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from billdecoder.batch import FILLER_ANSWER, run_batch

L1 = {"provider": "KE", "charges": []}


def setup(tmp_path):
    bills, t = tmp_path / "bills", tmp_path / "t"
    bills.mkdir(); t.mkdir()
    ids = ["Z1", "A2", "M3"]
    for i, n in zip(ids, ["png", "JPG", "webp"]):
        (bills / f"{i}.{n}").write_bytes(i.encode())
    with (t / "level1.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["bill_id", "json"]); [w.writerow([i, ""]) for i in ids]
    with (t / "level2.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["bill_id", "question_id", "question", "answer"])
        for i in ids:
            for q in ("Q1", "Q2"):
                w.writerow([i, q, f"{q}, why?", ""])
    return bills, t


def read_fn(data, filename, use_cache=True):
    if data == b"A2":
        raise RuntimeError("boom")
    return SimpleNamespace(level1=dict(L1, tariff=data.decode()), field_status={"tariff": "uncertain"}, validation=[])


def answer_fn(result, question, use_cache=True):
    return SimpleNamespace(text=f"{result.level1['tariff']} {question}")


def go(tmp_path, out):
    bills, t = setup(tmp_path) if not (tmp_path / "bills").exists() else (tmp_path / "bills", tmp_path / "t")
    events = []
    rep = run_batch(bills, t, out, read_fn=read_fn, answer_fn=answer_fn,
                    to_cell=lambda d: json.dumps(d, separators=(",", ":")),
                    progress=lambda k, m, f: events.append(k))
    return rep, events


def rows(p):
    return list(csv.reader(p.open(encoding="utf-8")))


def test_order_failure_and_report(tmp_path):
    out = tmp_path / "o"
    rep, events = go(tmp_path, out)
    r1, r2 = rows(out / "level1.csv"), rows(out / "level2.csv")
    assert [r[0] for r in r1] == ["bill_id", "Z1", "A2", "M3"]
    assert len(r2) == 7 and [r[1] for r in r2[1:3]] == ["Q1", "Q2"]
    assert r2[1][3] == "Z1 Q1, why?"
    assert r2[3][3] == FILLER_ANSWER and r2[4][3] == FILLER_ANSWER
    assert list(json.loads(r1[2][1]).keys())[0] == "provider" and len(json.loads(r1[2][1])) == 18
    assert all(c[1] and all(x[3] for x in r2[1:]) for c in r1[1:])
    assert "bill:A2" in events
    report = (out / "run_report.md").read_text(encoding="utf-8")
    assert "A2" in report and "tariff" in report
    assert rep.failed == ["A2"]


def test_identical_second_run(tmp_path):
    h = []
    for name in ("o1", "o2"):
        go(tmp_path, tmp_path / name)
        h.append([hashlib.sha256((tmp_path / name / f).read_bytes()).hexdigest()
                  for f in ("level1.csv", "level2.csv")])
    assert h[0] == h[1]


def test_failed_checks_lists_only_checks_with_passed_false(tmp_path):
    bills, t = setup(tmp_path)

    def rf(data, filename, use_cache=True):
        return SimpleNamespace(level1=dict(L1, tariff="x"), field_status={},
                               validation=[{"name": "a", "passed": True}, {"name": "b", "passed": False},
                                           {"name": "c", "passed": None}])
    rep = run_batch(bills, t, tmp_path / "o", read_fn=rf, answer_fn=answer_fn,
                    to_cell=lambda d: json.dumps(d, separators=(",", ":")))
    assert all(o.failed_checks == ["b"] for o in rep.outcomes)
