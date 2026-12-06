"""Plain-language explanations (en + ur) for charge types, tax types and printed labels.

`explain(kind, label, lang)` matches on the type slug first (kind is "charge" or "tax"),
then on label keywords, then falls back to a generic sentence.
"""
from __future__ import annotations

import re

_G = {
    "energy": ("The price of the electricity you used, units multiplied by the rate.",
               "آپ کی استعمال کی ہوئی بجلی کی قیمت، یعنی یونٹ ضرب ریٹ۔"),
    "fixed": ("A fixed monthly charge you pay whether you use a lot or a little.",
              "ہر ماہ کا مقررہ چارج جو کم یا زیادہ استعمال پر یکساں رہتا ہے۔"),
    "fpa": ("Fuel price adjustment (FPA or FCA): extra or less money because fuel costs changed.",
            "فیول پرائس ایڈجسٹمنٹ (FPA یا FCA): ایندھن کی قیمت بدلنے سے کم یا زیادہ رقم۔"),
    "quarterly_adjustment": ("Quarterly tariff adjustment (QTA): a correction to the rate, added every few months.",
                             "سہ ماہی ٹیرف ایڈجسٹمنٹ (QTA): ریٹ کی درستی جو ہر چند مہینوں بعد شامل ہوتی ہے۔"),
    "surcharge": ("An extra charge added on top, such as the PHL or F.C surcharge.",
                  "اوپر سے شامل کیا گیا اضافی چارج، جیسے PHL یا F.C سرچارج۔"),
    "meter_rent": ("Monthly rent for the meter or service connection.",
                   "میٹر یا سروس کنکشن کا ماہانہ کرایہ۔"),
    "subsidy": ("Government relief that lowers your bill. It shows as a minus amount.",
                "سرکاری رعایت جو آپ کا بل کم کرتی ہے۔ یہ مائنس رقم کے طور پر نظر آتی ہے۔"),
    "other": ("Another charge printed on your bill.", "آپ کے بل پر چھپا ہوا ایک اور چارج۔"),
    "gst": ("GST is sales tax charged by the government on your bill.",
            "GST سیلز ٹیکس ہے جو حکومت آپ کے بل پر لگاتی ہے۔"),
    "electricity_duty": ("Electricity duty (ED) is a government duty on electricity use.",
                         "بجلی کی ڈیوٹی (ED) بجلی کے استعمال پر سرکاری ڈیوٹی ہے۔"),
    "income_tax": ("Income tax collected through your bill and passed to the government.",
                   "انکم ٹیکس جو آپ کے بل کے ذریعے وصول ہو کر حکومت کو جاتا ہے۔"),
    "municipal_tax": ("A local council charge printed with taxes, such as MUCT or KMC.",
                      "مقامی کونسل کا چارج جو ٹیکسوں کے ساتھ چھپتا ہے، جیسے MUCT یا KMC۔"),
    "other_tax": ("Another government tax on your bill, such as extra tax, further tax or TV fee.",
                  "آپ کے بل پر ایک اور سرکاری ٹیکس، جیسے ایکسٹرا ٹیکس، فرتھر ٹیکس یا ٹی وی فیس۔"),
    # printed labels
    "arrears": ("Money left unpaid from earlier bills and added to this one.",
                "پچھلے بلوں کی بقایا رقم جو اس بل میں شامل ہے۔"),
    "sanctioned_load": ("The most electricity your connection is approved to draw at once, in kilowatts (kW).",
                        "آپ کے کنکشن کو ایک وقت میں جتنی زیادہ سے زیادہ بجلی لینے کی اجازت ہے، کلو واٹ میں۔"),
    "tariff": ("Your price category. For example, A-1 is for homes.",
               "آپ کی قیمت کی قسم۔ مثلاً A-1 گھروں کے لیے ہے۔"),
    "units": ("Units show how much electricity you used. 1 unit = 1 kWh.",
              "یونٹ بتاتے ہیں کہ آپ نے کتنی بجلی استعمال کی۔ 1 یونٹ = 1 کلو واٹ آور۔"),
    "lp_surcharge": ("A late payment (LP) surcharge added if the bill is paid after the due date.",
                     "دیر سے ادائیگی (LP) کا سرچارج جو آخری تاریخ کے بعد ادائیگی پر لگتا ہے۔"),
    "net_metering": ("Net metering credits you for solar power you send back to the grid.",
                     "نیٹ میٹرنگ میں سولر سے گرڈ کو بھیجی گئی بجلی کا آپ کو کریڈٹ ملتا ہے۔"),
    "generic": ("A line printed on your bill. Compare it with your paper bill if unsure.",
                "آپ کے بل پر چھپی ایک لائن۔ شک ہو تو اپنے کاغذی بل سے ملائیں۔"),
}

GLOSSARY: dict[str, dict[str, str]] = {k: {"en": v[0], "ur": v[1]} for k, v in _G.items()}

# (regex on lowercased label, glossary key). Order matters: most specific first.
_KEYWORDS: list[tuple[str, str]] = [
    (r"\blp\b|late payment", "lp_surcharge"),
    (r"net\s*meter", "net_metering"),
    (r"\bfpa\b|\bfca\b|fuel (price|charge|cost)", "fpa"),
    (r"\bqta\b|quarterly", "quarterly_adjustment"),
    (r"muct|\bkmc\b|municipal", "municipal_tax"),
    (r"income\s*tax", "income_tax"),
    (r"extra\s*tax|further\s*tax|\btv\b|television|ptv", "other_tax"),
    (r"\bgst\b|sales\s*tax", "gst"),
    (r"\bed\b|electricity\s*duty", "electricity_duty"),
    (r"surcharge|\bphl\b|f\.?\s?c\.?\s*surcharge", "surcharge"),
    (r"meter\s*rent|service\s*rent", "meter_rent"),
    (r"subsid|relief", "subsidy"),
    (r"arrear|previous|outstanding", "arrears"),
    (r"sanction|connected load", "sanctioned_load"),
    (r"tariff|\ba-?1", "tariff"),
    (r"\bkwh\b|\bunits?\b", "units"),
    (r"fixed", "fixed"),
    (r"energy|variable|cost of electricity", "energy"),
]

_TYPE_KEYS = {
    "charge": {"energy", "fixed", "fpa", "quarterly_adjustment", "surcharge", "meter_rent", "subsidy", "other"},
    "tax": {"gst", "electricity_duty", "income_tax", "municipal_tax", "other_tax"},
}


def explain(kind: str, label: str, lang: str = "en") -> str:
    """Explain a line. `kind` is "charge", "tax" or "" (printed label only); `label` may be a type slug."""
    lang = lang if lang in ("en", "ur") else "en"
    key = None
    slug = (label or "").strip().lower()
    if slug in _TYPE_KEYS.get(kind, set()) and not (kind == "charge" and slug == "other" and False):
        key = slug
    if key is None and slug in GLOSSARY and slug != "generic":
        key = slug
    if key is None:
        for pat, k in _KEYWORDS:
            if re.search(pat, slug):
                key = k
                break
    return GLOSSARY[key or "generic"][lang]
