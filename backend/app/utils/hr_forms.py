"""Arabic HR forms (PDF): Work Contract (عقد عمل) and Work Start (مباشرة عمل), filled from an employee record."""
import io
import os
from datetime import date
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.utils.pdf_text import ensure_fonts, para

BLANK = "________"
DEFAULT_LOGO = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "mudawwarah_logo.jpg")
WEEKDAYS_AR = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]

PAGE_W, PAGE_H = A4
MARGIN = 18 * mm
TEXT_W = PAGE_W - 2 * MARGIN


def _v(value) -> str:
    s = "" if value is None else str(value).strip()
    return s or BLANK


def _date(d: Optional[date]) -> str:
    return d.strftime("%d / %m / %Y") if d else "___ / ___ / ______"


def _money(x: Optional[float]) -> str:
    return f"{x:,.3f}" if x else BLANK


def _styles():
    ensure_fonts()
    body = ParagraphStyle("body", fontName="DejaVuSans", fontSize=10, leading=16, alignment=2)
    return {
        "title": ParagraphStyle("title", fontName="DejaVuSans-Bold", fontSize=16, leading=22, alignment=1),
        "sub": ParagraphStyle("sub", fontName="DejaVuSans", fontSize=10, leading=14, alignment=1),
        "head": ParagraphStyle("head", parent=body, fontName="DejaVuSans-Bold", fontSize=11, spaceBefore=6),
        "body": body,
        "cell": ParagraphStyle("cell", parent=body, fontSize=11),
        "cell_b": ParagraphStyle("cell_b", parent=body, fontName="DejaVuSans-Bold", fontSize=11),
    }


def _p(text, style, width=TEXT_W):
    return Paragraph(para(text, style.fontName, style.fontSize, width), style)


def _logo(path: Optional[str], max_w=40 * mm, max_h=28 * mm):
    path = path if path and os.path.exists(path) else None
    if not path:
        return None
    iw, ih = ImageReader(path).getSize()
    scale = min(max_w / iw, max_h / ih)
    img = Image(path, iw * scale, ih * scale)
    img.hAlign = "RIGHT"
    return img


def _doc(buf, title):
    return SimpleDocTemplate(buf, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                             topMargin=14 * mm, bottomMargin=14 * mm, title=title)


