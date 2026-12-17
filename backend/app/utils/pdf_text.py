"""Arabic-safe text for ReportLab PDFs (ReportLab has no shaping or bidi of its own)."""
import re
from xml.sax.saxutils import escape

from arabic_reshaper import ArabicReshaper
from bidi.algorithm import get_display
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont

# DejaVu Sans has no glyph for the single-character "الله" ligature (U+FDF2); keep the letters.
reshape = ArabicReshaper(configuration={"ARABIC LIGATURE ALLAH": False}).reshape

_ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")


def ensure_fonts() -> None:
    for name, file in (("DejaVuSans", "DejaVuSans.ttf"), ("DejaVuSans-Bold", "DejaVuSans-Bold.ttf")):
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, f"/usr/share/fonts/truetype/dejavu/{file}"))


def has_arabic(text) -> bool:
    return bool(text) and bool(_ARABIC.search(str(text)))


def shape(text) -> str:
    """Join Arabic letters and put them in visual order; other text is returned unchanged."""
    s = "" if text is None else str(text)
    if not has_arabic(s):
        return s
    return "\n".join(get_display(reshape(line)) for line in s.split("\n"))


def para(text, font: str = "DejaVuSans", size: float = 9, width: float = 0) -> str:
    """Paragraph markup for a value. With a width (the cell width minus its padding), Arabic is wrapped
    before reordering so lines read top-down."""
    s = "" if text is None else str(text)
    if not has_arabic(s):
        return escape(s).replace("\n", "<br/>")
    if width:
        ensure_fonts()
    out = []
    for raw in s.split("\n"):
        if not width:
            out.append(shape(raw))
            continue
        line = ""
        for word in raw.split():
            cand = f"{line} {word}".strip()
            if line and stringWidth(shape(cand), font, size) > width * 0.97:
                out.append(shape(line))
                line = word
            else:
                line = cand
        out.append(shape(line))
    return "<br/>".join(escape(x) for x in out)
