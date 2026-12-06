from helpers_qa import make_bill, pr

from billdecoder.facts import compute
from billdecoder.qa.handlers import HANDLERS, Intent
from billdecoder.qa.templates import render
from billdecoder.schema import LatePaymentLine


def _bill(lines):
    b = make_bill(payable_within_due_date=3430, payable_after_due_date=3716)
    b.late_payment_lines = [LatePaymentLine(label=l, amount=pr(a), date_raw=d) for l, a, d in lines]
    return b


def _text(b):
    data = HANDLERS[Intent.late_payment](b, compute(b), {})
    return render(Intent.late_payment, data, b)


def test_label_and_date_are_not_repeated():
    t = _text(_bill([("Till 22-Apr - 24-Apr", 3574, "Till 22-Apr - 24-Apr"), ("After 24-Apr", 3716, "After 24-Apr")]))
    assert "(Till 22-Apr - 24-Apr)" not in t and "(After 24-Apr)" not in t
    assert "Till 22-Apr - 24-Apr PKR 3,574" in t


def test_states_the_extra_amount_over_the_within_due_date_total():
    t = _text(_bill([("Late payment surcharge (5%)", 143.03, ""), ("Late payment surcharge (10%)", 286.06, "")]))
    assert "PKR 286.00 more" in t or "PKR 286 more" in t
    assert "PKR 143.03" in t and "PKR 286.06" in t


def test_distinct_date_is_still_shown():
    t = _text(_bill([("L.P Surcharge", 176, "Upto 14/09/26")]))
    assert "(Upto 14/09/26)" in t
