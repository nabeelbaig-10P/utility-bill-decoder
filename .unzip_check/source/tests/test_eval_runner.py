import json
from types import SimpleNamespace

from eval import run_eval as R

G = {"provider": "KE", "tariff": "A-1", "units_consumed": 100, "total_taxes": None,
     "charges": [{"type": "energy", "amount": 10.0}, {"type": "fixed", "amount": 5}],
     "taxes": []}


def _by(results):
    return {r.field: r for r in results}


def test_exact_and_number_normalisation():
    got = dict(G, units_consumed=100.0, tariff=" a-1 ")
    r = _by(R.score_bill(G, got, {}))
    assert r["units_consumed"].correct and r["tariff"].correct


def test_numeric_string_vs_number():
    r = _by(R.score_bill(G, dict(G, units_consumed="100"), {}))
    assert r["units_consumed"].correct


def test_correct_null_and_wrong_null():
    assert _by(R.score_bill(G, dict(G), {}))["total_taxes"].correct
    assert not _by(R.score_bill(G, dict(G, total_taxes=5), {}))["total_taxes"].correct
    assert not _by(R.score_bill(G, dict(G, units_consumed=None), {}))["units_consumed"].correct


def test_lists_are_multisets():
    got = dict(G, charges=[{"type": "fixed", "amount": 5.0}, {"type": "energy", "amount": 10}])
    assert _by(R.score_bill(G, got, {}))["charges"].correct
    got = dict(G, charges=[{"type": "fixed", "amount": 5}])
    assert not _by(R.score_bill(G, got, {}))["charges"].correct
    got = dict(G, charges=[{"type": "fixed", "amount": 5}, {"type": "fixed", "amount": 5}])
    assert not _by(R.score_bill(G, got, {}))["charges"].correct


def test_missing_key_wrong_and_status_recorded():
    got = {k: v for k, v in G.items() if k != "tariff"}
    r = _by(R.score_bill(G, got, {"tariff": "uncertain"}))
    assert not r["tariff"].correct and r["tariff"].status == "uncertain"


def test_provider_of():
    assert R.provider_of("KESC_0008") == "KE"
    assert R.provider_of("LESCO_0005") == "LESCO"


def _res(bill, field, ok, status="agreed"):
    return R.FieldResult(bill, field, ok, "e", "g", status)


def test_aggregate():
    rs = [_res("KESC_1", "a", True), _res("KESC_1", "b", False, "uncertain"),
          _res("LESCO_1", "a", False, "agreed"), _res("LESCO_1", "b", True, "math_resolved")]
    agg = R.aggregate(rs)
    assert agg["overall"] == 0.5 and agg["total"] == 4
    assert agg["per_field"]["a"] == 0.5
    assert agg["per_bill"]["KESC_1"] == 0.5
    assert set(agg["per_provider"]) == {"KE", "LESCO"}
    assert agg["uncertain_count"] == 1
    assert len(agg["mismatches"]) == 2
    assert agg["calibration"]["confident"] == {"n": 3, "accuracy": 2 / 3}
    assert agg["calibration"]["uncertain"] == {"n": 1, "accuracy": 0.0}


def _golden_dir(tmp_path, verified=True):
    d = tmp_path / "g"
    d.mkdir()
    (d / "KESC_0001.json").write_text(json.dumps({"bill_id": "KESC_0001", "_verified": verified, "level1": G}))
    (d / "LESCO_0002.json").write_text(json.dumps({"bill_id": "LESCO_0002", "_verified": True, "level1": G}))
    b = tmp_path / "b"
    b.mkdir()
    (b / "KESC_0001.png").write_bytes(b"x")
    (b / "LESCO_0002.jpg").write_bytes(b"y")
    return d, b


def test_evaluate_failure_counts_all_wrong_and_records_error(tmp_path):
    d, b = _golden_dir(tmp_path)

    def fake(img, name, *, use_cache=True):
        if name.startswith("LESCO"):
            raise RuntimeError("boom")
        return SimpleNamespace(level1=dict(G), field_status={})

    rep = R.evaluate(d, b, read_fn=fake)
    assert rep["errors"] == {"LESCO_0002": "boom"}
    assert rep["aggregate"]["per_bill"]["LESCO_0002"] == 0.0
    assert rep["aggregate"]["per_bill"]["KESC_0001"] == 1.0
    assert rep["unverified"] == ["KESC_0001"] or rep["unverified"] == []


def test_unverified_flag_and_report_writer(tmp_path):
    d, b = _golden_dir(tmp_path, verified=False)
    rep = R.evaluate(d, b, read_fn=lambda i, n, *, use_cache=True: SimpleNamespace(level1=dict(G), field_status={}))
    assert rep["unverified"] == ["KESC_0001"]
    md, js = R.write_report(rep, "train", tmp_path / "rep")
    assert md.read_text().startswith("# ") and "UNVERIFIED" in md.read_text()
    assert md.suffix == ".md" and js.suffix == ".json" and "_train" in md.name
    assert json.loads(js.read_text())["aggregate"]["overall"] == 1.0
    assert R.latest_accuracy("train", tmp_path / "rep") == 1.0
    assert R.latest_accuracy("test", tmp_path / "rep") is None
