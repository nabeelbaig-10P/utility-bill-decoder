"""All visible UI copy, English and Urdu. Pages never hardcode text.

Level 2 answers stay English (challenge rule); Urdu mode shows the `ur_note` string.
"""
from __future__ import annotations

import streamlit as st

LANGS = ("en", "ur")
LANG_OPTIONS = {"en": "English", "ur": "اردو"}


def _s(en: str, ur: str) -> dict[str, str]:
    return {"en": en, "ur": ur}


STRINGS: dict[str, dict[str, str]] = {
    # app shell and navigation
    "app.title": _s("Bill Helper", "بل ہیلپر"),
    "lang.label": _s("Language", "زبان"),
    "nav.my_bill": _s("My Bill", "میرا بل"),
    "nav.create_results": _s("Create Result Files", "نتائج کی فائلیں بنائیں"),
    "nav.help": _s("Help", "مدد"),
    "nav.section_judges": _s("For judges", "ججز کے لیے"),
    "nav.section_main": _s("Bill Helper", "بل ہیلپر"),
    "ur_note": _s("Answers are in English", "جوابات انگریزی میں ہیں"),
    "placeholder.page": _s("This page is being built.", "یہ صفحہ تیار ہو رہا ہے۔"),
    # hero and upload
    "hero.title": _s("Bill Helper", "بل ہیلپر"),
    "hero.promise": _s("Understand your electricity bill in plain words.",
                       "اپنا بجلی کا بل آسان الفاظ میں سمجھیں"),
    "hero.providers": _s("Works with K-Electric, LESCO and IESCO bills.",
                         "کے الیکٹرک، لیسکو اور آئیسکو کے بلوں کے ساتھ کام کرتا ہے۔"),
    "upload.card_title": _s("Add your bill photo", "اپنے بل کی تصویر لگائیں"),
    "upload.help": _s("Take a clear photo of the whole bill, or choose a screenshot.",
                      "پورے بل کی صاف تصویر لیں، یا اسکرین شاٹ چنیں۔"),
    "upload.label": _s("Choose a bill photo", "بل کی تصویر چنیں"),
    "upload.camera_toggle": _s("Use my camera instead", "اس کے بجائے کیمرا استعمال کریں"),
    "upload.camera_label": _s("Take a photo of your bill", "اپنے بل کی تصویر لیں"),
    "upload.sample_heading": _s("No bill handy? Try a sample", "بل پاس نہیں؟ نمونہ آزمائیں"),
    "upload.sample_button": _s("Try sample {n}", "نمونہ {n} آزمائیں"),
    "upload.privacy": _s("Your photo is used only to read this bill. We don't keep names, addresses or account numbers.",
                         "آپ کی تصویر صرف اس بل کو پڑھنے کے لیے استعمال ہوتی ہے۔ ہم نام، پتے یا اکاؤنٹ نمبر محفوظ نہیں کرتے۔"),
    "upload.thumb_caption": _s("Your bill. Tap to see it larger.", "آپ کا بل۔ بڑا دیکھنے کے لیے دبائیں۔"),
    "upload.thumb_open": _s("See larger", "بڑا دیکھیں"),
    "tips.title": _s("Tips for a clear photo", "صاف تصویر کے مشورے"),
    "tips.flat": _s("📄 Lay the bill flat on a table.", "📄 بل کو میز پر سیدھا رکھیں۔"),
    "tips.light": _s("💡 Use bright light and avoid shadows.", "💡 تیز روشنی استعمال کریں اور سایہ نہ پڑنے دیں۔"),
    "tips.corners": _s("📐 Get all four corners in the photo.", "📐 تصویر میں چاروں کونے شامل کریں۔"),
    # actions
    "btn.read": _s("Read my bill", "میرا بل پڑھیں"),
    "btn.ask": _s("Ask", "پوچھیں"),
    "btn.try_again": _s("Try again", "دوبارہ کوشش کریں"),
    "btn.start_over": _s("Start over", "نئے سرے سے شروع کریں"),
    "btn.download": _s("Download details", "تفصیلات ڈاؤن لوڈ کریں"),
    "btn.generate": _s("Create result files", "نتائج کی فائلیں بنائیں"),
    "btn.open_help": _s("Open Help", "مدد کھولیں"),
    # progress
    "progress.opening": _s("Opening your photo…", "آپ کی تصویر کھل رہی ہے…"),
    "progress.reading": _s("Reading your bill (this can take up to a minute)…",
                           "آپ کا بل پڑھا جا رہا ہے (ایک منٹ تک لگ سکتا ہے)…"),
    "progress.checking": _s("Double-checking the numbers with a second reader…",
                            "دوسرے قاری کے ساتھ اعداد دوبارہ جانچے جا رہے ہیں…"),
    "progress.closer": _s("Looking closer at a few numbers…", "کچھ اعداد کو قریب سے دیکھا جا رہا ہے…"),
    "progress.done": _s("Done!", "ہو گیا!"),
    "toast.read_ok": _s("Your bill has been read.", "آپ کا بل پڑھ لیا گیا ہے۔"),
    # hero card / money
    "hero.pay_by": _s("Pay {amount} by {date}", "{amount} ادا کریں {date} تک"),
    "hero.after_due": _s("After the due date: {amount} ({diff} more)",
                         "آخری تاریخ کے بعد: {amount} ({diff} زیادہ)"),
    "not_shown": _s("Not shown on bill", "بل پر ظاہر نہیں"),
    "credit_word": _s("credit", "کریڈٹ"),
    # tooltips
    "tip.units": _s("Electricity you used this month. 1 unit = 1 kWh, about a 1,000-watt iron running for 1 hour.",
                    "اس ماہ آپ نے جتنی بجلی استعمال کی۔ 1 یونٹ = 1 کلو واٹ آور، یعنی 1000 واٹ کی استری ایک گھنٹہ چلانے جتنی۔"),
    "tip.this_month": _s("Charges for this month only, including taxes, before any earlier unpaid amount.",
                         "صرف اس ماہ کے چارجز، ٹیکس سمیت، پچھلے بقایا کے بغیر۔"),
    "tip.arrears": _s("Money left unpaid from earlier bills and added to this one. A minus sign means you have credit.",
                      "پچھلے بلوں کی بقایا رقم جو اس بل میں شامل ہے۔ مائنس کا نشان یعنی آپ کا کریڈٹ ہے۔"),
    "tip.taxes": _s("Government taxes and duties on your bill, such as sales tax and electricity duty.",
                    "آپ کے بل پر سرکاری ٹیکس اور ڈیوٹیاں، جیسے سیلز ٹیکس اور بجلی کی ڈیوٹی۔"),
    "tip.pay_by": _s("Pay this amount by the due date to avoid a late charge.",
                     "لیٹ چارج سے بچنے کے لیے یہ رقم آخری تاریخ تک ادا کریں۔"),
    "tip.after_due": _s("If you pay after the due date, this higher amount applies.",
                        "آخری تاریخ کے بعد ادا کریں تو یہ زیادہ رقم لاگو ہوگی۔"),
    "tip.sanctioned_load": _s("The most electricity your connection is approved to draw at once, in kilowatts (kW).",
                              "آپ کے کنکشن کو ایک وقت میں جتنی زیادہ سے زیادہ بجلی لینے کی اجازت ہے، کلو واٹ (kW) میں۔"),
    "tip.tariff": _s("Your price category. For example, A-1 is for homes.",
                     "آپ کی قیمت کی قسم۔ مثلاً A-1 گھروں کے لیے ہے۔"),
    "tip.please_check": _s("Our two readers saw different numbers here. Please compare with your paper bill.",
                           "ہمارے دونوں قاریوں نے یہاں مختلف اعداد دیکھے۔ براہ کرم اپنے کاغذی بل سے ملائیں۔"),
    "tip.not_shown": _s("This is blank, hidden or unreadable on your bill.",
                        "یہ آپ کے بل پر خالی، چھپا ہوا یا ناقابل مطالعہ ہے۔"),
    # metric labels
    "metric.units": _s("Units used", "استعمال شدہ یونٹ"),
    "metric.this_month": _s("This month's bill", "اس ماہ کا بل"),
    "metric.arrears": _s("Earlier unpaid amount", "پچھلی بقایا رقم"),
    "metric.taxes": _s("Taxes", "ٹیکس"),
    "metric.sanctioned_load": _s("Sanctioned load", "منظور شدہ لوڈ"),
    "metric.tariff": _s("Tariff", "ٹیرف"),
    "metric.pay_by": _s("Pay by", "ادائیگی کی تاریخ"),
    "metric.after_due": _s("After due date", "آخری تاریخ کے بعد"),
    # trust
    "trust.ok": _s("✓ Checked: {n} details were double-checked.", "✓ جانچ لیا: {n} تفصیلات دوبارہ جانچی گئیں۔"),
    "trust.check": _s("⚠ Please check: {n} details need a look.", "⚠ براہ کرم دیکھیں: {n} تفصیلات پر نظر ڈالیں۔"),
    "trust.based_only": _s("Based only on this bill.", "صرف اس بل کی بنیاد پر۔"),
    "badge.checked": _s("✓ Checked", "✓ جانچ لیا"),
    "badge.please_check": _s("⚠ Please check", "⚠ براہ کرم دیکھیں"),
    "badge.not_shown": _s("— Not shown on bill", "— بل پر ظاہر نہیں"),
    # details sections
    "details.title": _s("Your bill in detail", "آپ کا بل تفصیل سے"),
    "details.charges": _s("Charges", "چارجز"),
    "details.taxes": _s("Taxes and duties", "ٹیکس اور ڈیوٹیاں"),
    "details.dates": _s("Dates", "تاریخیں"),
    "details.readings": _s("Meter readings", "میٹر ریڈنگ"),
    "details.technical": _s("Technical view", "تکنیکی منظر"),
    "history.title": _s("Your use over time", "وقت کے ساتھ آپ کا استعمال"),
    "history.axis_month": _s("Month", "مہینہ"),
    "history.axis_units": _s("Units used", "استعمال شدہ یونٹ"),
    "history.none": _s("This bill doesn't show earlier months.", "اس بل پر پچھلے مہینے ظاہر نہیں۔"),
    # ask
    "ask.title": _s("Ask about your bill", "اپنے بل کے بارے میں پوچھیں"),
    "ph.question": _s("Type your question, e.g. How much will I save if I use 50 fewer units?",
                      "اپنا سوال لکھیں، مثلاً اگر میں 50 یونٹ کم استعمال کروں تو کتنی بچت ہوگی؟"),
    "ask.how": _s("How we worked this out", "ہم نے یہ کیسے نکالا"),
    "ask.pill_taxes": _s("How much of my bill is taxes?", "میرے بل کا کتنا حصہ ٹیکس ہے؟"),
    "ask.pill_late": _s("How much more do I pay if I'm late?", "دیر سے ادا کروں تو کتنا زیادہ دینا ہوگا؟"),
    "ask.pill_units": _s("How many units did I use?", "میں نے کتنے یونٹ استعمال کیے؟"),
    "ask.pill_save": _s("How much will I save if I use 50 fewer units?",
                        "50 یونٹ کم استعمال کروں تو کتنی بچت ہوگی؟"),
    # errors
    "err.ImageUnreadable": _s("We couldn't open this file. Please upload a photo (JPG, PNG or HEIC) of your bill.",
                              "ہم یہ فائل نہیں کھول سکے۔ براہ کرم اپنے بل کی تصویر (JPG، PNG یا HEIC) اپ لوڈ کریں۔"),
    "err.ImageTooSmall": _s("This photo is too small or blurry to read. Please take it again in bright light and hold the phone steady.",
                            "یہ تصویر بہت چھوٹی یا دھندلی ہے۔ براہ کرم تیز روشنی میں فون کو سیدھا پکڑ کر دوبارہ لیں۔"),
    "err.NotAnElectricityBill": _s("This doesn't look like a K-Electric, LESCO or IESCO electricity bill. Please check the photo.",
                                   "یہ کے الیکٹرک، لیسکو یا آئیسکو کا بجلی کا بل نہیں لگتا۔ براہ کرم تصویر دیکھیں۔"),
    "err.MissingApiKey": _s("This app isn't fully set up yet. The person who installed it needs to add the AI service key (see Help).",
                            "یہ ایپ ابھی مکمل تیار نہیں۔ جس نے اسے لگایا ہے اسے اے آئی سروس کی کلید شامل کرنی ہوگی (مدد دیکھیں)۔"),
    "err.ModelError": _s("We couldn't reach the reading service just now. Please try again in a minute.",
                         "ہم ابھی پڑھنے والی سروس تک نہیں پہنچ سکے۔ براہ کرم ایک منٹ بعد دوبارہ کوشش کریں۔"),
    "err.ModelTimeout": _s("We couldn't reach the reading service just now. Please try again in a minute.",
                           "ہم ابھی پڑھنے والی سروس تک نہیں پہنچ سکے۔ براہ کرم ایک منٹ بعد دوبارہ کوشش کریں۔"),
    "err.RateLimited": _s("The reading service is busy. Please wait a minute and try again.",
                          "پڑھنے والی سروس مصروف ہے۔ براہ کرم ایک منٹ انتظار کر کے دوبارہ کوشش کریں۔"),
    "err.generic": _s("Something went wrong. Please try again.", "کچھ غلط ہو گیا۔ براہ کرم دوبارہ کوشش کریں۔"),
    "err.technical": _s("Technical details", "تکنیکی تفصیلات"),
    # create results page (judges)
    "results.title": _s("Create result files", "نتائج کی فائلیں بنائیں"),
    "results.intro": _s("Read a folder of bills and create level1.csv and level2.csv.",
                        "بلوں کے فولڈر کو پڑھ کر level1.csv اور level2.csv بنائیں۔"),
    "results.bills_folder": _s("Bills folder", "بلوں کا فولڈر"),
    "results.templates_folder": _s("Templates folder", "ٹیمپلیٹ فولڈر"),
    "results.output_folder": _s("Output folder", "آؤٹ پٹ فولڈر"),
    "ph.folder_bills": _s("../test/bills", "../test/bills"),
    "ph.folder_templates": _s("../test/csv", "../test/csv"),
    "ph.folder_output": _s("../output", "../output"),
    # help
    "help.title": _s("Help", "مدد"),
    "help.faq_how": _s("How does this work?", "یہ کیسے کام کرتا ہے؟"),
    "help.faq_photo": _s("How do I take a good photo?", "اچھی تصویر کیسے لوں؟"),
    "help.faq_privacy": _s("Is my information safe?", "کیا میری معلومات محفوظ ہیں؟"),
    "help.faq_wrong": _s("A number looks wrong. What now?", "کوئی عدد غلط لگتا ہے۔ اب کیا کروں؟"),
    "help.faq_key": _s("The app says it isn't set up", "ایپ کہتی ہے کہ یہ تیار نہیں"),
    "help.faq_languages": _s("Can I use Urdu?", "کیا میں اردو استعمال کر سکتا ہوں؟"),
}


def get_lang() -> str:
    lang = st.session_state.get("lang", "en")
    return lang if lang in LANGS else "en"


def t(key: str, **fmt: object) -> str:
    """Translate `key` into the current language; raises KeyError for unknown keys."""
    text = STRINGS[key][get_lang()]
    return text.format(**fmt) if fmt else text


def rtl(html_or_text: str) -> str:
    """Wrap in an RTL div when the current language is Urdu."""
    if get_lang() == "ur":
        return f'<div dir="rtl">{html_or_text}</div>'
    return html_or_text
