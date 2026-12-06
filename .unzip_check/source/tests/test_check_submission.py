import csv
import json
from pathlib import Path

import pytest

from billdecoder.check_submission import check, main
from billdecoder.schema import LEVEL1_KEYS

GOOD = {k: None for k in LEVEL1_KEYS}
GOOD.update(provider="KE", tariff="A1-R", bill_month="2026-03", due_date="2026-03-22",
            units_consumed=120, charges=[{"type": "energy", "amount": 1500.5}],
            taxes=[{"type": "gst", "amount": 10}], current_bill=1510.5)
ANS = "Your bill shows 120 units for March 2026, based on the printed units."


def write(path: Path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def make(tmp_path, l1=None, l2=None):
    t, o = tmp_path / "t", tmp_path / "o"
    t.mkdir(); o.mkdir()
    write(t / "level1.csv", ["bill_id", "json"], [["B1", ""], ["B2", ""]])
    q = [["B1", "Q1", "What, exactly?", ""], ["B1", "Q2", "Other?", ""], ["B2", "Q1", "What, exactly?", ""]]
    write(t / "level2.csv", ["bill_id", "question_id", "question", "answer"], q)
    l1 = l1 or [["B1", json.dumps(GOOD, separators=(",", ":"))], ["B2", json.dumps(GOOD, separators=(",", ":"))]]
    l2 = l2 or [r[:3] + [ANS] for r in q]
    write(o / "level1.csv", ["bill_id", "json"], l1)
    write(o / "level2.csv", ["bill_id", "question_id", "question", "answer"], l2)
    return t, o


def failed(tmp_path, **kw):
    t, o = make(tmp_path, **kw)
    return [c for c in check(t, o) if not c.ok]


def test_passes_on_good(tmp_path):
    t, o = make(tmp_path)
    lines = check(t, o)
    assert lines and all(c.ok for c in lines)
    assert main(["--templates", str(t), "--out", str(o)]) == 0


def test_missing_row(tmp_path):
    t, o = make(tmp_path)
    rows = list(csv.reader((o / "level2.csv").open(encoding="utf-8")))[:-1]
    write(o / "level2.csv", rows[0], rows[1:])
    assert any(not c.ok for c in check(t, o))
    assert main(["--templates", str(t), "--out", str(o)]) != 0


def test_empty_answer(tmp_path):
    q = [["B1", "Q1", "What, exactly?", " "], ["B1", "Q2", "Other?", ANS], ["B2", "Q1", "What, exactly?", ANS]]
    assert failed(tmp_path, l2=q)


def test_bad_key_order(tmp_path):
    d = dict(reversed(list(GOOD.items())))
    assert failed(tmp_path, l1=[["B1", json.dumps(d)], ["B2", json.dumps(GOOD)]])


def test_string_number(tmp_path):
    d = dict(GOOD, units_consumed="120")
    assert failed(tmp_path, l1=[["B1", json.dumps(d)], ["B2", json.dumps(GOOD)]])


def test_bad_date_and_enum(tmp_path):
    d = dict(GOOD, due_date="22/03/2026", provider="XX")
    assert failed(tmp_path, l1=[["B1", json.dumps(d)], ["B2", json.dumps(GOOD)]])


def test_bad_charge_type(tmp_path):
    d = dict(GOOD, charges=[{"type": "bogus", "amount": 1}])
    assert failed(tmp_path, l1=[["B1", json.dumps(d)], ["B2", json.dumps(GOOD)]])


def test_urdu_answer(tmp_path):
    q = [["B1", "Q1", "What, exactly?", "یہ آپ کا بل ہے"], ["B1", "Q2", "Other?", ANS], ["B2", "Q1", "What, exactly?", ANS]]
    assert failed(tmp_path, l2=q)


def test_pii(tmp_path):
    q = [["B1", "Q1", "What, exactly?", ANS + " CNIC 35202-1234567-1"], ["B1", "Q2", "Other?", ANS + " ref 12345678901"],
         ["B2", "Q1", "What, exactly?", ANS + " consumer no 55"]]
    assert len([c for c in failed(tmp_path, l2=q)]) >= 1


def test_multiline_json_fails(tmp_path):
    d = json.dumps(GOOD, indent=1)
    assert failed(tmp_path, l1=[["B1", d], ["B2", json.dumps(GOOD)]])
