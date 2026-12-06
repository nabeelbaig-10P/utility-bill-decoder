from types import SimpleNamespace

from eval import stability as S


def test_compare_runs():
    runs = [{"a": 1, "charges": [{"type": "x", "amount": 1}]}, {"a": 2, "charges": [{"type": "x", "amount": 1.0}]}]
    out = S.compare_runs(runs)
    assert out["per_field"] == {"a": 0.0, "charges": 1.0}
    assert out["overall"] == 0.5 and out["unstable"] == ["a"]


def test_run_stability_uses_no_cache(tmp_path):
    g = tmp_path / "g"; g.mkdir()
    (g / "KESC_1.json").write_text('{"bill_id":"KESC_1","level1":{"a":1}}')
    b = tmp_path / "b"; b.mkdir(); (b / "KESC_1.png").write_bytes(b"x")
    calls = []
    n = iter([1, 1])

    def fake(img, name, *, use_cache=True):
        calls.append(use_cache)
        return SimpleNamespace(level1={"a": next(n)}, field_status={})

    rep = S.run_stability(g, b, runs=2, read_fn=fake)
    assert calls == [False, False] and rep["overall"] == 1.0