def contract_pdf(f: dict, logo_path: Optional[str]) -> bytes:
    """f: contract_date, company, cr_no, company_address, rep_name, rep_title, name, nationality, civil_id,
    qualification, address, position, workplace, start_date, probation_days, basic, allowances."""
    s = _styles()
    company = f.get("company") or "شركة واحد مدورة"
    cd: Optional[date] = f.get("contract_date")
    basic, allow = f.get("basic") or 0, f.get("allowances") or 0
    total = basic + allow
    out = []
    logo = _logo(logo_path)
    if logo:
        out += [logo, Spacer(1, 2 * mm)]
    out += [_p(f"عقد عمل في {company}", s["title"]), _p("وفق القانون رقم (6) لسنة 2010 وتعديلاته", s["sub"]),
            Spacer(1, 5 * mm)]

    def body(t):
        out.append(_p(t, s["body"]))

    def head(t):
        out.append(_p(t, s["head"]))

    day = WEEKDAYS_AR[cd.weekday()] if cd else BLANK
    body(f"إنه في يوم {day} الموافق {_date(cd)} م، تم الاتفاق بين كل من:")
    body(f"الطرف الأول (صاحب العمل): {company}، سجل تجاري رقم {_v(f.get('cr_no'))}، وعنوانها {_v(f.get('company_address'))}، "
         f"ويمثلها السيد/ {_v(f.get('rep_name'))} بصفته {_v(f.get('rep_title'))}.")
    body(f"الطرف الثاني (العامل): السيد/ه/ {_v(f.get('name'))}، الجنسية {_v(f.get('nationality'))}، "
         f"الرقم المدني/رقم جواز السفر {_v(f.get('civil_id'))}، المؤهل {_v(f.get('qualification'))}، "
         f"وعنوانه {_v(f.get('address'))}.")
    body("وقد أقر الطرفان بأهليتهما للتعاقد واتفقا على ما يلي:")
    head("البند 1: الوظيفة ومكان العمل")
    body(f"يعمل الطرف الثاني لدى الطرف الأول بوظيفة {_v(f.get('position'))}، بمقر العمل في {_v(f.get('workplace'))} "
         "بدولة الكويت، ويلتزم بالمهام المتصلة بوظيفته.")
    head("البند 2: مدة العقد")
    body(f"هذا العقد غير محدد المدة، ويبدأ من تاريخ {_date(f.get('start_date'))}.")
    head("البند 3: فترة التجربة")
    body(f"يخضع الطرف الثاني لفترة تجربة مدتها ({_v(f.get('probation_days'))}) يوم عمل لا تزيد على 100 يوم عمل. "
         "ويجوز لأي من الطرفين إنهاء العقد خلالها دون إخطار، وإذا كان الإنهاء من الطرف الأول التزم بمكافأة نهاية "
         "الخدمة عن فترة العمل. ولا يجوز وضع العامل تحت التجربة لدى صاحب العمل أكثر من مرة.")
    head("البند 4: الأجر")
    body(f"الراتب الأساسي الشهري: {_money(basic)} دينار كويتي.")
    body(f"البدلات (سكن / انتقال / غيرها): {_money(allow)} دينار كويتي.")
    body(f"إجمالي الأجر الشهري: {_money(total)} دينار كويتي.")
    body("يُدفع الأجر في نهاية كل شهر بالتحويل إلى الحساب البنكي للطرف الثاني.")
    head("البند 5: العمل الإضافي")
    body("يكون العمل الإضافي بأمر كتابي وفي الحدود المقررة قانوناً، بأجر يزيد 25% على الأجر العادي. ويستحق العامل عن "
         "العمل في يوم الراحة الأسبوعية أجراً يزيد 50% على أجره مع يوم راحة بديل، وعن العمل في العطلات الرسمية أجراً "
         "مضاعفاً مع يوم بديل.")
    head("البند 6: الإجازات")
    body("السنوية: 30 يوم عمل مدفوعة الأجر، وتُستحق عن السنة الأولى بعد ستة أشهر على الأقل من الخدمة.")
    body("الرسمية: العطلات الرسمية المقررة قانوناً بأجر كامل.")
    body("المرضية: بتقرير طبي خلال السنة: 15 يوماً بأجر كامل، ثم 10 أيام بثلاثة أرباع الأجر، ثم 10 أيام بنصف الأجر، "
         "ثم 10 أيام بربع الأجر، ثم 30 يوماً دون أجر.")
    body("تُمنح الإجازات الأخرى (كالوضع والحج والوفاة) وفق أحكام القانون.")
    head("البند 7: التزامات الطرف الأول")
    body("يلتزم الطرف الأول بدفع الأجر في موعده، وتوفير بيئة عمل آمنة، والتأمين ضد إصابات العمل وأمراض المهنة وفق "
         "القانون، وتسجيل العامل الكويتي في التأمينات الاجتماعية، واستخراج إذن العمل للعامل غير الكويتي، وعدم حجز "
         "جواز سفره.")
    head("البند 8: التزامات الطرف الثاني")
    body("يلتزم الطرف الثاني بأداء عمله بأمانة وعناية، واتباع تعليمات العمل المشروعة ولوائح السلامة، والمحافظة على "
         "أموال المنشأة وأدواتها، وعدم إفشاء أسرار العمل أثناء العقد وبعد انتهائه.")
    head("البند 9: إنهاء العقد")
    body("يجوز لأي من الطرفين إنهاء العقد بإخطار كتابي مدته ثلاثة أشهر على الأقل.")
    body("من لا يلتزم بمدة الإخطار يدفع للطرف الآخر بدلاً يساوي أجر العامل عن المدة نفسها.")
    body("يجوز للطرف الأول فصل العامل، ويحق للعامل ترك العمل، في الحالات وبالضوابط المنصوص عليها في القانون.")
    body(f"يحق للطرف الاول {company} بفسخ العقد فى اى وقت دون الرجوع الى الطرف الثانى")
    head("البند 10: مكافأة نهاية الخدمة")
    body("يستحق الطرف الثاني أجر 15 يوماً عن كل سنة من السنوات الخمس الأولى، وأجر شهر عن كل سنة تالية، بحيث لا يزيد "
         "الإجمالي على أجر سنة ونصف. وتطبق أحكام القانون في حالات الاستقالة والفصل، مع مراعاة أحكام التأمينات "
         "الاجتماعية. ويستحق كذلك المقابل النقدي لرصيد إجازاته.")
    head("البند 11: أحكام عامة")
    body("يسري قانون العمل الكويتي على ما لم يرد بشأنه نص، ولا يُعتد بأي شرط يقل عن الحقوق المقررة فيه.")
    body("تُعرض المنازعات أولاً على إدارة العمل المختصة، ثم على القضاء الكويتي.")
    body("النص العربي هو المعتمد عند الاختلاف مع أي ترجمة.")
    body("حُرر العقد من ثلاث نسخ، لكل طرف نسخة، وتودع الثالثة لدى الجهة الحكومية المختصة.")

    half = TEXT_W / 2 - 4 * mm
    c = s["cell"]
    left = [_p("الطرف الثاني: العامل", s["cell_b"], half), _p(f"الاسم: {_v(f.get('name'))}", c, half),
            _p(f"التوقيع: {BLANK}", c, half)]
    right = [_p(f"الطرف الأول: {company}", s["cell_b"], half), _p(f"الاسم: {_v(f.get('rep_name'))}", c, half),
             _p(f"التوقيع والختم: {BLANK}", c, half)]
    sig = Table([[l, r] for l, r in zip(left, right)], colWidths=[TEXT_W / 2] * 2)
    sig.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 6)]))
    out.append(KeepTogether([Spacer(1, 6 * mm), _p("التوقيعات", s["head"]), Spacer(1, 2 * mm), sig]))

    buf = io.BytesIO()
    _doc(buf, "عقد عمل").build(out, onFirstPage=_page_no, onLaterPages=_page_no)
    return buf.getvalue()


