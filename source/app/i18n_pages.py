"""Copy for multi-page upload (front and back of a bill). Merged into i18n.STRINGS on import."""
from __future__ import annotations

from app.i18n import STRINGS, _s

_NEW = {
    "pages.label": _s("Choose your bill photos (front and back)", "اپنے بل کی تصویریں چنیں (آگے اور پیچھے)"),
    "pages.help": _s("You can pick the front and the back page together. Pick them in order: front first.",
                     "آپ آگے اور پیچھے کا صفحہ ایک ساتھ چن سکتے ہیں۔ ترتیب سے چنیں: پہلے آگے کا صفحہ۔"),
    "pages.tip": _s("Many bills have two sides. Add both pictures, front and back, for the full details.",
                    "کئی بلوں کے دو رخ ہوتے ہیں۔ پوری تفصیل کے لیے دونوں تصویریں، آگے اور پیچھے کی، لگائیں۔"),
    "pages.thumb_caption": _s("Page {n}", "صفحہ {n}"),
    "pages.thumb_open": _s("See page {n} larger", "صفحہ {n} بڑا دیکھیں"),
    "pages.front_only": _s(
        "This looks like only the front page of your bill. The charges, taxes and meter readings are usually "
        "on the back. Add a picture of the back page too, then read again.",
        "ایسا لگتا ہے کہ یہ آپ کے بل کا صرف آگے کا صفحہ ہے۔ چارجز، ٹیکس اور میٹر ریڈنگ عموماً پیچھے ہوتی ہیں۔ "
        "پچھلے صفحے کی تصویر بھی لگائیں، پھر دوبارہ پڑھیں۔"),
    "pages.add_back": _s("Add the back page", "پچھلا صفحہ لگائیں"),
}

STRINGS.update(_NEW)
