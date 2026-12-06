import hashlib

import pytest

from billdecoder import level1, pages, pipeline
from billdecoder.errors import ImageTooSmall, NotAnElectricityBill
from billdecoder.schema import BillResult, ExtendedBill, LineItem, Printed, LEVEL1_KEYS
from tests.test_extract import blank_wire
from tests.test_pipeline_read import Stub, good_wire, png, settings  # noqa: F401

SCALARS = [k for k in LEVEL1_KEYS if k not in ("provider", "charges", "taxes")]


def P(v):
    return Printed(raw=str(v), value=v)


def result(bill: ExtendedBill, status="agreed", sha="x", warnings=(), hits=0) -> BillResult:
    fs = {k: status for k in LEVEL1_KEYS}
    return BillResult(extended=bill, level1=level1.project(bill), field_status=fs, validation=[],
                      warnings=list(warnings), models_used=["google:m"], timings={"total_s": 1.0},
                      cache_hits=hits, image_sha=sha)


def front():
    return ExtendedBill(is_electricity_bill=True, provider="KE", tariff=P("A1-R"), bill_month=P("2026-04"),
                        current_bill=P(3430.24), arrears=P(-0.53), payable_within_due_date=P(3430),
                        payable_after_due_date=P(3716), due_date=P("2026-04-21"), image_quality="good",
                        notes_for_reader="front")


def back():
    item = lambda t, a: LineItem(type=t, amount=P(a))  # noqa: E731
    return ExtendedBill(is_electricity_bill=True, provider="KE", previous_reading=P(8819),
                        current_reading=P(8970), units_consumed=P(151), total_charges=P(2860.62),
                        total_taxes=P(569.62), charges=[item("fixed", 2860.62)], taxes=[item("gst", 569.62)],
                        net_metering_evidence=["a"], image_quality="poor", notes_for_reader="back")


def test_front_and_back_merge_all_fields():
    m = pages.merge_pages([result(front(), sha="a"), result(back(), "math_resolved", sha="b")])
    assert m.level1["current_bill"] == 3430.24 and m.level1["units_consumed"] == 151
    assert m.level1["taxes"] == [{"type": "gst", "amount": 569.62}]
    assert m.level1["charges"] == [{"type": "fixed", "amount": 2860.62}]
    assert m.field_status["current_bill"] == "agreed"
    assert m.field_status["units_consumed"] == "math_resolved"
    assert m.field_status["sanctioned_load_kw"] == "missing"
    assert m.level1["sanctioned_load_kw"] is None
    assert m.extended.image_quality == "poor"
    assert m.extended.net_metering_evidence == ["a"]
    assert m.extended.notes_for_reader == "front\nback"
    assert m.validation  # checks re-run on merged bill


def test_conflict_keeps_first_and_flags_uncertain():
    a, b = front(), front()
    b.current_bill = P(999.0)
    m = pages.merge_pages([result(a), result(b)])
    assert m.level1["current_bill"] == 3430.24
    assert m.field_status["current_bill"] == "uncertain"
    assert any("current_bill" in w for w in m.warnings)
    assert m.field_status["tariff"] == "agreed"


def test_lists_not_concatenated_and_unions_deduped():
    a, b = back(), back()
    b.net_metering_evidence = ["a", "b"]
    m = pages.merge_pages([result(a), result(b)])
    assert len(m.extended.charges) == 1 and len(m.extended.taxes) == 1
    assert m.extended.net_metering_evidence == ["a", "b"]


def test_page_order_only_matters_via_first_non_null():
    ab = pages.merge_pages([result(front(), sha="a"), result(back(), sha="b")])
    ba = pages.merge_pages([result(back(), sha="b"), result(front(), sha="a")])
    assert ab.level1 == ba.level1
    assert ab.image_sha != ba.image_sha


def test_merge_is_pure_and_sha_is_joined():
    rs = [result(front(), sha="a", hits=1, warnings=["w1"]), result(back(), sha="b", hits=2)]
    m1, m2 = pages.merge_pages(rs), pages.merge_pages(rs)
    assert m1.model_dump() == m2.model_dump()
    assert m1.image_sha == hashlib.sha256(b"a\nb").hexdigest()
    assert m1.cache_hits == 3 and m1.warnings[0] == "w1" and m1.timings["pages"] == 2
    assert m1.timings["total_s"] == 2.0 and m1.models_used == ["google:m"]


def _two_stubs(settings_):
    return Stub({"google": good_wire(), "anthropic": good_wire()})


def test_one_page_equals_read_bill(settings):
    img = png()
    one = pipeline.read_bill(img, "a.png", client=_two_stubs(settings), settings=settings)
    many = pipeline.read_bill_pages([(img, "a.png")], client=_two_stubs(settings), settings=settings)
    a, b = one.model_dump(), many.model_dump()
    a.pop("timings"), b.pop("timings")  # timings are wall-clock measurements, not results
    assert a == b


def test_two_pages_read_and_progress(settings):
    steps = []
    r = pipeline.read_bill_pages([(png(), "f.png"), (png(800, 1300), "b.png")], client=_two_stubs(settings),
                                 settings=settings, progress=lambda k, m, f: steps.append((k, f)))
    assert r.level1["current_bill"] == 3430.24
    assert r.field_status["current_bill"] == "agreed"
    assert r.timings["pages"] == 2
    fr = [f for _, f in steps]
    assert fr == sorted(fr) and 0 <= fr[0] and fr[-1] <= 1.0
    assert steps[0][0] == "opening" and steps[-1][0] == "finishing"
    again = pipeline.read_bill_pages([(png(), "f.png"), (png(800, 1300), "b.png")], client=_two_stubs(settings),
                                     settings=settings)
    assert again.image_sha == r.image_sha


def test_non_bill_page_skipped(settings):
    good = _two_stubs(settings)
    bad = Stub({"google": blank_wire(is_electricity_bill=False), "anthropic": blank_wire(is_electricity_bill=False)})
    clients = iter([good, bad])  # one client per page, in page order
    orig = pipeline._make_client
    try:
        pipeline._make_client = lambda s, u: next(clients)
        r = pipeline.read_bill_pages([(png(), "f.png"), (png(800, 1300), "x.png")], settings=settings)
    finally:
        pipeline._make_client = orig
    assert r.level1["current_bill"] == 3430.24


def test_all_non_bills_raise(settings):
    stub = Stub({"google": blank_wire(is_electricity_bill=False), "anthropic": blank_wire(is_electricity_bill=False)})
    with pytest.raises(NotAnElectricityBill):
        pipeline.read_bill_pages([(png(), "a.png"), (png(800, 1300), "b.png")], client=stub, settings=settings)


def test_other_error_propagates_only_if_no_page_succeeded(settings):
    stub = _two_stubs(settings)
    with pytest.raises(ImageTooSmall):
        pipeline.read_bill_pages([(png(100, 100), "a.png")], client=stub, settings=settings)
    r = pipeline.read_bill_pages([(png(), "a.png"), (png(100, 100), "b.png")], client=stub, settings=settings)
    assert r.level1["current_bill"] == 3430.24