def _page_no(canvas, doc):
    canvas.saveState()
    canvas.setFont("DejaVuSans", 8)
    canvas.drawCentredString(PAGE_W / 2, 8 * mm, str(doc.page))
    canvas.restoreState()


def work_start_pdf(f: dict, logo_path: Optional[str]) -> bytes:
    """f: branch, position, name, salary, start_date, nationality, start_type ('first' | 'after_leave')."""
    s = _styles()
    out = []
    logo = _logo(logo_path, 45 * mm, 30 * mm)
    if logo:
        out.append(logo)
    out += [Spacer(1, 2 * mm), _p("مباشرة عمل", s["title"]), Spacer(1, 6 * mm), _p("بيانات الموظف", s["head"]),
            Spacer(1, 2 * mm)]

    lw, vw = 32 * mm, TEXT_W / 2 - 32 * mm
    c, cb = s["cell"], s["cell_b"]
    sal = f.get("salary")
    rows = [
        ("اسم الفرع", f.get("branch"), "الوظيفة", f.get("position")),
        ("اسم الموظف", f.get("name"), "الراتب", f"{sal:,.3f} د.ك" if sal else ""),
        ("تاريخ مباشرة العمل", _date(f.get("start_date")) if f.get("start_date") else "", "الجنسية", f.get("nationality")),
    ]
    data = [[_p(_v(v2), c, vw), _p(l2, cb, lw), _p(_v(v1), c, vw), _p(l1, cb, lw)] for l1, v1, l2, v2 in rows]
    t = Table(data, colWidths=[vw, lw, vw, lw])
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.6, colors.grey),
        ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#f3f4f6")),
        ("BACKGROUND", (3, 0), (3, -1), colors.HexColor("#f3f4f6")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    out += [t, Spacer(1, 8 * mm), _p("إقرار الالتزام", s["head"]),
            _p("اقر الموظف المذكور انه سوف يلتزم بتواجده فى محل العمل المحدد له مع التزامه مواعيد الحضور والانصراف "
               "الرسمية وكافة التعليمات الصادرة من مدراءه", s["body"]),
            Spacer(1, 6 * mm), _p(f"توقيع الموظف: {BLANK}{BLANK}", s["body"]), Spacer(1, 8 * mm),
            _p("الى السادة: ادارة الموارد البشرية", s["head"]),
            _p("بعد مراجعة السيد المدير العام التشغيلى ( نرفق لكم جميع اوراق التعين ) ونأمل اعتماد مباشرة العمل للموظف "
               "المذكور اعلاه :", s["body"]), Spacer(1, 4 * mm)]

    st = f.get("start_type")
    box = lambda on: "☑" if on else "☐"
    chk = ParagraphStyle("chk", parent=s["body"], fontSize=12, leading=18, alignment=1)
    boxes = Table([[_p(f"{box(st == 'after_leave')} التحاق بالعمل بعد الاجازة", chk, TEXT_W / 2),
                    _p(f"{box(st == 'first')} التحاق بالعمل اول مرة", chk, TEXT_W / 2)]], colWidths=[TEXT_W / 2] * 2)
    out += [boxes, Spacer(1, 10 * mm), _p("خاص الموارد البشرية", s["head"]),
            _p("تم العودة من الاجازة فى الموعد المحدد له :     ☐ نعم     ☐ لا", s["body"]),
            _p("عدد ايام التاخير  ................................  يوم", s["body"]), Spacer(1, 8 * mm),
            _p("أدارة الموارد البشرية والشؤون الادارية والقانونيه", s["head"]), Spacer(1, 8 * mm),
            _p(f"اسم وتوقيع HR: {BLANK}{BLANK}", s["body"]), Spacer(1, 6 * mm),
            _p(f"اسم وتوقيع المدير العام التشغيلى: {BLANK}{BLANK}", s["body"])]

    buf = io.BytesIO()
    _doc(buf, "مباشرة عمل").build(out)
    return buf.getvalue()
