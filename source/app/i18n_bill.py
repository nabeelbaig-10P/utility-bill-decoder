"""Copy for the My Bill page components (merged into i18n.STRINGS on import)."""
from __future__ import annotations

from app.i18n import STRINGS, _s

_NEW = {
    "up.dialog_title": _s("Your bill", "آپ کا بل"),
    "up.close": _s("Close", "بند کریں"),
    "up.sample_name": _s("Sample {n}", "نمونہ {n}"),
    "up.camera_ph": _s("Tap to take a photo of your bill", "اپنے بل کی تصویر لینے کے لیے دبائیں"),
    "up.new_bill": _s("Use a different bill", "دوسرا بل استعمال کریں"),
    # hero card
    "hero.pay_only": _s("Pay {amount}", "{amount} ادا کریں"),
    "hero.pay_unknown": _s("Amount to pay: Not shown on bill", "ادا کرنے کی رقم: بل پر ظاہر نہیں"),
    "hero.after_only": _s("After the due date: {amount}", "آخری تاریخ کے بعد: {amount}"),
    "hero.days_left": _s("{n} days left", "{n} دن باقی"),
    "hero.day_left": _s("1 day left", "1 دن باقی"),
    "hero.due_today": _s("Due today", "آج آخری تاریخ ہے"),
    "hero.due_was": _s("Due date was {date}", "آخری تاریخ {date} تھی"),
    "hero.summary_units": _s("You used {units} this month.", "اس ماہ آپ نے {units} استعمال کیے۔"),
    "hero.summary_taxes": _s("Taxes are about {pct}% of this month's bill.",
                             "ٹیکس اس ماہ کے بل کا تقریباً {pct}% ہیں۔"),
    "hero.credit": _s("{amount} credit", "{amount} کریڈٹ"),
    # trust
    "trust.banner_ok": _s("✓ We read your bill twice with two different AI readers. {n} of {total} details matched.",
                          "✓ ہم نے آپ کا بل دو مختلف اے آئی قاریوں سے دو بار پڑھا۔ {total} میں سے {n} تفصیلات مل گئیں۔"),
    "trust.banner_check": _s("⚠ {n} details need a quick look. Please compare them with your paper bill.",
                             "⚠ {n} تفصیلات پر ایک نظر ڈالنی ہے۔ براہ کرم انہیں اپنے کاغذی بل سے ملائیں۔"),
    "trust.checks_title": _s("Checks we ran", "ہماری کی ہوئی جانچ"),
    "trust.check_ok": _s("✓ {text}", "✓ {text}"),
    "trust.check_bad": _s("✗ {text} (does not add up, please check)", "✗ {text} (حساب نہیں ملا، براہ کرم دیکھیں)"),
    "trust.check_skip": _s("— {text} (not enough details on the bill to check)",
                           "— {text} (جانچنے کے لیے بل پر کافی تفصیل نہیں)"),
    "trust.checks_none": _s("No checks were run.", "کوئی جانچ نہیں کی گئی۔"),
    "chk.charges_sum": _s("Charges add up to the total", "چارجز کل رقم کے برابر ہیں"),
    "chk.taxes_sum": _s("Taxes add up to the total", "ٹیکس کل رقم کے برابر ہیں"),
    "chk.bill_total": _s("Charges and taxes add up to this month's bill", "چارجز اور ٹیکس مل کر اس ماہ کا بل بنتے ہیں"),
    "chk.payable_within": _s("This month's bill plus earlier unpaid amount equals the amount to pay",
                             "اس ماہ کا بل اور پچھلی بقایا رقم مل کر ادا کرنے کی رقم بنتی ہے"),
    "chk.late_amount_not_lower": _s("The amount after the due date is not lower",
                                    "آخری تاریخ کے بعد کی رقم کم نہیں ہے"),
    "chk.dates_ordered": _s("Dates are in a sensible order", "تاریخیں درست ترتیب میں ہیں"),
    "chk.bill_month_consistent": _s("The bill month matches the dates", "بل کا مہینہ تاریخوں سے ملتا ہے"),
    "chk.readings_match_units": _s("Meter readings match the units used", "میٹر ریڈنگ استعمال شدہ یونٹ سے ملتی ہے"),
    "chk.history_consecutive": _s("Earlier months follow one after another", "پچھلے مہینے ایک کے بعد ایک ہیں"),
    "chk.percentages_sum": _s("Percentages add up", "فیصد مل کر پورے بنتے ہیں"),
    "chk.generic": _s("A consistency check", "ایک مطابقت کی جانچ"),
    # errors
    "err.another": _s("Try another photo", "دوسری تصویر آزمائیں"),
    "err.start_over": _s("Start over with another bill", "دوسرے بل کے ساتھ نئے سرے سے شروع کریں"),
    "err.partial": _s("We read most of your bill. Some details are hidden or unclear and are marked 'Not shown on bill'.",
                      "ہم نے آپ کا زیادہ تر بل پڑھ لیا۔ کچھ تفصیلات چھپی ہوئی یا غیر واضح ہیں اور 'بل پر ظاہر نہیں' لکھی ہیں۔"),
}
STRINGS.update(_NEW)
