from __future__ import annotations

import io
import re
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

import fitz
from PIL import Image

from app.config import settings

BASE_DIR = Path(__file__).resolve().parent
WORKSPACE_ROOT = BASE_DIR.parent
NEW_PDF_DIR = WORKSPACE_ROOT / "new"
BUNDLE_PDF_DIR = NEW_PDF_DIR / "الباقة الامتحانية الشاملة"
DATA_DIR = BASE_DIR / "data"
FONTS_DIR = BASE_DIR / "fonts"
TEMPLATES_DIR = DATA_DIR / "templates"
STATIC_PREVIEWS_DIR = DATA_DIR / "static_previews"
PREVIEWS_DIR = DATA_DIR / "previews"
OUTPUTS_DIR = DATA_DIR / "outputs"

for _d in (TEMPLATES_DIR, STATIC_PREVIEWS_DIR, PREVIEWS_DIR, OUTPUTS_DIR, FONTS_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def _resolve_font_archive() -> tuple[fitz.Archive, str, str, str]:
    """Use bundled Amiri + IBM Plex Sans Arabic TTFs when available, falling back to Windows Fonts."""
    if (FONTS_DIR / "Amiri-Bold.ttf").exists() and (FONTS_DIR / "IBMPlexSansArabic-Bold.ttf").exists():
        reg = (
            "IBMPlexSansArabic-Regular.ttf"
            if (FONTS_DIR / "IBMPlexSansArabic-Regular.ttf").exists()
            else "IBMPlexSansArabic-Bold.ttf"
        )
        return fitz.Archive(str(FONTS_DIR)), "Amiri-Bold.ttf", "IBMPlexSansArabic-Bold.ttf", reg

    win_fonts = Path(r"C:\Windows\Fonts")
    bold = next((n for n in ("tahomabd.ttf", "arialbd.ttf", "segoeuib.ttf") if (win_fonts / n).exists()), "arial.ttf")
    reg = next((n for n in ("tahoma.ttf", "arial.ttf", "segoeui.ttf") if (win_fonts / n).exists()), "arial.ttf")
    return fitz.Archive(str(win_fonts)), bold, bold, reg


FONT_ARCHIVE, FONT_DISPLAY_NAME, FONT_BOLD_NAME, FONT_REG_NAME = _resolve_font_archive()

# All 29 source PDFs (kept strictly read-only on disk)
PDF_SOURCES: dict[str, Path] = {
    "1": WORKSPACE_ROOT / "1.pdf",
    "2": WORKSPACE_ROOT / "2.pdf",
    "3": WORKSPACE_ROOT / "3.pdf",
    "4": NEW_PDF_DIR / "4.pdf",
    "5": NEW_PDF_DIR / "5.pdf",
    "6": NEW_PDF_DIR / "6.pdf",
    "q1000_1": NEW_PDF_DIR / "thousand 1.pdf",
    "q1000_2": NEW_PDF_DIR / "thousand 2.pdf",
    "q1000_3": NEW_PDF_DIR / "thousand 3.pdf",
    "q110_1": NEW_PDF_DIR / "110-1.pdf",
    "q110_2": NEW_PDF_DIR / "110-2.pdf",
    "q110_3": NEW_PDF_DIR / "110-3.pdf",
    "rel_1": NEW_PDF_DIR / "1 rel.pdf",
    "rel_2": NEW_PDF_DIR / "2 rel.pdf",
    "rel_3": NEW_PDF_DIR / "3 rel.pdf",
    "rel_4": NEW_PDF_DIR / "4 rel.pdf",
    "rel_5": NEW_PDF_DIR / "5 rel.pdf",
    "rel_6": NEW_PDF_DIR / "سلسلة_المودة_التربية_الدينية_الصف_السادس_الفصل_الأول_2026_2027_حمدي_مريم (2)(1).pdf",
    "exam_1": NEW_PDF_DIR / "exam1.pdf",
    "exam_2": NEW_PDF_DIR / "exam2.pdf",
    "exam_3": NEW_PDF_DIR / "exam3.pdf",
    "exam_fin_1": NEW_PDF_DIR / "1 exam fin.pdf",
    "exam_fin_2": NEW_PDF_DIR / "2 exam fin.pdf",
    "balaga_1": NEW_PDF_DIR / "balaga 1.pdf",
    "balaga_2": NEW_PDF_DIR / "balaga 2.pdf",
    "balaga_3": NEW_PDF_DIR / "balaga 3.pdf",
    "short_1": NEW_PDF_DIR / "سلسلة_المودة_أولى_إعدادي_الفصل_الأول_2026_حمدي_مريم.pdf",
    "short_2": NEW_PDF_DIR / "سلسلة_المودة_المذكرة_المختصرة_الشاملة_ثانية_إعدادي_الفصل_الأول_2027_حمدي_مريم (1).pdf",
    "short_3": NEW_PDF_DIR / "سلسلة_المودة_مذكرة_كتاب_الوزارة_عربي_٣ع_الترم_الأول_٢٠٢٧ (3)(1).pdf",
    "rev_1": NEW_PDF_DIR / "سلسلة_المودة_مراجعة_ليلة_الامتحان_أولى_إعدادي_معدل.pdf",
    "rev_2": NEW_PDF_DIR / "سلسلة_الأوائل_مراجعة_ليلة_الامتحان_ثانية_إعدادي_ترم1_2027_حمدي_مريم.pdf",
    "pkg1_rev": BUNDLE_PDF_DIR / "سلسلة_المودة_مراجعة_ليلة_الامتحان_أولى_إعدادي_عربي_2026_معدل_حمدي_مريم (1).pdf",
    "pkg1_exams": BUNDLE_PDF_DIR / "امتحانات_اللغة_العربية_اولى_اعدادي_ترم_اول_2026_2027_منهج_رئيسي.pdf",
    "pkg1_100q": BUNDLE_PDF_DIR / "امتحان_شامل_100_سؤال_أولى_إعدادي_سلسلة_المودة (1).pdf",
    "pkg1_nahw": BUNDLE_PDF_DIR / "سلسلة_الوصال_المراجعة_الشاملة_في_النحو_أولى_إعدادي_ترم1_أسماء_عادل_فكري.pdf",
    "pkg2_rev": BUNDLE_PDF_DIR / "سلسلة_المودة_مراجعة_ليلة_الامتحان_ثانية_إعدادي_عربي_2027_معدل_حمدي_مريم.pdf",
    "pkg2_exams": BUNDLE_PDF_DIR / "نماذج_نصف_العام_20_اختبار_رأسي_صفحتان_ثانية_إعدادي_2027 (2).pdf",
    "pkg2_nahw": BUNDLE_PDF_DIR / "سلسلة_الوصال_مراجعة_النحو_الشاملة_ثانية_إعدادي_ترم1_أسماء_عادل_فكري.pdf",
    "pkg3_exam": BUNDLE_PDF_DIR / "AlMawadda_3Prep_Double_Exam_Term1_2027.pdf",
    "pkg3_nahw": BUNDLE_PDF_DIR / "nahw_51_models_50_tarakomi_prep3_2027(1).pdf",
}

# Product catalog ID (1..26) -> list of (file_key, clean Arabic label for download buttons & filenames)
PRODUCT_FILES: dict[int, list[tuple[str, str]]] = {
    1: [("1", "مذكرة المراجعة الشاملة — الصف الأول الإعدادي")],
    2: [("2", "مذكرة المراجعة الشاملة — الصف الثاني الإعدادي")],
    3: [("3", "مذكرة المراجعة الشاملة — الصف الثالث الإعدادي")],
    4: [
        ("q1000_1", "مذكرة 1000 سؤال — الصف الأول الإعدادي"),
        ("q110_1", "مذكرة 110 سؤال نحو وإملاء — الصف الأول الإعدادي"),
    ],
    5: [
        ("q1000_2", "مذكرة 1000 سؤال — الصف الثاني الإعدادي"),
        ("q110_2", "مذكرة 110 سؤال نحو وإملاء — الصف الثاني الإعدادي"),
    ],
    6: [
        ("q1000_3", "مذكرة 1000 سؤال — الصف الثالث الإعدادي"),
        ("q110_3", "مذكرة 110 سؤال نحو وإملاء — الصف الثالث الإعدادي"),
    ],
    7: [("rel_1", "مذكرة التربية الدينية — الصف الأول الإعدادي")],
    8: [("rel_2", "مذكرة التربية الدينية — الصف الثاني الإعدادي")],
    9: [("rel_3", "مذكرة التربية الدينية — الصف الثالث الإعدادي")],
    10: [("6", "مذكرة المراجعة الشاملة — الصف السادس الابتدائي")],
    11: [("exam_1", "الامتحانات الشاملة — الصف الأول الإعدادي")],
    12: [("exam_2", "الامتحانات الشاملة — الصف الثاني الإعدادي")],
    13: [("exam_3", "الامتحانات الشاملة — الصف الثالث الإعدادي")],
    14: [("4", "مذكرة المراجعة الشاملة — الصف الرابع الابتدائي")],
    15: [("5", "مذكرة المراجعة الشاملة — الصف الخامس الابتدائي")],
    16: [("rel_5", "مذكرة التربية الدينية — الصف الخامس الابتدائي")],
    17: [
        ("exam_fin_1", "امتحانات كتاب الوزارة النهائية — الصف الأول الإعدادي"),
        ("q110_1", "مذكرة 110 سؤال نحو وإملاء — الصف الأول الإعدادي"),
    ],
    18: [
        ("exam_fin_2", "امتحانات كتاب الوزارة النهائية — الصف الثاني الإعدادي"),
        ("q110_2", "مذكرة 110 سؤال نحو وإملاء — الصف الثاني الإعدادي"),
    ],
    19: [("balaga_1", "مذكرة الظواهر البلاغية — الصف الأول الإعدادي")],
    20: [("balaga_2", "مذكرة الظواهر البلاغية — الصف الثاني الإعدادي")],
    21: [("balaga_3", "مذكرة الظواهر البلاغية — الصف الثالث الإعدادي")],
    22: [("rel_4", "مذكرة التربية الدينية — الصف الرابع الابتدائي")],
    23: [("short_1", "المذكرة المختصرة الشاملة — الصف الأول الإعدادي")],
    24: [("short_2", "المذكرة المختصرة الشاملة — الصف الثاني الإعدادي")],
    25: [("short_3", "المذكرة المختصرة الشاملة لكتاب الوزارة — الصف الثالث الإعدادي")],
    26: [("rel_6", "مذكرة التربية الدينية — الصف السادس الابتدائي")],
    27: [("rev_1", "مراجعة ليلة الامتحان — الصف الأول الإعدادي")],
    28: [("rev_2", "مراجعة ليلة الامتحان الشاملة — الصف الثاني الإعدادي")],
    29: [
        ("pkg1_rev", "مراجعة ليلة الامتحان — الصف الأول الإعدادي"),
        ("pkg1_exams", "20 امتحاناً نهائياً — الصف الأول الإعدادي"),
        ("pkg1_100q", "امتحان شامل 100 سؤال — الصف الأول الإعدادي"),
        ("pkg1_nahw", "المراجعة الشاملة في النحو (150 سؤالاً) — الصف الأول الإعدادي"),
    ],
    30: [
        ("pkg2_rev", "مراجعة ليلة الامتحان — الصف الثاني الإعدادي"),
        ("pkg2_exams", "نماذج نصف العام (20 اختباراً) — الصف الثاني الإعدادي"),
        ("pkg2_nahw", "مراجعة النحو الشاملة (170 سؤالاً) — الصف الثاني الإعدادي"),
    ],
    31: [
        ("pkg3_exam", "امتحان مضاعف شامل — الصف الثالث الإعدادي"),
        ("pkg3_nahw", "مراجعة النحو الشاملة والتراكمية — الصف الثالث الإعدادي"),
    ],
}

ALL_PRODUCT_IDS: tuple[int, ...] = tuple(PRODUCT_FILES.keys())

# Best 7 representative pages per product: (file_key, 0-based page_index, human label)
SHOWCASE_FILE_PAGES: dict[int, list[tuple[str, int, str]]] = {
    1: [
        ("1", 0, "الغلاف الخارجي"),
        ("1", 3, "نص الاستماع المقرر"),
        ("1", 23, "النص الشعري وتطبيقاته"),
        ("1", 42, "القطع النحوية التطبيقية"),
        ("1", 48, "بنك 100 سؤال نحو وإملاء"),
        ("1", 52, "نموذج امتحاني شامل"),
        ("1", 82, "نموذج الإجابة الشامل"),
    ],
    2: [
        ("2", 0, "الغلاف الخارجي"),
        ("2", 1, "الوحدة الأولى"),
        ("2", 4, "درس القراءة"),
        ("2", 32, "النص الشعري"),
        ("2", 77, "بنك 100 سؤال نحو"),
        ("2", 95, "نموذج امتحاني شامل"),
        ("2", 108, "نموذج الإجابة الشامل"),
    ],
    3: [
        ("3", 0, "الغلاف الخارجي"),
        ("3", 2, "درس القراءة المقرر"),
        ("3", 18, "اختبار الوحدة الأولى"),
        ("3", 85, "قواعد المشتقات الستة"),
        ("3", 93, "بنك 100 سؤال نحو"),
        ("3", 101, "نموذج البوكلت الشامل"),
        ("3", 118, "نموذج الإجابة الشامل"),
    ],
    4: [
        ("q1000_1", 0, "غلاف مذكرة 1000 سؤال"),
        ("q1000_1", 1, "أسئلة الوحدة الأولى"),
        ("q1000_1", 14, "أسئلة الوحدة الثانية"),
        ("q1000_1", 28, "أسئلة النحو التطبيقي"),
        ("q1000_1", 40, "الإملاء والكتابة"),
        ("q110_1", 0, "غلاف مذكرة 110 سؤال"),
        ("q110_1", 2, "تدريبات النحو والإملاء"),
    ],
    5: [
        ("q1000_2", 0, "غلاف مذكرة 1000 سؤال"),
        ("q1000_2", 1, "أسئلة الوحدة الأولى"),
        ("q1000_2", 14, "أسئلة الوحدة الثانية"),
        ("q1000_2", 28, "أسئلة النحو التطبيقي"),
        ("q1000_2", 40, "القواعد الإملائية والكتابة"),
        ("q110_2", 0, "غلاف مذكرة 110 سؤال"),
        ("q110_2", 2, "تدريبات النحو والإملاء"),
    ],
    6: [
        ("q1000_3", 0, "غلاف مذكرة 1000 سؤال"),
        ("q1000_3", 1, "أسئلة الوحدة الأولى"),
        ("q1000_3", 14, "أسئلة الوحدة الثانية"),
        ("q1000_3", 28, "أسئلة النحو والصرف"),
        ("q1000_3", 40, "القواعد الإملائية"),
        ("q110_3", 0, "غلاف مذكرة 110 سؤال"),
        ("q110_3", 2, "تدريبات النحو والإملاء"),
    ],
    7: [
        ("rel_1", 0, "الغلاف وفهرس المنهج"),
        ("rel_1", 1, "الدرس الأول (عقيدة)"),
        ("rel_1", 2, "شواهد وتدريبات الدرس"),
        ("rel_1", 14, "قسم القرآن والتجويد"),
        ("rel_1", 27, "العبادات والسير"),
        ("rel_1", 39, "امتحان شامل"),
        ("rel_1", 50, "نموذج الإجابة"),
    ],
    8: [
        ("rel_2", 0, "الغلاف وفهرس المنهج"),
        ("rel_2", 1, "الدرس الأول (عقيدة)"),
        ("rel_2", 2, "تدريبات الدرس الأول"),
        ("rel_2", 14, "قسم القرآن والتجويد"),
        ("rel_2", 27, "العبادات والسير"),
        ("rel_2", 39, "امتحان شامل"),
        ("rel_2", 50, "نموذج الإجابة"),
    ],
    9: [
        ("rel_3", 0, "الغلاف وفهرس المنهج"),
        ("rel_3", 1, "الدرس الأول (عقيدة)"),
        ("rel_3", 2, "تدريبات الدرس الأول"),
        ("rel_3", 14, "قسم القرآن والتجويد"),
        ("rel_3", 27, "العبادات والسير"),
        ("rel_3", 39, "امتحان شامل"),
        ("rel_3", 50, "نموذج الإجابة"),
    ],
    10: [
        ("6", 0, "الغلاف الخارجي"),
        ("6", 1, "فهرس المذكرة الشامل"),
        ("6", 2, "نص الاستماع — الوحدة الأولى"),
        ("6", 17, "النص الشعري وتطبيقاته"),
        ("6", 92, "قسم القواعد النحوية الشامل"),
        ("6", 102, "نموذج امتحان شامل"),
        ("6", 112, "نموذج الإجابة الاحترافي"),
    ],
    11: [
        ("exam_1", 0, "الغلاف الخارجي"),
        ("exam_1", 1, "الامتحان الشامل (1) — وجه أول"),
        ("exam_1", 2, "الامتحان الشامل (1) — نصوص ونحو"),
        ("exam_1", 11, "الامتحان الشامل (6)"),
        ("exam_1", 21, "الامتحان الشامل (11)"),
        ("exam_1", 41, "نموذج إجابة الامتحان (1)"),
        ("exam_1", 60, "نموذج إجابة الامتحان (20)"),
    ],
    12: [
        ("exam_2", 0, "الغلاف الخارجي"),
        ("exam_2", 1, "الامتحان الشامل (1) — وجه أول"),
        ("exam_2", 2, "الامتحان الشامل (1) — نصوص ونحو"),
        ("exam_2", 11, "الامتحان الشامل (6)"),
        ("exam_2", 21, "الامتحان الشامل (11)"),
        ("exam_2", 41, "نموذج إجابة الامتحان (1)"),
        ("exam_2", 60, "نموذج إجابة الامتحان (20)"),
    ],
    13: [
        ("exam_3", 0, "الغلاف الخارجي"),
        ("exam_3", 1, "فهرس النماذج والاختبارات"),
        ("exam_3", 2, "النموذج الأول — وجه أول"),
        ("exam_3", 3, "النموذج الأول — نصوص ونحو"),
        ("exam_3", 42, "الاختبار الاسترشادي الأول"),
        ("exam_3", 58, "ملحق الإجابات النموذجية"),
        ("exam_3", 71, "إجابات الاختبارات الاسترشادية"),
    ],
    14: [
        ("4", 0, "الغلاف الخارجي"),
        ("4", 1, "نص الاستماع — الوحدة الأولى"),
        ("4", 18, "بنك أسئلة الوحدة الأولى"),
        ("4", 39, "بنك أسئلة الوحدة الثانية"),
        ("4", 62, "بنك أسئلة الوحدة الثالثة"),
        ("4", 82, "نموذج امتحان شامل"),
        ("4", 98, "نموذج الإجابة الشامل"),
    ],
    15: [
        ("5", 0, "الغلاف الخارجي"),
        ("5", 1, "نص الاستماع — الوحدة الأولى"),
        ("5", 10, "النص الشعري وتطبيقاته"),
        ("5", 18, "بنك أسئلة الوحدة الأولى"),
        ("5", 37, "بنك أسئلة الوحدة الثانية"),
        ("5", 78, "نموذج امتحان نهائي"),
        ("5", 95, "نموذج الإجابة الشامل"),
    ],
    16: [
        ("rel_5", 0, "الغلاف الخارجي"),
        ("rel_5", 1, "الدرس الأول — العقيدة"),
        ("rel_5", 5, "قسم القرآن والتجويد"),
        ("rel_5", 15, "قسم العبادات والسير"),
        ("rel_5", 24, "بنك الأسئلة المتنوعة"),
        ("rel_5", 32, "اختبار شامل على المنهج"),
        ("rel_5", 40, "نموذج الإجابة الشامل"),
    ],
    17: [
        ("exam_fin_1", 0, "غلاف امتحانات كتاب الوزارة"),
        ("exam_fin_1", 1, "النموذج (1) — وجه أول"),
        ("exam_fin_1", 2, "النموذج (1) — نصوص ونحو وتعبير"),
        ("exam_fin_1", 19, "النموذج (10) — وجه أول"),
        ("exam_fin_1", 41, "نموذج الإجابة النموذجي"),
        ("q110_1", 0, "غلاف مذكرة 110 سؤال"),
        ("q110_1", 2, "تدريبات الـ 110 سؤال نحو وإملاء"),
    ],
    18: [
        ("exam_fin_2", 0, "غلاف امتحانات كتاب الوزارة"),
        ("exam_fin_2", 1, "النموذج (1) — وجه أول"),
        ("exam_fin_2", 2, "النموذج (1) — نصوص ونحو وتعبير"),
        ("exam_fin_2", 19, "النموذج (10) — وجه أول"),
        ("exam_fin_2", 41, "نموذج الإجابة النموذجي"),
        ("q110_2", 0, "غلاف مذكرة 110 سؤال"),
        ("q110_2", 2, "تدريبات الـ 110 سؤال نحو وإملاء"),
    ],
    19: [
        ("balaga_1", 0, "الغلاف الخارجي"),
        ("balaga_1", 1, "التعبير الحقيقي والمجازي"),
        ("balaga_1", 2, "التشبيه والتصوير الجميل"),
        ("balaga_1", 9, "بنك 100 سؤال اختيار من متعدد"),
        ("balaga_1", 17, "بنك 50 سؤال صح وخطأ"),
        ("balaga_1", 19, "تدريبات النص الشعري (وجه الوطن)"),
        ("balaga_1", 25, "نموذج الإجابة النموذجي الشامل"),
    ],
    20: [
        ("balaga_2", 0, "الغلاف الخارجي"),
        ("balaga_2", 1, "التعبير الحقيقي والمجازي"),
        ("balaga_2", 4, "الموسيقى والتصريع وحسن التقسيم"),
        ("balaga_2", 8, "بنك 100 سؤال اختيار من متعدد"),
        ("balaga_2", 14, "بنك 50 سؤال صح وخطأ"),
        ("balaga_2", 16, "تدريبات النص الشعري (مصر التي في خاطري)"),
        ("balaga_2", 22, "نموذج الإجابة النموذجي الشامل"),
    ],
    21: [
        ("balaga_3", 0, "الغلاف الخارجي"),
        ("balaga_3", 1, "الشرح الوافي للظواهر البلاغية"),
        ("balaga_3", 5, "بنك 100 سؤال اختيار من متعدد"),
        ("balaga_3", 13, "بنك 50 سؤال صواب وخطأ"),
        ("balaga_3", 15, "تطبيقات النصوص الشعرية"),
        ("balaga_3", 17, "تدريبات نص تاج الفضائل"),
        ("balaga_3", 21, "نموذج الإجابة النموذجي الكامل"),
    ],
    22: [
        ("rel_4", 0, "الغلاف الخارجي"),
        ("rel_4", 1, "فهرس محتويات المذكرة"),
        ("rel_4", 2, "الوحدة الأولى — الإيمان بالرسل"),
        ("rel_4", 23, "الاختبار الأول على الوحدة الأولى"),
        ("rel_4", 54, "الوحدة الثالثة — الدين وقبول الآخر"),
        ("rel_4", 80, "الاختبار الشامل الأول على المنهج"),
        ("rel_4", 85, "نموذج الإجابة النموذجية الكاملة"),
    ],
    23: [
        ("short_1", 0, "الغلاف الخارجي"),
        ("short_1", 1, "ملخص الدرس الأول وجدول المفردات"),
        ("short_1", 10, "تدريبات وأسئلة المنهج"),
        ("short_1", 17, "الاختبار الشامل على الوحدة الأولى"),
        ("short_1", 35, "الاختبار الشامل على الوحدة الثانية"),
        ("short_1", 53, "الاختبار النهائي الشامل"),
        ("short_1", 69, "نموذج الإجابة النموذجي"),
    ],
    24: [
        ("short_2", 0, "الغلاف الخارجي"),
        ("short_2", 1, "ملخص الدرس الأول والمفردات"),
        ("short_2", 12, "أسئلة وتدريبات الوحدة الأولى"),
        ("short_2", 28, "شرح وتحليل الدروس"),
        ("short_2", 48, "اختبار شامل"),
        ("short_2", 62, "نماذج شاملة بقطع نحو أصلية"),
        ("short_2", 76, "ملحق الإجابات النموذجية"),
    ],
    25: [
        ("short_3", 0, "الغلاف الخارجي"),
        ("short_3", 1, "فهرس محتويات المذكرة"),
        ("short_3", 2, "ملخص الدرس الأول والمفردات"),
        ("short_3", 14, "امتحان شامل على الوحدة الأولى"),
        ("short_3", 44, "قسم القواعد النحوية"),
        ("short_3", 50, "النموذج الاسترشادي الأول"),
        ("short_3", 90, "ملحق الإجابات النموذجية"),
    ],
    26: [
        ("rel_6", 0, "الغلاف الخارجي"),
        ("rel_6", 1, "فهرس المذكرة ومواصفات الورقة الامتحانية"),
        ("rel_6", 2, "الدرس الأول — الإيمان باليوم الآخر"),
        ("rel_6", 16, "اختبار شامل على الوحدة الأولى"),
        ("rel_6", 32, "اختبار شامل على الوحدة الثانية"),
        ("rel_6", 48, "النموذج النهائي الشامل الأول"),
        ("rel_6", 63, "نموذج الإجابة المضغوط"),
    ],
    27: [
        ("rev_1", 0, "الغلاف الخارجي"),
        ("rev_1", 1, "ملخص الدرس الأول والمفردات"),
        ("rev_1", 4, "نص شعري وتذوق جمالي"),
        ("rev_1", 13, "مفاهيم التذوق الجمالي والبلاغة"),
        ("rev_1", 15, "القواعد النحوية وتطبيقاتها"),
        ("rev_1", 20, "بنك أسئلة المراجعة السريعة"),
        ("rev_1", 21, "الاختبار الشامل الأول"),
    ],
    28: [
        ("rev_2", 0, "الغلاف الخارجي"),
        ("rev_2", 1, "ملخص الدرس الأول والمفردات"),
        ("rev_2", 5, "القواعد النحوية للوحدة الأولى"),
        ("rev_2", 16, "نص شعري وشرح وتحليل"),
        ("rev_2", 19, "بنك الظواهر البلاغية والمفاهيم الأدبية"),
        ("rev_2", 20, "بنك قطع النحو المقررة المجابة"),
        ("rev_2", 21, "الاختبار الشامل الأول"),
    ],
    29: [
        ("pkg1_rev", 0, "غلاف مراجعة ليلة الامتحان"),
        ("pkg1_rev", 1, "مراجعة ليلة الامتحان — الدرس الأول"),
        ("pkg1_rev", 21, "ملحق الهمزات والاستماع والإملاء"),
        ("pkg1_exams", 0, "غلاف بنك 20 امتحاناً نهائياً"),
        ("pkg1_exams", 1, "نموذج الامتحان النهائي الأول"),
        ("pkg1_100q", 0, "الامتحان الشامل — 100 سؤال"),
        ("pkg1_nahw", 0, "مراجعة النحو الشاملة — 150 سؤالاً"),
    ],
    30: [
        ("pkg2_rev", 0, "غلاف مراجعة ليلة الامتحان"),
        ("pkg2_rev", 1, "مراجعة ليلة الامتحان — الدرس الأول"),
        ("pkg2_rev", 21, "ملحق المعلم ومفتاح الإجابات"),
        ("pkg2_exams", 0, "غلاف نماذج نصف العام (20 اختباراً)"),
        ("pkg2_exams", 1, "نموذج اختبار نصف العام الأول — وجه 1"),
        ("pkg2_exams", 2, "نموذج اختبار نصف العام الأول — وجه 2"),
        ("pkg2_nahw", 0, "مراجعة النحو الشاملة — 170 سؤالاً"),
    ],
    31: [
        ("pkg3_exam", 0, "الامتحان المضاعف الشامل — صفحة 1"),
        ("pkg3_exam", 1, "الامتحان المضاعف الشامل — صفحة 2"),
        ("pkg3_exam", 2, "الامتحان المضاعف الشامل — صفحة 3"),
        ("pkg3_exam", 3, "الامتحان المضاعف الشامل — صفحة 4"),
        ("pkg3_nahw", 0, "مراجعة النحو الشاملة — صفحة 1"),
        ("pkg3_nahw", 1, "مراجعة النحو الشاملة — صفحة 2"),
        ("pkg3_nahw", 3, "أسئلة النحو التراكمية — صفحة 4"),
    ],
}

BRAND_KEYWORDS = (
    "سلسلة مريم",
    "داليا عاطف",
    "دَالْيَا عَاطِف",
    "01002734233",
    "القائد في اللغة العربية",
    "القائد في اللغة",
    "القاǞد في اللغة",
    "محمد بكر",
    "مُحَمَّدُ بَكْر",
    "01224962466",
    "إلى طالب القائد",
    "لى طالب القاǞد",
    "سلسلة مذكرات الفصيح",
    "بهجت رأفت",
    "أ. بهجت",
    "نلتقي لنرتقي",
    "٣٥٩٣٧٠٦٩٠١٠",
    "01096073953",
    "سلسلة أيلن",
    "أيلن في اللغة",
    "آية عبد المنعم",
    "العزالي",
    "01010209508",
    "معا نحو التفوق",
    "معً ا نحو التفوق",
    "مًع ا نحو التفوق",
    "مذكرة الوسام",
    "الأستاذة وسام",
    "01004984782",
    "إلى طلاب سلسلة مريم",
    "لى طالب سلسلة مريم",
    "أسماء عادل",
    "محمد فكري",
    "01007183535",
    "سلسلة المودة",
    "حمدي مريم",
    "01090301110",
    "ألا انهض وسر",
    "العميد",
    "محمد سيد",
    "01118989648",
    "٠١١١٨٩٨٩٦٤٨",
    "حلمي عزمي",
    "01065365332",
    "مفيش تعقيد",
)

_TASHKEEL_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")


def _norm_ar(text: str) -> str:
    return _TASHKEEL_RE.sub("", text).strip()


def _has_brand(text: str) -> bool:
    norm = _norm_ar(text)
    return any(_norm_ar(kw) in norm for kw in BRAND_KEYWORDS)


def _span_is_brand(stxt: str) -> bool:
    n = _norm_ar(stxt).strip(" —|/•:«»()[]-")
    return _has_brand(stxt) or n in (
        "الأستاذ",
        "الستاذ",
        "استاذ",
        "أستاذ",
        "الأستاذة",
        "أستاذة",
        "إعداد",
        "عداد",
        "للتواصل",
        "وتنسيق",
        "إعداد وتنسيق",
        "ت",
        "أ",
    )


_CM_OR_TM_RE = re.compile(
    r"^\s*([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s+(cm|Tm)\s*$"
)


def _strip_rotated_watermark_stream(stream_text: str) -> tuple[str, bool]:
    lines = stream_text.splitlines()
    stack: list[dict] = []
    drop_ranges: list[tuple[int, int]] = []

    for idx, line in enumerate(lines):
        tok = line.strip()
        if tok == "q":
            stack.append({"start": idx, "rotated": False, "has_bt": False})
            continue

        if stack:
            m = _CM_OR_TM_RE.match(tok)
            if m and m.group(7) == "cm":
                b_val = float(m.group(2))
                c_val = float(m.group(3))
                if abs(b_val) > 0.1 and abs(c_val) > 0.1:
                    stack[-1]["rotated"] = True
            elif tok == "BT":
                stack[-1]["has_bt"] = True
                if len(stack) >= 2 and stack[-2]["rotated"]:
                    stack[-2]["has_bt"] = True

        if tok == "Q" and stack:
            blk = stack.pop()
            if blk["rotated"] and blk["has_bt"]:
                drop_ranges.append((blk["start"], idx))

    if not drop_ranges:
        return stream_text, False

    drop_ranges.sort()
    merged: list[tuple[int, int]] = []
    for s, e in drop_ranges:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    kept_lines: list[str] = []
    cur = 0
    for s, e in merged:
        kept_lines.extend(lines[cur:s])
        cur = e + 1
    kept_lines.extend(lines[cur:])
    return "\n".join(kept_lines) + "\n", True


def _strip_diagonal_watermarks(doc: fitz.Document) -> int:
    modified_pages = 0
    for page in doc:
        page_changed = False
        for xref in page.get_contents():
            raw = doc.xref_stream(xref)
            if not raw:
                continue
            txt = raw.decode("latin1", errors="replace")
            cleaned, changed = _strip_rotated_watermark_stream(txt)
            if changed:
                doc.update_stream(xref, cleaned.encode("latin1"))
                page_changed = True
        if page_changed:
            modified_pages += 1
    return modified_pages


def _strip_tiling_pattern_watermarks(doc: fitz.Document) -> int:
    """Clear tiling pattern (/PatternType 1) streams used for faint tiled background watermarks."""
    cleared = 0
    seen_xrefs: set[int] = set()
    for page in doc:
        page_obj = doc.xref_object(page.xref)
        m = re.search(r"/Pattern\s*<<([^>]*)>>", page_obj)
        if not m:
            continue
        for pat_ref in re.findall(r"/\S+\s+(\d+)\s+0\s+R", m.group(1)):
            xref = int(pat_ref)
            if xref in seen_xrefs:
                continue
            seen_xrefs.add(xref)
            pat_obj = doc.xref_object(xref)
            if "/PatternType 1" in pat_obj:
                doc.update_stream(xref, b"")
                cleared += 1
    return cleared


def _apply_redactions_safe(page: fitz.Page, rects: list[fitz.Rect]) -> None:
    if not rects:
        return
    for r in rects:
        inset = fitz.Rect(r.x0, r.y0 + 0.4, r.x1, max(r.y0 + 1.0, r.y1 - 0.4))
        page.add_redact_annot(inset, fill=None)
    page.apply_redactions(
        images=fitz.PDF_REDACT_IMAGE_NONE,
        graphics=fitz.PDF_REDACT_LINE_ART_NONE,
    )


def _draw_editorial_vector_cover(
    doc: fitz.Document,
    replace_p0: bool,
    pill_title: str,
    main_title: str,
    subtitle: str,
    grade_label: str,
    footer_line1: str,
    footer_line2: str,
) -> None:
    """Draw a clean editorial vector A4 cover with reserved cards for dynamic customer branding."""
    if replace_p0:
        doc.delete_page(0)
    page = doc.new_page(0, width=595, height=842)

    paper = (0.980, 0.969, 0.949)
    sand = (0.949, 0.925, 0.882)
    green = (0.106, 0.263, 0.196)
    brass = (0.690, 0.490, 0.231)
    white = (1.0, 1.0, 1.0)

    # Background + outer editorial frame
    page.draw_rect(fitz.Rect(0, 0, 595, 842), color=None, fill=paper)
    page.draw_rect(fitz.Rect(22, 22, 573, 820), color=green, fill=None, width=2.4)
    page.draw_rect(fitz.Rect(28, 28, 567, 814), color=brass, fill=None, width=0.9)

    for cx, cy in ((28, 28), (567, 28), (28, 814), (567, 814)):
        page.draw_circle(fitz.Point(cx, cy), 4.5, color=green, fill=brass, width=0.8)

    # Top series banner card (left empty for dynamic {series_name})
    page.draw_rect(fitz.Rect(95, 50, 500, 120), color=brass, fill=green, width=1.6, radius=0.14)
    page.draw_rect(fitz.Rect(105, 136, 490, 170), color=brass, fill=sand, width=0.9, radius=0.22)

    # Center medallion card
    page.draw_rect(fitz.Rect(58, 198, 537, 560), color=green, fill=white, width=1.8, radius=0.04)
    page.draw_rect(fitz.Rect(64, 204, 531, 554), color=brass, fill=None, width=0.8, radius=0.03)
    page.draw_rect(fitz.Rect(150, 226, 445, 258), color=None, fill=brass, radius=0.25)
    page.draw_rect(fitz.Rect(105, 398, 490, 446), color=brass, fill=green, width=1.1, radius=0.22)

    # Bottom teacher + phone card (left clean for dynamic stamping)
    page.draw_rect(fitz.Rect(85, 646, 510, 776), color=brass, fill=green, width=1.6, radius=0.12)
    page.draw_rect(fitz.Rect(155, 728, 440, 762), color=brass, fill=white, width=1.0, radius=0.24)

    css = f"""
    @font-face {{ font-family: 'ArDisplay'; src: url('{FONT_DISPLAY_NAME}'); }}
    @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
    @font-face {{ font-family: 'ArReg'; src: url('{FONT_REG_NAME}'); }}
    body {{ margin: 0; padding: 0; direction: rtl; text-align: center; font-family: 'ArBold', sans-serif; }}
    """
    page.insert_htmlbox(
        fitz.Rect(115, 141, 480, 166),
        '<div style="font-family:\'ArBold\';font-size:11pt;color:#1B4332;">نَحْوَ تَفَوُّقٍ دَائِمٍ وَدَرَجَةٍ نِهَائِيَّةٍ فِي اللُّغَةِ الْعَرَبِيَّةِ</div>',
        css=css,
        archive=FONT_ARCHIVE,
    )
    page.insert_htmlbox(
        fitz.Rect(155, 231, 440, 255),
        f'<div style="font-family:\'ArBold\';font-size:11.5pt;color:#FFFFFF;">{pill_title}</div>',
        css=css,
        archive=FONT_ARCHIVE,
    )
    page.insert_htmlbox(
        fitz.Rect(75, 272, 520, 386),
        f'<div style="font-family:\'ArDisplay\';font-size:35pt;color:#1B4332;line-height:1.25;">{main_title}</div>'
        f'<div style="font-family:\'ArBold\';font-size:15.5pt;color:#1F1C18;margin-top:6px;">{subtitle}</div>',
        css=css,
        archive=FONT_ARCHIVE,
    )
    page.insert_htmlbox(
        fitz.Rect(115, 405, 480, 442),
        f'<div style="font-family:\'ArBold\';font-size:15.5pt;color:#F4D35E;">{grade_label}</div>',
        css=css,
        archive=FONT_ARCHIVE,
    )
    page.insert_htmlbox(
        fitz.Rect(80, 464, 515, 542),
        f'<div style="font-family:\'ArBold\';font-size:12pt;color:#5E564C;line-height:1.6;">'
        f'{footer_line1}<br><span style="color:#1B4332;">{footer_line2}</span>'
        f'</div>',
        css=css,
        archive=FONT_ARCHIVE,
    )


def _draw_q1000_vector_cover(doc: fitz.Document, file_key: str) -> None:
    """Replace the heavy bitmap cover of thousand 1/2/3 with a sharp editorial vector A4 cover."""
    grade_labels = {
        "q1000_1": "الصف الأول الإعدادي",
        "q1000_2": "الصف الثاني الإعدادي",
        "q1000_3": "الصف الثالث الإعدادي — الشهادة الإعدادية",
    }
    _draw_editorial_vector_cover(
        doc=doc,
        replace_p0=True,
        pill_title="بنك الأسئلة الشامل — لغة عربية",
        main_title="مذكرة الـ ١٠٠٠ سؤال",
        subtitle="أسئلة موضوعية وتطبيقية شاملة على كل درس",
        grade_label=grade_labels[file_key],
        footer_line1="الفصل الدراسي الأول ٢٠٢٦ / ٢٠٢٧ — كتاب الوزارة وكتاب التقييمات",
        footer_line2="الاستماع • القراءة والنصوص • النحو والإملاء والتعبير",
    )


def _insert_exam_vector_cover(doc: fitz.Document, file_key: str) -> None:
    """Prepend a crisp editorial vector A4 cover at index 0 for exam_1 and exam_2."""
    grade_labels = {
        "exam_1": "الصف الأول الإعدادي",
        "exam_2": "الصف الثاني الإعدادي",
    }
    _draw_editorial_vector_cover(
        doc=doc,
        replace_p0=False,
        pill_title="بنك الامتحانات الشاملة — لغة عربية",
        main_title="٢٠ امتحاناً شاملاً",
        subtitle="امتحانات مطابقة لمواصفات الورقة الامتحانية + نماذج الإجابة الكاملة",
        grade_label=grade_labels[file_key],
        footer_line1="الفصل الدراسي الأول ٢٠٢٦ / ٢٠٢٧ — ٦٠ درجة لكل امتحان",
        footer_line2="الاستماع • القراءة والنصوص • النحو والإملاء والتعبير",
    )


def _redact_cover_and_inner(doc: fitz.Document, file_key: str) -> None:
    if file_key in ("exam_1", "exam_2"):
        _insert_exam_vector_cover(doc, file_key)

    p0 = doc[0]
    cover_rects: list[fitz.Rect] = []
    if file_key == "1":
        cover_rects = [
            fitz.Rect(95, 48, 500, 93),
            fitz.Rect(95, 684, 500, 749),
            fitz.Rect(172, 751, 424, 787),
        ]
    elif file_key == "2":
        cover_rects = [
            fitz.Rect(170, 212, 425, 282),
            fitz.Rect(145, 530, 450, 620),
        ]
    elif file_key == "3":
        cover_rects = [
            fitz.Rect(178, 46, 417, 108),
            fitz.Rect(145, 654, 450, 752),
        ]
    elif file_key == "rel_4":
        cover_rects = [
            fitz.Rect(128, 287, 467, 307),
            fitz.Rect(80, 506, 515, 585),
        ]
    elif file_key == "rel_5":
        cover_rects = [fitz.Rect(112, 429, 482, 498)]
    elif file_key == "rel_6":
        cover_rects = [
            fitz.Rect(192, 214, 404, 258),
            fitz.Rect(158, 549, 438, 604),
        ]
    elif file_key.startswith("rel_"):
        cover_rects = [fitz.Rect(90, 52, 505, 102)]
        if file_key == "rel_1":
            cover_rects.append(fitz.Rect(60, 706, 534, 735))
        elif file_key == "rel_2":
            cover_rects.append(fitz.Rect(60, 694, 534, 723))
        else:
            cover_rects.append(fitz.Rect(60, 708, 534, 737))
    elif file_key in ("q110_1", "q110_2"):
        y_off = 10 if file_key == "q110_2" else 0
        cover_rects = [fitz.Rect(165, 542 + y_off, 430, 608 + y_off)]
    elif file_key == "q110_3":
        cover_rects = [fitz.Rect(150, 496, 445, 566)]
    elif file_key == "4":
        cover_rects = [
            fitz.Rect(110, 260, 485, 353),
            fitz.Rect(130, 528, 465, 600),
        ]
    elif file_key == "5":
        cover_rects = [
            fitz.Rect(95, 165, 500, 234),
            fitz.Rect(190, 383, 405, 452),
        ]
    elif file_key == "6":
        cover_rects = [
            fitz.Rect(110, 254, 485, 346),
            fitz.Rect(175, 693, 420, 760),
        ]
    elif file_key == "exam_3":
        cover_rects = [
            fitz.Rect(80, 70, 515, 148),
            fitz.Rect(80, 128, 515, 177),
            fitz.Rect(170, 174, 425, 208),
            fitz.Rect(80, 682, 515, 742),
            fitz.Rect(185, 743, 410, 788),
        ]
    elif file_key == "exam_fin_1":
        cover_rects = [
            fitz.Rect(110, 136, 485, 182),
            fitz.Rect(205, 536, 390, 602),
        ]
    elif file_key == "exam_fin_2":
        cover_rects = [
            fitz.Rect(140, 200, 455, 260),
            fitz.Rect(175, 552, 420, 614),
        ]
    elif file_key == "balaga_1":
        cover_rects = [
            fitz.Rect(78, 160, 518, 213),
            fitz.Rect(168, 573, 428, 646),
        ]
    elif file_key == "balaga_2":
        cover_rects = [
            fitz.Rect(82, 150, 514, 241),
            fitz.Rect(168, 570, 428, 643),
        ]
    elif file_key == "balaga_3":
        cover_rects = [
            fitz.Rect(160, 200, 435, 240),
            fitz.Rect(112, 568, 484, 640),
        ]
    elif file_key == "short_1":
        cover_rects = [
            fitz.Rect(145, 116, 450, 155),
            fitz.Rect(184, 409, 411, 479),
        ]
    elif file_key == "short_2":
        cover_rects = [
            fitz.Rect(110, 214, 485, 253),
            fitz.Rect(110, 566, 485, 634),
        ]
    elif file_key == "short_3":
        cover_rects = [
            fitz.Rect(110, 215, 485, 254),
            fitz.Rect(110, 517, 485, 582),
        ]
    elif file_key == "rev_1":
        cover_rects = [
            fitz.Rect(165, 128, 430, 188),
            fitz.Rect(125, 634, 470, 710),
        ]
    elif file_key == "rev_2":
        cover_rects = [
            fitz.Rect(120, 186, 475, 236),
            fitz.Rect(92, 618, 512, 658),
        ]
    elif file_key == "pkg1_rev":
        cover_rects = [
            fitz.Rect(105, 214, 490, 266),
            fitz.Rect(175, 562, 420, 624),
        ]
    elif file_key == "pkg1_exams":
        cover_rects = [
            fitz.Rect(110, 136, 485, 182),
            fitz.Rect(205, 536, 390, 600),
        ]
    elif file_key == "pkg1_100q":
        cover_rects = [
            fitz.Rect(410, 20, 566, 69),
            fitz.Rect(18, 816, 578, 840),
        ]
    elif file_key == "pkg1_nahw":
        cover_rects = [
            fitz.Rect(22, 18, 574, 54),
            fitz.Rect(130, 818, 465, 840),
        ]
    elif file_key == "pkg2_rev":
        cover_rects = [
            fitz.Rect(105, 171, 490, 212),
            fitz.Rect(175, 606, 420, 667),
        ]
    elif file_key == "pkg2_exams":
        cover_rects = [
            fitz.Rect(112, 236, 483, 405),
            fitz.Rect(215, 536, 380, 604),
        ]
    elif file_key == "pkg2_nahw":
        cover_rects = [
            fitz.Rect(422, 22, 570, 56),
            fitz.Rect(18, 819, 578, 840),
        ]
    elif file_key == "pkg3_exam":
        cover_rects = [
            fitz.Rect(318, 46, 554, 83),
            fitz.Rect(40, 47, 146, 84),
            fitz.Rect(75, 815, 520, 838),
        ]
    elif file_key == "pkg3_nahw":
        cover_rects = [
            fitz.Rect(422, 38, 542, 72),
            fitz.Rect(58, 38, 165, 72),
        ]

    _apply_redactions_safe(p0, cover_rects)

    if file_key.startswith("q1000_"):
        _draw_q1000_vector_cover(doc, file_key)

    for pi in range(1, len(doc)):
        page = doc[pi]
        rects: list[fitz.Rect] = []

        if file_key == "1":
            if pi == 1:
                rects.append(fitz.Rect(30, 764, 565, 818))
                rects.append(fitz.Rect(175, 548, 420, 582))
            else:
                rects.append(fitz.Rect(95, 814, 500, 841))
        elif file_key == "2":
            rects.append(fitz.Rect(14, 813, 345, 840))
        elif file_key == "3":
            rects.append(fitz.Rect(15, 813, 580, 841))
            if pi == 118:
                rects.append(fitz.Rect(40, 26, 555, 85))
        elif file_key == "rel_4":
            rects.append(fitz.Rect(160, 816, 572, 836))
            if pi == 1:
                rects.append(fitz.Rect(34, 70.5, 560, 90.0))
            elif pi in (23, 24, 25, 26, 27, 49, 50, 51, 52, 53, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84):
                rects.append(fitz.Rect(40, 71.5, 555, 86.0))
            elif pi == 85:
                rects.append(fitz.Rect(42, 31, 552, 84))
        elif file_key == "rel_5":
            # Keep left title and centered bottom "صفحة X من 45" untouched
            rects.append(fitz.Rect(370, 4, 572, 28))
        elif file_key == "rel_6":
            rects.append(fitz.Rect(30, 2, 565, 23))
            rects.append(fitz.Rect(160, 817, 572, 838))
            for b in page.get_text("dict")["blocks"]:
                if b["type"] != 0:
                    continue
                for l in b["lines"]:
                    if abs(l["dir"][1]) > 0.1:
                        continue
                    ly0 = l["bbox"][1]
                    if (34 <= ly0 <= 56) or (694 <= ly0 <= 730):
                        ltxt = "".join(s["text"] for s in l["spans"])
                        if _has_brand(ltxt):
                            lb = l["bbox"]
                            rects.append(fitz.Rect(lb[0] - 1, lb[1], lb[2] + 1, lb[3]))
            if pi == 1:
                rects.append(fitz.Rect(40, 35, 555, 76))
        elif file_key.startswith("rel_"):
            # Keep left page counter (x < 130); redact right/center footer branding + poem
            rects.append(fitz.Rect(132, 794, 565, 823))
            if pi == 48:
                # Top line of answer-key banner without touching line 2 ("نماذج الإجابة...")
                rects.append(fitz.Rect(240, 44, 548, 60.0))
            elif pi == len(doc) - 1:
                y_start = {"rel_1": 572.2, "rel_2": 654.6, "rel_3": 670.4}[file_key]
                rects.append(fitz.Rect(48, y_start, 548, y_start + 54))
        elif file_key.startswith("q1000_"):
            # Top-right brand in header bar (y=13..31, x>=398)
            rects.append(fitz.Rect(398, 12, 574, 31))
            # Bottom footer: redact ONLY actual footer lines (y >= 797 with brand/poem), never Q50 text!
            for b in page.get_text("dict")["blocks"]:
                if b["type"] != 0:
                    continue
                for l in b["lines"]:
                    if abs(l["dir"][1]) > 0.1:
                        continue
                    ly0 = l["bbox"][1]
                    if ly0 < 796:
                        continue
                    ltxt = "".join(s["text"] for s in l["spans"])
                    if _has_brand(ltxt) or "التقييمات" in ltxt or "من 40" in ltxt or "من ٤٠" in ltxt:
                        lb = l["bbox"]
                        rects.append(fitz.Rect(lb[0] - 2, lb[1], lb[2] + 2, lb[3]))
        elif file_key in ("q110_1", "q110_2"):
            # Top-left teacher/phone (x<230, y<29) + bottom-right teacher/phone (x>340, y>810)
            rects.append(fitz.Rect(28, 6, 232, 28))
            rects.append(fitz.Rect(340, 810, 568, 834))
        elif file_key == "q110_3":
            rects.append(fitz.Rect(40, 808, 555, 836))
            # Clean header branding on p.2 (e.g., 01007183535 • أ/ أسماء عادل) while keeping grade title
            if pi == 1:
                for b in page.get_text("dict")["blocks"]:
                    if b["type"] != 0:
                        continue
                    for l in b["lines"]:
                        if abs(l["dir"][1]) > 0.1 or l["bbox"][1] > 65:
                            continue
                        ltxt = "".join(s["text"] for s in l["spans"])
                        if _has_brand(ltxt):
                            for s in l["spans"]:
                                if _span_is_brand(s["text"]) or s["bbox"][0] < 405:
                                    sb = s["bbox"]
                                    rects.append(fitz.Rect(sb[0] - 1, sb[1], sb[2] + 1, sb[3]))
        elif file_key == "4":
            # Keep left crimson page counter untouched
            rects.append(fitz.Rect(110, 816, 576, 840))
            if pi == 90:
                rects.append(fitz.Rect(60, 22, 535, 66))
        elif file_key == "5":
            for b in page.get_text("dict")["blocks"]:
                if b["type"] != 0:
                    continue
                for l in b["lines"]:
                    if abs(l["dir"][1]) > 0.1 or l["bbox"][1] < 790:
                        continue
                    ltxt = "".join(s["text"] for s in l["spans"])
                    if _has_brand(ltxt):
                        lb = l["bbox"]
                        rects.append(fitz.Rect(lb[0] - 2, lb[1], lb[2] + 2, lb[3]))
            if pi == 87:
                rects.append(fitz.Rect(370, 20, 564, 44))
            elif pi == 91:
                rects.append(fitz.Rect(35, 19, 212, 41))
        elif file_key == "6":
            # Top header: redact only #1e3a5f spans (color != white), preserving the left navy section badge
            for b in page.get_text("dict")["blocks"]:
                if b["type"] != 0:
                    continue
                for l in b["lines"]:
                    if abs(l["dir"][1]) > 0.1:
                        continue
                    for s in l["spans"]:
                        if s["bbox"][1] < 55 and s["color"] != 0xFFFFFF:
                            sb = s["bbox"]
                            rects.append(fitz.Rect(sb[0] - 1, sb[1], sb[2] + 1, sb[3]))
            # Bottom footer: redact right teacher/phone and left brand, keeping center red page pill untouched
            rects.append(fitz.Rect(320, 795, 565, 816))
            rects.append(fitz.Rect(30, 795, 240, 816))
            if pi == 1:
                # Page 2 yellow features box heading ("مميزات مذكرة العميد المطورة") without touching "(٢٠٢٦ / ٢٠٢٧)" or line 2
                rects.append(fitz.Rect(396.5, 719.5, 552.5, 734.5))
            elif pi == len(doc) - 1:
                # Page 128 dark-navy completion banner inside orange frame
                rects.append(fitz.Rect(42, 470, 553, 528))
        elif file_key in ("exam_1", "exam_2"):
            # pi = 1..60 (since cover was prepended at index 0)
            if (pi % 2 == 1 and pi <= 40) or pi >= 41:
                rects.append(fitz.Rect(482, 31, 554, 53))
                rects.append(fitz.Rect(45, 31, 120, 53))
            else:
                rects.append(fitz.Rect(30, 22, 260, 42))
            rects.append(fitz.Rect(25, 814, 570, 838))
        elif file_key == "exam_3":
            if pi == 1:
                rects.append(fitz.Rect(90, 33, 505, 62))
                rects.append(fitz.Rect(70, 61, 525, 83))
                rects.append(fitz.Rect(150, 793, 565, 815))
            else:
                for b in page.get_text("dict")["blocks"]:
                    if b["type"] != 0:
                        continue
                    for l in b["lines"]:
                        if abs(l["dir"][1]) > 0.1:
                            continue
                        for s in l["spans"]:
                            if s["bbox"][1] < 52 and s["color"] == 0xFEF08A:
                                sb = s["bbox"]
                                rects.append(fitz.Rect(sb[0] - 1, sb[1], sb[2] + 1, sb[3]))
                rects.append(fitz.Rect(340, 793, 565, 815))
        elif file_key == "exam_fin_1":
            if pi <= 39 and pi % 2 == 1:
                for b in page.get_text("dict")["blocks"]:
                    if b["type"] != 0:
                        continue
                    for l in b["lines"]:
                        if abs(l["dir"][1]) > 0.1 or l["bbox"][1] >= 50:
                            continue
                        for s in l["spans"]:
                            if s["bbox"][0] >= 400 and _has_brand(s["text"]):
                                sb = s["bbox"]
                                rects.append(fitz.Rect(sb[0] - 0.5, sb[1], sb[2] + 1, sb[3]))
                rects.append(fitz.Rect(28, 797, 224, 817))
            elif pi <= 40:
                rects.append(fitz.Rect(27, 798.5, 224, 818))
            elif pi == 41:
                rects.append(fitz.Rect(30, 19, 565, 62))
        elif file_key == "exam_fin_2":
            if pi <= 39 and pi % 2 == 1:
                for b in page.get_text("dict")["blocks"]:
                    if b["type"] != 0:
                        continue
                    for l in b["lines"]:
                        if abs(l["dir"][1]) > 0.1 or l["bbox"][1] >= 52:
                            continue
                        for s in l["spans"]:
                            if s["color"] == 0x03543F:
                                sb = s["bbox"]
                                rects.append(fitz.Rect(sb[0] - 1, sb[1], sb[2] + 1, sb[3]))
            elif pi <= 40:
                rects.append(fitz.Rect(374, 28, 558, 50))
            rects.append(fitz.Rect(324, 800, 568, 822))
            rects.append(fitz.Rect(26, 800, 100, 822))
        elif file_key in ("balaga_1", "balaga_2"):
            rects.append(fitz.Rect(50, 4, 545, 26))
            rects.append(fitz.Rect(160, 810, 568, 834))
        elif file_key == "balaga_3":
            rects.append(fitz.Rect(195, 8, 566, 33))
            rects.append(fitz.Rect(160, 811, 566, 836))
        elif file_key == "short_1":
            rects.append(fitz.Rect(60, 2, 535, 24))
            if (pi + 1) in (18, 36, 54, 56, 58, 60, 62, 64):
                rects.append(fitz.Rect(326, 30, 563, 51))
            rects.append(fitz.Rect(160, 816, 574, 838))
        elif file_key == "short_2":
            rects.append(fitz.Rect(60, 4, 535, 24))
            rects.append(fitz.Rect(160, 813, 568, 834))
        elif file_key == "short_3":
            pnum = pi + 1
            s3_f1 = {15, 29, 43, 51, 53, 55, 57, 59, 61, 63, 65, 67, 69, 71, 73, 75, 77, 79, 81, 83, 85, 87, 89}
            s3_f2 = {16, 30, 44, 52, 54, 56, 58, 60, 62, 64, 66, 68, 70, 72, 74, 76, 78, 80, 82, 84, 86, 88, 90}
            s3_ans = {91, 93, 94}
            if pnum in s3_f1:
                rects.append(fitz.Rect(465, 20, 564, 65))
            elif pnum in s3_f2:
                rects.append(fitz.Rect(34, 21, 260, 54))
            elif pnum in s3_ans:
                rects.append(fitz.Rect(40, 19, 555, 60))
            else:
                for b in page.get_text("dict")["blocks"]:
                    if b["type"] != 0:
                        continue
                    for l in b["lines"]:
                        if abs(l["dir"][1]) > 0.1 or l["bbox"][1] >= 30:
                            continue
                        ltxt = "".join(s["text"] for s in l["spans"])
                        compact = re.sub(r"\s+", "", _norm_ar(ltxt))
                        if _has_brand(ltxt) or "سلسلةالمودة" in compact or "حمديمريم" in compact:
                            lb = l["bbox"]
                            rects.append(fitz.Rect(lb[0] - 2, lb[1], lb[2] + 2, lb[3]))
            rects.append(fitz.Rect(160, 813, 572, 839))
        elif file_key == "rev_1":
            rects.append(fitz.Rect(340, 788, 566, 813))
            rects.append(fitz.Rect(28, 788, 225, 813))
        elif file_key == "rev_2":
            pass
        elif file_key == "pkg1_rev":
            rects.append(fitz.Rect(110, 814, 485, 836))
            if pi == 21:
                rects.append(fitz.Rect(80, 785, 515, 809))
        elif file_key == "pkg1_exams":
            pnum = pi + 1
            if pnum <= 41:
                if pnum % 2 == 0:
                    rects.append(fitz.Rect(406, 25, 560, 46))
                rects.append(fitz.Rect(26, 796, 210, 818))
            elif pnum == 42:
                rects.append(fitz.Rect(40, 18, 555, 63))
        elif file_key == "pkg1_100q":
            rects.append(fitz.Rect(376, 20, 566, 49))
            rects.append(fitz.Rect(18, 816, 578, 840))
        elif file_key == "pkg1_nahw":
            rects.append(fitz.Rect(130, 818, 465, 840))
            if pi == 3:
                rects.append(fitz.Rect(90, 730, 505, 753))
        elif file_key == "pkg2_rev":
            rects.append(fitz.Rect(110, 814, 485, 836))
            if pi == 21:
                rects.append(fitz.Rect(50, 34, 240, 60))
        elif file_key == "pkg2_exams":
            pnum = pi + 1
            if pnum % 2 == 0:
                rects.append(fitz.Rect(280, 14, 565, 33))
                rects.append(fitz.Rect(28, 14, 126, 33))
            else:
                rects.append(fitz.Rect(28, 14, 240, 34))
            rects.append(fitz.Rect(120, 820, 475, 841))
        elif file_key == "pkg2_nahw":
            rects.append(fitz.Rect(18, 819, 578, 840))
        elif file_key == "pkg3_exam":
            rects.append(fitz.Rect(75, 815, 520, 838))
            if pi == 3:
                rects.append(fitz.Rect(55, 659, 540, 698))
        elif file_key == "pkg3_nahw":
            rects.append(fitz.Rect(70, 2, 525, 22))

        # Span-level keyword fallback guard strictly within header/footer zones
        if file_key in ("1", "2", "3"):
            blocks = page.get_text("dict")["blocks"]
            for b in blocks:
                if b["type"] != 0:
                    continue
                for l in b["lines"]:
                    if abs(l["dir"][1]) > 0.1:
                        continue
                    ly0, ly1 = l["bbox"][1], l["bbox"][3]
                    line_txt = "".join(s["text"] for s in l["spans"])
                    is_header_or_footer = ly0 < 92 or ly1 > 760
                    is_1pdf_end_banner = file_key == "1" and pi == len(doc) - 1 and 615 < ly0 < 710
                    if not (is_header_or_footer or is_1pdf_end_banner):
                        continue
                    if not _has_brand(line_txt):
                        continue
                    has_non_brand_span = any(
                        not _span_is_brand(s["text"]) and len(_norm_ar(s["text"])) > 6
                        for s in l["spans"]
                    )
                    if has_non_brand_span:
                        for s in l["spans"]:
                            if _span_is_brand(s["text"]):
                                sb = s["bbox"]
                                rects.append(fitz.Rect(sb[0] - 2, sb[1], sb[2] + 2, sb[3]))
                    else:
                        lb = l["bbox"]
                        rects.append(fitz.Rect(lb[0] - 2, lb[1], lb[2] + 2, lb[3]))

        _apply_redactions_safe(page, rects)


def ensure_clean_file_template(file_key: str) -> Path:
    if file_key not in PDF_SOURCES:
        raise ValueError(f"Unknown file_key: {file_key}")
    src = PDF_SOURCES[file_key]
    dst = TEMPLATES_DIR / f"{file_key}_clean.pdf"
    if dst.exists() and dst.stat().st_size > 100_000:
        return dst

    doc = fitz.open(src)
    _strip_diagonal_watermarks(doc)
    if file_key == "rel_6":
        _strip_tiling_pattern_watermarks(doc)
    _redact_cover_and_inner(doc, file_key)
    doc.save(dst, deflate=True, garbage=3)
    doc.close()
    return dst


def ensure_clean_template(notebook_id: int) -> Path:
    """Backward-compatible helper for single-file notebook_id 1..3 or first file of a product."""
    first_key = PRODUCT_FILES[notebook_id][0][0]
    return ensure_clean_file_template(first_key)


def ensure_product_preview_template(notebook_id: int) -> tuple[Path, list[tuple[str, int, int, str]]]:
    """
    Build (if missing) a tiny 7-page clean preview PDF for product `notebook_id`,
    preserving each page's `(file_key, 1_based_page_num, file_total_pages, label)` metadata.
    """
    showcase = SHOWCASE_FILE_PAGES[notebook_id]
    meta: list[tuple[str, int, int, str]] = []
    totals: dict[str, int] = {}

    for fk, _, _ in showcase:
        if fk not in totals:
            clean_p = ensure_clean_file_template(fk)
            with fitz.open(clean_p) as d:
                totals[fk] = len(d)

    for fk, p_idx, label in showcase:
        t = totals[fk]
        safe_idx = min(p_idx, t - 1)
        meta.append((fk, safe_idx + 1, t, label))

    preview_tpl = TEMPLATES_DIR / f"prod_{notebook_id}_preview.pdf"
    if preview_tpl.exists() and preview_tpl.stat().st_size > 10_000:
        with fitz.open(preview_tpl) as existing:
            if len(existing) == len(meta):
                return preview_tpl, meta

    merged = fitz.open()
    opened: dict[str, fitz.Document] = {}
    try:
        for fk, orig_num, _, _ in meta:
            if fk not in opened:
                opened[fk] = fitz.open(ensure_clean_file_template(fk))
            p_idx = orig_num - 1
            merged.insert_pdf(opened[fk], from_page=p_idx, to_page=p_idx)
        merged.save(preview_tpl, deflate=True, garbage=4)
    finally:
        merged.close()
        for d in opened.values():
            d.close()

    return preview_tpl, meta


def prebuild_all_templates() -> None:
    """Pre-build all clean templates, 7-page preview templates, and static showcase JPEGs."""
    for fk in PDF_SOURCES:
        ensure_clean_file_template(fk)
    for nb_id in ALL_PRODUCT_IDS:
        ensure_product_preview_template(nb_id)
    ensure_static_previews(force=False)


_AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
_LTR_PHONE_RE = re.compile(r"(?:\+\s*)?[٠-٩]+(?:[\s\-][٠-٩]+)*")


def _html_escape(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _to_arabic_digits(text: str) -> str:
    return text.translate(_AR_DIGITS)


def _format_phone_html(phone: str) -> str:
    """Convert digits to Eastern Arabic-Indic and isolate LTR order inside RTL contexts."""
    cleaned = _to_arabic_digits(phone.strip())
    if not cleaned:
        return ""
    return f"\u202d{_html_escape(cleaned)}\u202c"


def _format_mixed_rtl_html(text: str) -> str:
    """Convert digits to Arabic-Indic while keeping multi-part numbers/phones unscrambled."""
    escaped = _html_escape(_to_arabic_digits(text.strip()))
    return _LTR_PHONE_RE.sub(lambda m: f"\u202d{m.group(0)}\u202c", escaped)


def _format_prep_label(teacher_name: str) -> str:
    t = teacher_name.strip()
    if t.startswith("إعداد"):
        return t
    return f"إعداد {t}"


def _make_watermark_png(text: str, opacity: float) -> bytes:
    clean_text = (text or settings.DEFAULT_SERIES_NAME).strip()
    temp_doc = fitz.open()
    w, h = 580, 150
    tp = temp_doc.new_page(width=w, height=h)
    css = f"""
    @font-face {{
        font-family: 'ArBold';
        src: url('{FONT_BOLD_NAME}');
    }}
    body {{
        margin: 0;
        padding: 0;
        font-family: 'ArBold', sans-serif;
        direction: rtl;
        text-align: center;
        color: #1B4332;
        display: flex;
        align-items: center;
        justify-content: center;
        height: 100%;
    }}
    .wm {{
        font-size: 22pt;
        line-height: 1.4;
        white-space: normal;
    }}
    """
    safe_html = _format_mixed_rtl_html(clean_text)
    tp.insert_htmlbox(
        fitz.Rect(10, 10, w - 10, h - 10),
        f'<div class="wm">{safe_html}</div>',
        css=css,
        archive=FONT_ARCHIVE,
    )
    pix = tp.get_pixmap(dpi=140, alpha=True)
    temp_doc.close()

    img = Image.frombytes("RGBA", (pix.width, pix.height), pix.samples)
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    rotated = img.rotate(32, expand=True, resample=Image.Resampling.BICUBIC)

    alpha_factor = max(0.04, min(0.35, float(opacity)))
    r, g, b, a = rotated.split()
    a = a.point(lambda p: int(p * alpha_factor))
    final_img = Image.merge("RGBA", (r, g, b, a))

    buf = io.BytesIO()
    final_img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _make_footer_png(
    text: str,
    color_hex: str,
    width_pt: float,
    height_pt: float,
    align: str = "center",
    font_size_pt: float = 8.8,
) -> bytes:
    """Render crisp high-DPI Arabic footer text once as a transparent PNG for instant reuse across all pages."""
    temp_doc = fitz.open()
    tp = temp_doc.new_page(width=width_pt, height=height_pt)
    css = f"""
    @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
    body {{
        margin: 0; padding: 0; direction: rtl; text-align: {align};
        font-family: 'ArBold', sans-serif; color: {color_hex};
        line-height: 1.3;
    }}
    """
    tp.insert_htmlbox(
        fitz.Rect(0, 1, width_pt, height_pt),
        f'<div style="font-size:{font_size_pt}pt;">{_format_mixed_rtl_html(text)}</div>',
        css=css,
        archive=FONT_ARCHIVE,
    )
    pix = tp.get_pixmap(dpi=220, alpha=True)
    temp_doc.close()
    return pix.tobytes("png")


def _make_preview_badge_png() -> bytes:
    """Render the preview corner badge once as a crisp PNG."""
    temp_doc = fitz.open()
    w, h = 200, 24
    tp = temp_doc.new_page(width=w, height=h)
    css = f"""
    @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
    body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
    """
    tp.insert_htmlbox(
        fitz.Rect(1, 1, w - 1, h - 1),
        '<div style="font-size:8.6pt;color:#9B2226;background:#FAF7F2;border:1px solid #9B2226;padding:2px 6px;border-radius:4px;text-align:center;">نسخة معاينة — سلسلة المودة</div>',
        css=css,
        archive=FONT_ARCHIVE,
    )
    pix = tp.get_pixmap(dpi=160, alpha=True)
    temp_doc.close()
    return pix.tobytes("png")


def _stamp_file_cover(
    page: fitz.Page,
    file_key: str,
    series_name: str,
    teacher_name: str,
    phone: str,
) -> None:
    s_esc = _html_escape(series_name)
    t_prep_esc = _html_escape(_format_prep_label(teacher_name))
    t_raw_esc = _html_escape(teacher_name.strip())
    p_esc = _format_phone_html(phone)

    base_css = f"""
    @font-face {{ font-family: 'ArDisplay'; src: url('{FONT_DISPLAY_NAME}'); }}
    @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
    @font-face {{ font-family: 'ArReg'; src: url('{FONT_REG_NAME}'); }}
    body {{
        margin: 0; padding: 0; direction: rtl; text-align: center;
        font-family: 'ArBold', sans-serif;
    }}
    """

    if file_key == "1":
        page.insert_htmlbox(
            fitz.Rect(100, 48, 495, 96),
            f'<div style="font-family:\'ArDisplay\';font-size:28pt;color:#F4D35E;line-height:1.3;">{s_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(100, 688, 495, 747),
            f'<div style="font-family:\'ArBold\';font-size:17.5pt;color:#F4D35E;line-height:1.3;">{t_prep_esc}</div>'
            f'<div style="font-family:\'ArReg\';font-size:10.5pt;color:#FFFFFF;margin-top:3px;">معلم اللغة العربية</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(175, 757, 420, 784),
            f'<div style="font-family:\'ArBold\';font-size:11.5pt;color:#0B1C30;line-height:1.45;">للتواصل والاستفسار: {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "2":
        page.insert_htmlbox(
            fitz.Rect(166, 222, 429, 277),
            f'<div style="font-family:\'ArDisplay\';font-size:28pt;color:#FFFFFF;line-height:1.35;">{s_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(118, 540, 477, 622),
            f'<div style="font-family:\'ArBold\';font-size:18.5pt;color:#0F2970;line-height:1.4;">{t_prep_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:17.5pt;color:#991B1B;margin-top:6px;line-height:1.25;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "3":
        page.insert_htmlbox(
            fitz.Rect(184, 52, 411, 105),
            f'<div style="font-family:\'ArDisplay\';font-size:26pt;color:#FFFFFF;line-height:1.35;">{s_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(88, 652, 507, 715),
            f'<div style="font-family:\'ArReg\';font-size:11pt;color:#F3D98B;line-height:1.25;">إعداد</div>'
            f'<div style="font-family:\'ArBold\';font-size:19pt;color:#FFFFFF;margin-top:3px;line-height:1.3;">{t_raw_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(174, 723, 421, 750),
            f'<div style="font-family:\'ArBold\';font-size:11.5pt;color:#FFFFFF;line-height:1.45;">للتواصل والاستفسار: {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "rel_4":
        page.insert_htmlbox(
            fitz.Rect(126, 289, 469, 307),
            f'<div style="font-family:\'ArBold\';font-size:10.2pt;color:#1E293B;line-height:1.25;">{s_esc} — المنهج الجديد المطور — الفصل الدراسي الأول ٢٠٢٦ / ٢٠٢٧</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(80, 509, 515, 584),
            f'<div style="font-family:\'ArBold\';font-size:11pt;color:#FDE68A;line-height:1.2;">إعداد وتقديم — {s_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:20pt;color:#FFFFFF;margin-top:2px;line-height:1.25;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:12pt;color:#FFFFFF;margin-top:3px;line-height:1.2;">للتواصل والاستفسار: {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "rel_5":
        page.insert_htmlbox(
            fitz.Rect(112, 429, 482, 498),
            f'<div style="font-family:\'ArDisplay\';font-size:16pt;color:#B91C1C;line-height:1.2;">{s_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:15.5pt;color:#0F294A;margin-top:2px;line-height:1.2;">{t_prep_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:12pt;color:#1D4ED8;margin-top:2px;line-height:1.2;">للتواصل: {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "rel_6":
        page.insert_htmlbox(
            fitz.Rect(192, 217, 404, 257),
            f'<div style="font-family:\'ArDisplay\';font-size:21pt;color:#FFFFFF;line-height:1.3;">{s_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(158, 551, 438, 603),
            f'<div style="font-family:\'ArBold\';font-size:16.5pt;color:#FFFFFF;line-height:1.25;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:13.5pt;color:#FDE68A;margin-top:3px;line-height:1.2;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key.startswith("rel_"):
        page.insert_htmlbox(
            fitz.Rect(70, 56, 525, 98),
            f'<div style="font-family:\'ArDisplay\';font-size:22pt;color:#FFFFFF;line-height:1.35;">{s_esc} في التربية الدينية الإسلامية</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        y_top = 708 if file_key == "rel_1" else (696 if file_key == "rel_2" else 710)
        page.insert_htmlbox(
            fitz.Rect(68, y_top, 528, y_top + 25),
            f'<div style="font-family:\'ArBold\';font-size:11.5pt;color:#14532D;line-height:1.4;">'
            f'إعداد وتنسيق: {t_raw_esc} &nbsp;&nbsp;|&nbsp;&nbsp; للتواصل: {p_esc}'
            f'</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key.startswith("q1000_") or file_key in ("exam_1", "exam_2"):
        page.insert_htmlbox(
            fitz.Rect(105, 58, 490, 114),
            f'<div style="font-family:\'ArDisplay\';font-size:28pt;color:#F4D35E;line-height:1.35;">{s_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(95, 654, 500, 722),
            f'<div style="font-family:\'ArBold\';font-size:18pt;color:#F4D35E;line-height:1.3;">{t_prep_esc}</div>'
            f'<div style="font-family:\'ArReg\';font-size:10.5pt;color:#FFFFFF;margin-top:3px;">معلم اللغة العربية</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(160, 735, 435, 761),
            f'<div style="font-family:\'ArBold\';font-size:12pt;color:#1B4332;line-height:1.35;">للتواصل والاستفسار: {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "exam_3":
        page.insert_htmlbox(
            fitz.Rect(80, 76, 515, 134),
            f'<div style="font-family:\'ArDisplay\';font-size:36pt;color:#0B3D91;line-height:1.25;">{s_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(80, 134, 515, 174),
            '<div style="font-family:\'ArBold\';font-size:22pt;color:#B91C1C;line-height:1.3;">الامتحانات الشاملة في اللغة العربية</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(172, 178, 423, 204),
            '<div style="font-family:\'ArBold\';font-size:13pt;color:#FEF08A;line-height:1.3;">« نحو الدرجة النهائية في الشهادة الإعدادية »</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(80, 686, 515, 738),
            f'<div style="font-family:\'ArBold\';font-size:24pt;color:#0B1C30;line-height:1.25;">{t_prep_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(185, 747, 410, 786),
            f'<div style="font-family:\'ArBold\';font-size:22pt;color:#B91C1C;line-height:1.3;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "4":
        page.insert_htmlbox(
            fitz.Rect(110, 268, 485, 348),
            f'<div style="font-family:\'ArDisplay\';font-size:24pt;color:#1E3A8A;line-height:1.3;">{s_esc} في اللغة العربية</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(130, 530, 465, 598),
            f'<div style="font-family:\'ArBold\';font-size:20pt;color:#1E3A8A;line-height:1.25;">{t_prep_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:18pt;color:#B91C1C;margin-top:4px;line-height:1.2;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "5":
        page.insert_htmlbox(
            fitz.Rect(95, 174, 500, 230),
            f'<div style="font-family:\'ArDisplay\';font-size:23pt;color:#047857;line-height:1.3;">{s_esc} في اللغة العربية</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(190, 386, 405, 449),
            f'<div style="font-family:\'ArBold\';font-size:17.5pt;color:#003399;line-height:1.25;">{t_prep_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:16pt;color:#B91C1C;margin-top:3px;line-height:1.2;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key in ("q110_1", "q110_2"):
        y_off = 10 if file_key == "q110_2" else 0
        page.insert_htmlbox(
            fitz.Rect(145, 545 + y_off, 450, 608 + y_off),
            f'<div style="font-family:\'ArBold\';font-size:15.5pt;color:#0F2970;line-height:1.35;">{t_prep_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:13pt;color:#991B1B;margin-top:4px;line-height:1.3;">للتواصل: {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "q110_3":
        page.insert_htmlbox(
            fitz.Rect(120, 502, 475, 562),
            f'<div style="font-family:\'ArBold\';font-size:16.5pt;color:#FFFFFF;line-height:1.35;">{t_prep_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:14pt;color:#F4D35E;margin-top:4px;line-height:1.3;">للتواصل: {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "6":
        page.insert_htmlbox(
            fitz.Rect(110, 264, 485, 342),
            f'<div style="font-family:\'ArDisplay\';font-size:36pt;color:#1E3A5F;line-height:1.25;">{s_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(175, 694, 420, 758),
            f'<div style="font-family:\'ArBold\';font-size:16.5pt;color:#FEF08A;line-height:1.3;">{t_prep_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:14pt;color:#FFFFFF;margin-top:4px;line-height:1.3;">للتواصل والحجز: {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "exam_fin_1":
        page.insert_htmlbox(
            fitz.Rect(108, 139, 487, 182),
            f'<div style="font-family:\'ArDisplay\';font-size:22pt;color:#1B3B6F;line-height:1.3;">{s_esc} في اللغة العربية</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(204, 538, 391, 603),
            f'<div style="font-family:\'ArBold\';font-size:16.5pt;color:#FEF3C7;line-height:1.25;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:14.5pt;color:#FFFFFF;margin-top:3px;line-height:1.2;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "exam_fin_2":
        page.insert_htmlbox(
            fitz.Rect(90, 198, 505, 262),
            f'<div style="font-family:\'ArDisplay\';font-size:38pt;color:#07264D;line-height:1.25;">{s_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(175, 553, 420, 615),
            f'<div style="font-family:\'ArBold\';font-size:17.5pt;color:#FFFFFF;line-height:1.25;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:14.5pt;color:#FEF08A;margin-top:3px;line-height:1.2;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "balaga_1":
        page.insert_htmlbox(
            fitz.Rect(76, 164, 519, 212),
            f'<div style="font-family:\'ArDisplay\';font-size:24pt;color:#1A3A6B;line-height:1.3;">{s_esc} في اللغة العربية</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(168, 577, 428, 644),
            f'<div style="font-family:\'ArBold\';font-size:19pt;color:#1A3A6B;line-height:1.25;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:14pt;color:#B91C1C;margin-top:4px;line-height:1.2;">للتواصل: {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "balaga_2":
        page.insert_htmlbox(
            fitz.Rect(82, 174, 514, 224),
            f'<div style="font-family:\'ArDisplay\';font-size:26pt;color:#1A3A6B;line-height:1.3;">{s_esc} في اللغة العربية</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(168, 574, 428, 641),
            f'<div style="font-family:\'ArBold\';font-size:19pt;color:#1A3A6B;line-height:1.25;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:14pt;color:#B91C1C;margin-top:4px;line-height:1.2;">للتواصل: {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "balaga_3":
        page.insert_htmlbox(
            fitz.Rect(158, 204, 437, 238),
            f'<div style="font-family:\'ArDisplay\';font-size:17pt;color:#FFFFFF;line-height:1.3;">{s_esc} في اللغة العربية</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(112, 571, 484, 639),
            f'<div style="font-family:\'ArBold\';font-size:18pt;color:#FEF08A;line-height:1.25;">{t_prep_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:13pt;color:#FFFFFF;margin-top:4px;line-height:1.2;">للتواصل والطلب: {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "short_1":
        page.insert_htmlbox(
            fitz.Rect(145, 118, 450, 153),
            f'<div style="font-family:\'ArDisplay\';font-size:18pt;color:#FFFFFF;line-height:1.3;">{s_esc} في اللغة العربية</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(184, 412, 411, 476),
            f'<div style="font-family:\'ArBold\';font-size:19pt;color:#FEF08A;line-height:1.25;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:15pt;color:#FFFFFF;margin-top:4px;line-height:1.2;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "short_2":
        page.insert_htmlbox(
            fitz.Rect(110, 217, 485, 253),
            f'<div style="font-family:\'ArDisplay\';font-size:21pt;color:#047857;line-height:1.3;">{s_esc} في اللغة العربية</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(110, 569, 485, 632),
            f'<div style="font-family:\'ArBold\';font-size:20pt;color:#111827;line-height:1.25;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:15.5pt;color:#1E3A8A;margin-top:4px;line-height:1.2;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "short_3":
        page.insert_htmlbox(
            fitz.Rect(110, 217, 485, 252),
            f'<div style="font-family:\'ArDisplay\';font-size:20pt;color:#047857;line-height:1.3;">{s_esc} في اللغة العربية</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(110, 520, 485, 578),
            f'<div style="font-family:\'ArBold\';font-size:19pt;color:#0D3B66;line-height:1.25;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:15pt;color:#B91C1C;margin-top:3px;line-height:1.2;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "rev_1":
        s_clean = series_name.strip()
        s_fs = 25 if len(s_clean) <= 16 else (21 if len(s_clean) <= 24 else 18)
        page.insert_htmlbox(
            fitz.Rect(160, 141, 435, 184),
            f'<div style="font-family:\'ArDisplay\';font-size:{s_fs}pt;color:#FFFFFF;line-height:1.25;">{s_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        t_clean = teacher_name.strip()
        t_fs = 19 if len(t_clean) <= 22 else 16
        page.insert_htmlbox(
            fitz.Rect(125, 646, 470, 712),
            f'<div style="font-family:\'ArBold\';font-size:{t_fs}pt;color:#FEF08A;line-height:1.28;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:15pt;color:#FFFFFF;margin-top:4px;line-height:1.2;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "rev_2":
        s_clean = series_name.strip()
        top_title = s_clean if "اللغة العربية" in s_clean else f"{s_clean} في اللغة العربية"
        top_fs = 19 if len(top_title) <= 30 else (16.5 if len(top_title) <= 40 else 14.5)
        page.insert_htmlbox(
            fitz.Rect(120, 198, 475, 234),
            f'<div style="font-family:\'ArDisplay\';font-size:{top_fs}pt;color:#FEF3C7;line-height:1.25;">{_html_escape(top_title)}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        rtl_side_css = base_css + " body { text-align: left; }"
        page.insert_htmlbox(
            fitz.Rect(235, 628, 504, 656),
            f'<div style="font-family:\'ArBold\';font-size:15.5pt;color:#FEF3C7;line-height:1.2;text-align:left;">{t_raw_esc}</div>',
            css=rtl_side_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(92, 629, 210, 656),
            f'<div style="font-family:\'ArBold\';font-size:14.5pt;color:#FFFFFF;line-height:1.2;text-align:center;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "pkg1_rev":
        s_clean = series_name.strip()
        top_title = s_clean if "اللغة العربية" in s_clean else f"{s_clean} في اللغة العربية"
        top_fs = 21 if len(top_title) <= 28 else 18
        page.insert_htmlbox(
            fitz.Rect(105, 221, 490, 266),
            f'<div style="font-family:\'ArDisplay\';font-size:{top_fs}pt;color:#991B1B;line-height:1.25;">{_html_escape(top_title)}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(175, 569, 420, 624),
            f'<div style="font-family:\'ArBold\';font-size:17pt;color:#16305C;line-height:1.25;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:13pt;color:#991B1B;margin-top:3px;line-height:1.2;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "pkg1_exams":
        s_clean = series_name.strip()
        top_title = s_clean if "اللغة العربية" in s_clean else f"{s_clean} في اللغة العربية"
        top_fs = 22 if len(top_title) <= 28 else 18
        page.insert_htmlbox(
            fitz.Rect(110, 141, 485, 182),
            f'<div style="font-family:\'ArDisplay\';font-size:{top_fs}pt;color:#1B3B6F;line-height:1.25;">{_html_escape(top_title)}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(205, 541, 390, 600),
            f'<div style="font-family:\'ArBold\';font-size:18pt;color:#FEF3C7;line-height:1.25;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:14.5pt;color:#FFFFFF;margin-top:4px;line-height:1.2;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "pkg1_100q":
        s_clean = series_name.strip()
        top_title = s_clean if "اللغة العربية" in s_clean else f"{s_clean} في اللغة العربية"
        page.insert_htmlbox(
            fitz.Rect(408, 22, 565, 68),
            f'<div style="font-family:\'ArBold\';font-size:9.6pt;color:#1E3A8A;line-height:1.22;text-align:center;">{_html_escape(top_title)}</div>'
            f'<div style="font-family:\'ArBold\';font-size:7.8pt;color:#B91C1C;margin-top:2px;line-height:1.2;text-align:center;">{t_raw_esc} — {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(140, 819, 574, 839),
            f'<div style="font-family:\'ArBold\';font-size:8.8pt;color:#1E3A8A;text-align:left;line-height:1.2;">{_html_escape(top_title)} — {t_raw_esc} — {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(22, 819, 130, 839),
            f'<div style="font-family:\'ArBold\';font-size:8.8pt;color:#1E3A8A;text-align:right;line-height:1.2;">صفحة ١ من ٤</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "pkg1_nahw":
        s_clean = series_name.strip()
        top_title = s_clean if "اللغة العربية" in s_clean else f"{s_clean} في اللغة العربية"
        page.insert_htmlbox(
            fitz.Rect(300, 18, 570, 35),
            f'<div style="font-family:\'ArBold\';font-size:8.8pt;color:#0F2C59;text-align:left;line-height:1.2;">{_html_escape(top_title)}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(26, 18, 290, 35),
            f'<div style="font-family:\'ArBold\';font-size:8.8pt;color:#0F2C59;text-align:right;line-height:1.2;">{t_raw_esc} | {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(80, 33, 515, 55),
            f'<div style="font-family:\'ArBold\';font-size:13pt;color:#B91C1C;text-align:center;line-height:1.2;">المراجعة الشاملة في النحو من كتاب الوزارة (١٥٠ سؤالاً)</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(80, 821, 515, 840),
            f'<div style="font-family:\'ArBold\';font-size:8.8pt;color:#0F2C59;text-align:center;line-height:1.2;">{_html_escape(top_title)} — {t_raw_esc} ({p_esc}) — صفحة ١ من ٤</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "pkg2_rev":
        s_clean = series_name.strip()
        top_title = s_clean if "اللغة العربية" in s_clean else f"{s_clean} في اللغة العربية"
        top_fs = 21 if len(top_title) <= 28 else 18
        page.insert_htmlbox(
            fitz.Rect(105, 174, 490, 212),
            f'<div style="font-family:\'ArDisplay\';font-size:{top_fs}pt;color:#991B1B;line-height:1.22;">{_html_escape(top_title)}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(175, 613, 420, 667),
            f'<div style="font-family:\'ArBold\';font-size:17pt;color:#16305C;line-height:1.25;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:13pt;color:#991B1B;margin-top:3px;line-height:1.2;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "pkg2_exams":
        s_clean = series_name.strip()
        top_title = s_clean if "اللغة العربية" in s_clean else f"{s_clean} في اللغة العربية"
        top_fs = 23 if len(top_title) <= 28 else 19
        page.insert_htmlbox(
            fitz.Rect(115, 240, 480, 398),
            f'<div style="font-family:\'ArDisplay\';font-size:{top_fs}pt;color:#1E3A8A;line-height:1.3;">{_html_escape(top_title)}</div>'
            f'<div style="font-family:\'ArBold\';font-size:20pt;color:#B91C1C;margin-top:10px;line-height:1.25;">نماذج نصف العام الشاملة</div>'
            f'<div style="font-family:\'ArBold\';font-size:15pt;color:#B91C1C;margin-top:6px;line-height:1.28;">(٢٠ اختبارًا بالمواصفات الكاملة ٦٠ ÷ ٢ = ٣٠)</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(215, 543, 380, 604),
            f'<div style="font-family:\'ArBold\';font-size:19pt;color:#0F172A;line-height:1.25;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:16pt;color:#1D4ED8;margin-top:3px;line-height:1.2;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "pkg2_nahw":
        s_clean = series_name.strip()
        top_title = s_clean if "اللغة العربية" in s_clean else f"{s_clean} في اللغة العربية"
        page.insert_htmlbox(
            fitz.Rect(422, 24, 570, 56),
            f'<div style="font-family:\'ArBold\';font-size:9.0pt;color:#0F296B;line-height:1.22;text-align:center;">{_html_escape(top_title)}</div>'
            f'<div style="font-family:\'ArBold\';font-size:7.6pt;color:#991B1B;margin-top:1px;line-height:1.2;text-align:center;">{t_raw_esc} | {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(140, 822, 574, 840),
            f'<div style="font-family:\'ArBold\';font-size:8.6pt;color:#991B1B;text-align:left;line-height:1.2;">{_html_escape(top_title)} — {t_raw_esc} | {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(22, 822, 130, 840),
            f'<div style="font-family:\'ArBold\';font-size:8.6pt;color:#0F296B;text-align:right;line-height:1.2;">صفحة ١ من ٤</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "pkg3_exam":
        s_clean = series_name.strip()
        top_title = s_clean if "اللغة العربية" in s_clean else f"{s_clean} في اللغة العربية"
        page.insert_htmlbox(
            fitz.Rect(318, 48, 550, 82),
            f'<div style="font-family:\'ArBold\';font-size:9.4pt;color:#1E3A8A;text-align:left;line-height:1.3;">{_html_escape(top_title)}</div>'
            f'<div style="font-family:\'ArBold\';font-size:8.6pt;color:#1E3A8A;text-align:left;line-height:1.25;">الصف الثالث الإعدادي — الفصل الدراسي الأول</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(42, 48, 145, 83),
            f'<div style="font-family:\'ArBold\';font-size:8.8pt;color:#B91C1C;text-align:center;line-height:1.25;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:8.6pt;color:#B91C1C;text-align:center;line-height:1.2;">ت: {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(65, 818, 530, 837),
            f'<div style="font-family:\'ArBold\';font-size:8.8pt;color:#1E3A8A;text-align:center;line-height:1.2;">{_html_escape(top_title)} — {t_raw_esc} ({p_esc}) | صفحة ١ من ٤</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "pkg3_nahw":
        s_clean = series_name.strip()
        top_title = s_clean if "اللغة العربية" in s_clean else f"{s_clean} في اللغة العربية"
        page.insert_htmlbox(
            fitz.Rect(422, 40, 542, 72),
            f'<div style="font-family:\'ArBold\';font-size:8.6pt;color:#1E3A8A;text-align:center;line-height:1.25;">{_html_escape(top_title)}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(58, 40, 165, 72),
            f'<div style="font-family:\'ArBold\';font-size:8.4pt;color:#1E3A8A;text-align:center;line-height:1.22;">{t_raw_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:8.2pt;color:#1E3A8A;text-align:center;line-height:1.2;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )


def _stamp_file_inner(
    page: fitz.Page,
    file_key: str,
    page_num: int,
    total_pages: int,
    series_name: str,
    teacher_name: str,
    phone: str,
    wm_img: tuple[bytes, int | None],
    footer_img: tuple[bytes, int | None],
    badge_img: tuple[bytes, int | None] | None = None,
    header_img: tuple[bytes, int | None] | None = None,
) -> tuple[int | None, int | None, int | None, int | None]:
    """Stamp watermark, footer, optional header, and preview badge reusing shared PDF image XRefs."""
    s_esc = _html_escape(series_name)
    t_esc = _html_escape(teacher_name.strip())
    t_prep_esc = _html_escape(_format_prep_label(teacher_name))
    p_esc = _format_phone_html(phone)

    wm_bytes, wm_xref = wm_img
    footer_bytes, footer_xref = footer_img

    pw, ph = page.rect.width, page.rect.height
    if not (file_key == "1" and page_num == 2):
        wm_rect = fitz.Rect(pw * 0.14, ph * 0.25, pw * 0.86, ph * 0.72)
        if wm_xref:
            page.insert_image(wm_rect, xref=wm_xref, overlay=True, keep_proportion=True)
        else:
            wm_xref = page.insert_image(wm_rect, stream=wm_bytes, overlay=True, keep_proportion=True)

    if file_key == "1" and page_num == 2:
        css = f"""
        @font-face {{ font-family: 'ArDisplay'; src: url('{FONT_DISPLAY_NAME}'); }}
        @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
        @font-face {{ font-family: 'ArReg'; src: url('{FONT_REG_NAME}'); }}
        body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArReg', sans-serif; }}
        """
        page.insert_htmlbox(
            fitz.Rect(195, 554, 400, 578),
            f'<div style="font-family:\'ArBold\';font-size:10.5pt;color:#F6D57A;text-align:center;line-height:1.15;">إلى طلاب {s_esc}...</div>',
            css=css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(360, 768, 558, 810),
            f'<div style="font-family:\'ArBold\';font-size:11pt;color:#F6D57A;text-align:right;line-height:1.3;">{t_esc}</div>'
            f'<div style="font-size:8.8pt;color:#D9E6F7;text-align:right;">معلم اللغة العربية</div>',
            css=css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(202, 776, 366, 805),
            f'<div style="font-family:\'ArDisplay\';font-size:12pt;color:#FFFFFF;text-align:center;line-height:1.35;">{s_esc}</div>',
            css=css,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(38, 767, 155, 808),
            f'<div style="font-size:8.5pt;color:#D9E6F7;text-align:left;line-height:1.25;">للتواصل والاستفسار</div>'
            f'<div style="font-family:\'ArBold\';font-size:10.5pt;color:#FFFFFF;text-align:left;">{p_esc}</div>',
            css=css,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "2":
        f_rect = fitz.Rect(16, 815, 344, 836)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key == "rel_4":
        pi = page_num - 1
        css_r4 = f"""
        @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
        body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
        """
        if pi == 1:
            page.insert_htmlbox(
                fitz.Rect(34, 71, 560, 89),
                f'<div style="font-size:8.6pt;color:#FFFFFF;text-align:center;line-height:1.25;">'
                f'{s_esc} — {t_prep_esc} ({p_esc}) | ٢١ درساً (شرح س وج + ٥٤ سؤالاً لكل درس) | ٢٠ اختباراً + الإجابة النموذجية الكاملة'
                f'</div>',
                css=css_r4,
                archive=FONT_ARCHIVE,
            )
        elif pi in (23, 24, 25, 26, 27, 49, 50, 51, 52, 53, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84):
            if 23 <= pi <= 27:
                unit_label = "الوحدة الأولى: الدين والكرم"
            elif 49 <= pi <= 53:
                unit_label = "الوحدة الثانية: الأخوة في الدين"
            elif 75 <= pi <= 79:
                unit_label = "الوحدة الثالثة: الدين وقبول الآخر"
            else:
                unit_label = "اختبار شامل على الوحدات الثلاث"
            page.insert_htmlbox(
                fitz.Rect(42, 70, 553, 86),
                f'<div style="font-size:9.2pt;color:#FFFFFF;text-align:center;line-height:1.25;">'
                f'{unit_label} | {s_esc} — {t_esc} | {p_esc}'
                f'</div>',
                css=css_r4,
                archive=FONT_ARCHIVE,
            )
        elif pi == 85:
            page.insert_htmlbox(
                fitz.Rect(42, 33, 552, 83),
                f'<div style="text-align:center;line-height:1.4;">'
                f'<div style="font-size:12.5pt;color:#FFFFFF;">الإجابة النموذجية الكاملة للمذكرة — نسخة مدمجة مختصرة</div>'
                f'<div style="font-size:8.8pt;color:#FEF08A;margin-top:2px;">تشمل جميع إجابات الدروس الـ ٢١ وجميع الاختبارات الـ ٢٠ — {s_esc} — {t_prep_esc} ({p_esc})</div>'
                f'</div>',
                css=css_r4,
                archive=FONT_ARCHIVE,
            )
        f_rect = fitz.Rect(188, 818, 568, 836)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key == "rel_5":
        if header_img is not None:
            hdr_bytes, hdr_xref = header_img
            h_rect = fitz.Rect(312, 6, 567, 26)
            if hdr_xref:
                page.insert_image(h_rect, xref=hdr_xref, overlay=True, keep_proportion=True)
            else:
                hdr_xref = page.insert_image(h_rect, stream=hdr_bytes, overlay=True, keep_proportion=True)
            header_img = (hdr_bytes, hdr_xref)
    elif file_key == "rel_6":
        pi = page_num - 1
        css_r6 = f"""
        @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
        body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
        """
        if header_img is not None:
            hdr_bytes, hdr_xref = header_img
            h_rect = fitz.Rect(34, 4, 560, 23)
            if hdr_xref:
                page.insert_image(h_rect, xref=hdr_xref, overlay=True, keep_proportion=True)
            else:
                hdr_xref = page.insert_image(h_rect, stream=hdr_bytes, overlay=True, keep_proportion=True)
            header_img = (hdr_bytes, hdr_xref)
        if pi == 1:
            page.insert_htmlbox(
                fitz.Rect(42, 36, 553, 75),
                f'<div style="text-align:center;line-height:1.3;">'
                f'<div style="font-size:9.8pt;color:#FDE68A;">{s_esc} في التربية الدينية الإسلامية — الصف السادس الابتدائي</div>'
                f'<div style="font-size:13.5pt;color:#FFFFFF;margin-top:1px;">فهرس المذكرة ومواصفات الورقة الامتحانية (٢٠٢٦ / ٢٠٢٧م)</div>'
                f'</div>',
                css=css_r6,
                archive=FONT_ARCHIVE,
            )
        elif pi in (16, 32, 46, 48, 50, 52, 54, 56):
            page.insert_htmlbox(
                fitz.Rect(345, 36, 550, 54),
                f'<div style="font-size:9.0pt;color:#FFFFFF;text-align:left;line-height:1.25;">{s_esc} — التربية الدينية الإسلامية</div>',
                css=css_r6,
                archive=FONT_ARCHIVE,
            )
        elif pi in (58, 59, 60, 61, 62, 63):
            page.insert_htmlbox(
                fitz.Rect(44, 36, 210, 54),
                f'<div style="font-size:8.6pt;color:#FFFFFF;text-align:right;line-height:1.25;">{s_esc} • {t_esc}</div>',
                css=css_r6,
                archive=FONT_ARCHIVE,
            )
        if pi in (17, 33, 47, 49, 51, 53, 55, 57):
            page.insert_htmlbox(
                fitz.Rect(80, 696, 515, 714),
                f'<div style="font-size:8.8pt;color:#1E3A8A;text-align:center;line-height:1.25;">{s_esc} في التربية الدينية الإسلامية • {t_esc} • {p_esc}</div>',
                css=css_r6,
                archive=FONT_ARCHIVE,
            )
        elif pi == 63:
            page.insert_htmlbox(
                fitz.Rect(45, 709, 550, 728),
                f'<div style="font-size:9.2pt;color:#1E3A8A;text-align:center;line-height:1.25;">تم بحمد الله تعالى — {s_esc} في التربية الدينية الإسلامية • {t_esc} • {p_esc}</div>',
                css=css_r6,
                archive=FONT_ARCHIVE,
            )
        f_rect = fitz.Rect(188, 818, 567, 836)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key.startswith("rel_"):
        if page_num == 49 or page_num == total_pages:
            css_rel = f"""
            @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
            body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
            """
            if page_num == 49:
                grade_short = {"rel_1": "الصف الأول الإعدادي", "rel_2": "الصف الثاني الإعدادي", "rel_3": "الصف الثالث الإعدادي"}[file_key]
                page.insert_htmlbox(
                    fitz.Rect(160, 44, 546, 61),
                    f'<div style="font-size:10pt;color:#E2E8F0;text-align:right;line-height:1.2;">{s_esc} — التربية الدينية الإسلامية ({grade_short})</div>',
                    css=css_rel,
                    archive=FONT_ARCHIVE,
                )
            elif page_num == total_pages:
                y_start = {"rel_1": 572.5, "rel_2": 655.0, "rel_3": 670.8}[file_key]
                page.insert_htmlbox(
                    fitz.Rect(50, y_start, 545, y_start + 52),
                    f'<div style="text-align:center;line-height:1.55;">'
                    f'<div style="font-size:10pt;color:#1F1C18;">شاملة أسئلة الشواهد والتدريبات المنهجية + ٥ امتحانات شاملة بإجاباتها النموذجية</div>'
                    f'<div style="font-size:10.5pt;color:#14532D;">{s_esc} &nbsp;—&nbsp; {t_prep_esc} &nbsp;—&nbsp; ت: {p_esc}</div>'
                    f'</div>',
                    css=css_rel,
                    archive=FONT_ARCHIVE,
                )
        f_rect = fitz.Rect(138, 797, 560, 819)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key.startswith("q1000_"):
        css_hdr = f"""
        @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
        body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
        """
        page.insert_htmlbox(
            fitz.Rect(402, 13, 570, 30),
            f'<div style="font-size:9pt;color:#15365C;text-align:right;line-height:1.25;">{s_esc}</div>',
            css=css_hdr,
            archive=FONT_ARCHIVE,
        )
        f_rect = fitz.Rect(110, 809, 568, 829)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)

        page.insert_text(
            fitz.Point(28, 823),
            f"{page_num} / {total_pages}",
            fontname="helv",
            fontsize=8.8,
            color=(0.106, 0.263, 0.196),
        )
    elif file_key in ("q110_1", "q110_2"):
        f_rect = fitz.Rect(140, 811, 564, 832)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key == "4":
        if page_num == 91:
            css_4 = f"""
            @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
            body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
            """
            page.insert_htmlbox(
                fitz.Rect(50, 26, 545, 62),
                f'<div style="font-size:10.5pt;color:#1E3A8A;text-align:center;line-height:1.3;">نموذج الإجابة الشامل المختصر — {s_esc} ({t_esc} — {p_esc})</div>',
                css=css_4,
                archive=FONT_ARCHIVE,
            )
        f_rect = fitz.Rect(114, 818, 572, 838)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key == "5":
        if page_num in (88, 92):
            css_5 = f"""
            @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
            body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
            """
            if page_num == 88:
                page.insert_htmlbox(
                    fitz.Rect(340, 22, 560, 42),
                    f'<div style="font-size:9pt;color:#FFFFFF;text-align:right;line-height:1.25;">{t_esc} — {p_esc}</div>',
                    css=css_5,
                    archive=FONT_ARCHIVE,
                )
            else:
                page.insert_htmlbox(
                    fitz.Rect(36, 21, 215, 40),
                    f'<div style="font-size:8.5pt;color:#FFFFFF;text-align:left;line-height:1.25;">{t_esc} — {p_esc}</div>',
                    css=css_5,
                    archive=FONT_ARCHIVE,
                )
        f_rect = fitz.Rect(110, 816, 555, 836)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
        page.insert_text(
            fitz.Point(42, 829),
            f"{page_num} / {total_pages}",
            fontname="helv",
            fontsize=9.0,
            color=(0.016, 0.471, 0.341),
        )
    elif file_key == "6":
        if page_num == 2:
            css_ybox = f"""
            @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
            body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
            """
            page.insert_htmlbox(
                fitz.Rect(397, 720, 552, 736),
                '<div style="font-size:9.8pt;color:#1E293B;text-align:right;line-height:1.25;">مميزات المذكرة المطورة</div>',
                css=css_ybox,
                archive=FONT_ARCHIVE,
            )
        elif page_num == total_pages:
            css_end = f"""
            @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
            body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
            """
            page.insert_htmlbox(
                fitz.Rect(42, 471, 553, 528),
                f'<div style="text-align:center;line-height:1.45;">'
                f'<div style="font-size:10.5pt;color:#FEF08A;">✦ تم بحمد الله وتوفيقه إعداد «{s_esc} في اللغة العربية» للصف السادس الابتدائي (الترم الأول ٢٠٢٦ / ٢٠٢٧) ✦</div>'
                f'<div style="font-size:10pt;color:#FFFFFF;margin-top:3px;">مع أطيب التمنيات بالتفوق والنجاح الباهر — {t_esc} &nbsp;•&nbsp; ت: {p_esc}</div>'
                f'</div>',
                css=css_end,
                archive=FONT_ARCHIVE,
            )
        if header_img is not None:
            hdr_bytes, hdr_xref = header_img
            h_rect = fitz.Rect(300, 31, 560, 49)
            if hdr_xref:
                page.insert_image(h_rect, xref=hdr_xref, overlay=True, keep_proportion=True)
            else:
                hdr_xref = page.insert_image(h_rect, stream=hdr_bytes, overlay=True, keep_proportion=True)
            header_img = (hdr_bytes, hdr_xref)
        f_rect = fitz.Rect(34, 796, 562, 816)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key in ("exam_1", "exam_2"):
        pi = page_num - 1
        css_ex = f"""
        @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
        body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
        """
        if (pi % 2 == 1 and pi <= 40) or pi >= 41:
            page.insert_htmlbox(
                fitz.Rect(481, 32, 554, 52),
                f'<div style="font-size:8.2pt;color:#FFFFFF;text-align:center;line-height:1.25;">{s_esc}</div>',
                css=css_ex,
                archive=FONT_ARCHIVE,
            )
            page.insert_htmlbox(
                fitz.Rect(45, 32, 120, 52),
                f'<div style="font-size:7.6pt;color:#111827;text-align:center;line-height:1.2;">{t_esc}</div>',
                css=css_ex,
                archive=FONT_ARCHIVE,
            )
        else:
            page.insert_htmlbox(
                fitz.Rect(32, 24, 290, 41),
                f'<div style="font-size:8.8pt;color:#1E3A5F;text-align:left;line-height:1.25;">{t_esc} &nbsp;—&nbsp; {s_esc}</div>',
                css=css_ex,
                archive=FONT_ARCHIVE,
            )
        f_rect = fitz.Rect(110, 816, 555, 836)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
        page.insert_text(
            fitz.Point(42, 829),
            f"{page_num} / {total_pages}",
            fontname="helv",
            fontsize=9.2,
            color=(0.106, 0.263, 0.196),
        )
    elif file_key == "exam_3":
        pi = page_num - 1
        css_e3 = f"""
        @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
        body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
        """
        if page_num == 2:
            page.insert_htmlbox(
                fitz.Rect(90, 34, 505, 62),
                f'<div style="font-size:16pt;color:#FFFFFF;text-align:center;line-height:1.25;">الفهرس العام — {s_esc} في اللغة العربية</div>',
                css=css_e3,
                archive=FONT_ARCHIVE,
            )
            page.insert_htmlbox(
                fitz.Rect(70, 61, 525, 82),
                f'<div style="font-size:9.8pt;color:#FEF08A;text-align:center;line-height:1.3;">الصف الثالث الإعدادي (الترم الأول ٢٠٢٦ / ٢٠٢٧م) — {t_esc} &nbsp;|&nbsp; {p_esc}</div>',
                css=css_e3,
                archive=FONT_ARCHIVE,
            )
        elif pi % 2 == 0 and pi < 58:
            if header_img is not None:
                hdr_bytes, hdr_xref = header_img
                h_rect = fitz.Rect(329, 36, 554, 55)
                if hdr_xref:
                    page.insert_image(h_rect, xref=hdr_xref, overlay=True, keep_proportion=True)
                else:
                    hdr_xref = page.insert_image(h_rect, stream=hdr_bytes, overlay=True, keep_proportion=True)
                header_img = (hdr_bytes, hdr_xref)
        elif pi >= 58:
            page.insert_htmlbox(
                fitz.Rect(38, 29, 310, 49),
                f'<div style="font-size:8.2pt;color:#FEF08A;text-align:left;line-height:1.3;">{s_esc} — {t_esc} &nbsp;|&nbsp; {p_esc}</div>',
                css=css_e3,
                archive=FONT_ARCHIVE,
            )
        else:
            page.insert_htmlbox(
                fitz.Rect(38, 32, 266, 51),
                f'<div style="font-size:8.0pt;color:#FEF08A;text-align:left;line-height:1.3;">{s_esc} — {t_esc} &nbsp;|&nbsp; {p_esc}</div>',
                css=css_e3,
                archive=FONT_ARCHIVE,
            )

        f_rect = fitz.Rect(340, 794, 562, 814)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key == "exam_fin_1":
        pi = page_num - 1
        if pi <= 39 and pi % 2 == 1 and header_img is not None:
            hdr_bytes, hdr_xref = header_img
            h_rect = fitz.Rect(408, 27, 558, 46)
            if hdr_xref:
                page.insert_image(h_rect, xref=hdr_xref, overlay=True, keep_proportion=True)
            else:
                hdr_xref = page.insert_image(h_rect, stream=hdr_bytes, overlay=True, keep_proportion=True)
            header_img = (hdr_bytes, hdr_xref)
        if pi == 41:
            css_ef1 = f"""
            @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
            body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
            """
            page.insert_htmlbox(
                fitz.Rect(34, 21, 561, 61),
                f'<div style="text-align:center;line-height:1.35;">'
                f'<div style="font-size:13.8pt;color:#FEF3C7;">نموذج الإجابة النموذجي الشامل (دقيق بنسبة ١٠٠٪)</div>'
                f'<div style="font-size:9.2pt;color:#FFFFFF;margin-top:1px;">إجابات الـ ٢٠ اختبارًا النهائيًا — الصف الأول الإعدادي — الفصل الدراسي الأول ٢٠٢٦ / ٢٠٢٧م — {s_esc} ({t_esc})</div>'
                f'</div>',
                css=css_ef1,
                archive=FONT_ARCHIVE,
            )
        f_rect = fitz.Rect(29, 799, 225, 818) if pi <= 40 else fitz.Rect(30, 804, 226, 823)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key == "exam_fin_2":
        pi = page_num - 1
        if pi <= 40 and header_img is not None:
            hdr_bytes, hdr_xref = header_img
            h_rect = fitz.Rect(402, 30, 556, 49) if (pi % 2 == 1) else fitz.Rect(398, 29, 556, 48)
            if hdr_xref:
                page.insert_image(h_rect, xref=hdr_xref, overlay=True, keep_proportion=True)
            else:
                hdr_xref = page.insert_image(h_rect, stream=hdr_bytes, overlay=True, keep_proportion=True)
            header_img = (hdr_bytes, hdr_xref)
        f_rect = fitz.Rect(30, 802, 565, 822)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key in ("balaga_1", "balaga_2"):
        if header_img is not None:
            hdr_bytes, hdr_xref = header_img
            h_rect = fitz.Rect(50, 6, 545, 26)
            if hdr_xref:
                page.insert_image(h_rect, xref=hdr_xref, overlay=True, keep_proportion=True)
            else:
                hdr_xref = page.insert_image(h_rect, stream=hdr_bytes, overlay=True, keep_proportion=True)
            header_img = (hdr_bytes, hdr_xref)
        f_rect = fitz.Rect(182, 812, 562, 832)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key == "balaga_3":
        if header_img is not None:
            hdr_bytes, hdr_xref = header_img
            h_rect = fitz.Rect(198, 9, 563, 29)
            if hdr_xref:
                page.insert_image(h_rect, xref=hdr_xref, overlay=True, keep_proportion=True)
            else:
                hdr_xref = page.insert_image(h_rect, stream=hdr_bytes, overlay=True, keep_proportion=True)
            header_img = (hdr_bytes, hdr_xref)
        f_rect = fitz.Rect(183, 813, 563, 833)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key == "short_1":
        pi = page_num - 1
        if header_img is not None:
            hdr_bytes, hdr_xref = header_img
            h_rect = fitz.Rect(60, 4, 535, 24)
            if hdr_xref:
                page.insert_image(h_rect, xref=hdr_xref, overlay=True, keep_proportion=True)
            else:
                hdr_xref = page.insert_image(h_rect, stream=hdr_bytes, overlay=True, keep_proportion=True)
            header_img = (hdr_bytes, hdr_xref)
        if (pi + 1) in (18, 36, 54, 56, 58, 60, 62, 64):
            css_s1 = f"""
            @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
            body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
            """
            page.insert_htmlbox(
                fitz.Rect(326, 32, 561, 50),
                f'<div style="font-size:8.6pt;color:#0F2C59;text-align:left;line-height:1.25;">{s_esc} — {t_esc}</div>',
                css=css_s1,
                archive=FONT_ARCHIVE,
            )
        f_rect = fitz.Rect(185, 818, 569, 836)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key == "short_2":
        if header_img is not None:
            hdr_bytes, hdr_xref = header_img
            h_rect = fitz.Rect(60, 5, 535, 24)
            if hdr_xref:
                page.insert_image(h_rect, xref=hdr_xref, overlay=True, keep_proportion=True)
            else:
                hdr_xref = page.insert_image(h_rect, stream=hdr_bytes, overlay=True, keep_proportion=True)
            header_img = (hdr_bytes, hdr_xref)
        f_rect = fitz.Rect(185, 814, 564, 832)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key == "short_3":
        pnum = page_num
        s3_f1 = {15, 29, 43, 51, 53, 55, 57, 59, 61, 63, 65, 67, 69, 71, 73, 75, 77, 79, 81, 83, 85, 87, 89}
        s3_f2 = {16, 30, 44, 52, 54, 56, 58, 60, 62, 64, 66, 68, 70, 72, 74, 76, 78, 80, 82, 84, 86, 88, 90}
        s3_ans = {91, 93, 94}
        css_s3 = f"""
        @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
        body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
        """
        if pnum in s3_f1:
            page.insert_htmlbox(
                fitz.Rect(465, 23, 562, 64),
                f'<div style="text-align:center;line-height:1.22;">'
                f'<div style="font-size:8.5pt;color:#FFFFFF;">{s_esc}</div>'
                f'<div style="font-size:7.6pt;color:#FDE68A;">{t_esc}</div>'
                f'<div style="font-size:7.6pt;color:#FEF08A;">{p_esc}</div>'
                f'</div>',
                css=css_s3,
                archive=FONT_ARCHIVE,
            )
        elif pnum in s3_f2:
            page.insert_htmlbox(
                fitz.Rect(34, 24, 256, 52),
                f'<div style="text-align:center;line-height:1.25;">'
                f'<div style="font-size:8.0pt;color:#FFFFFF;">{s_esc} • {t_esc}</div>'
                f'<div style="font-size:7.8pt;color:#FEF08A;">ت: {p_esc}</div>'
                f'</div>',
                css=css_s3,
                archive=FONT_ARCHIVE,
            )
        elif pnum in s3_ans:
            ans_titles = {
                91: "ملحق الإجابات النموذجية — أولاً: أسئلة الدروس والقواعد النحوية",
                93: "ثانياً: نماذج الإجابة المضغوطة لامتحانات الوحدات والنماذج الاسترشادية",
                94: "ثالثاً: ملحق نماذج الإجابة الاسترشادية والاختبارات الشاملة",
            }
            page.insert_htmlbox(
                fitz.Rect(40, 21, 555, 59),
                f'<div style="text-align:center;line-height:1.3;">'
                f'<div style="font-size:11.8pt;color:#FEF08A;">{ans_titles[pnum]}</div>'
                f'<div style="font-size:8.6pt;color:#FFFFFF;margin-top:2px;">{s_esc} في اللغة العربية — {t_esc} ({p_esc}) — الشهادة الإعدادية ٢٠٢٦ / ٢٠٢٧م</div>'
                f'</div>',
                css=css_s3,
                archive=FONT_ARCHIVE,
            )
        elif pnum not in (92, 95, 96, 97, 98) and header_img is not None:
            hdr_bytes, hdr_xref = header_img
            h_rect = fitz.Rect(60, 8, 535, 28)
            if hdr_xref:
                page.insert_image(h_rect, xref=hdr_xref, overlay=True, keep_proportion=True)
            else:
                hdr_xref = page.insert_image(h_rect, stream=hdr_bytes, overlay=True, keep_proportion=True)
            header_img = (hdr_bytes, hdr_xref)
        f_rect = fitz.Rect(182, 816, 568, 836)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    elif file_key == "rev_1":
        css_rev = f"""
        @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
        body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
        """
        page.insert_htmlbox(
            fitz.Rect(345, 793, 560, 813),
            f'<div style="font-size:9.2pt;color:#0F2C59;text-align:left;line-height:1.25;">{t_esc}</div>',
            css=css_rev,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(35, 793, 235, 813),
            f'<div style="font-size:9.2pt;color:#0F2C59;text-align:right;line-height:1.25;">{p_esc}</div>',
            css=css_rev,
            archive=FONT_ARCHIVE,
        )
    elif file_key == "rev_2":
        css_rev = f"""
        @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
        body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
        """
        page.insert_htmlbox(
            fitz.Rect(340, 814, 560, 836),
            f'<div style="font-size:8.6pt;color:#1E3A5F;text-align:left;line-height:1.25;">{s_esc} • {t_esc}</div>',
            css=css_rev,
            archive=FONT_ARCHIVE,
        )
        page.insert_htmlbox(
            fitz.Rect(35, 814, 250, 836),
            f'<div style="font-size:8.6pt;color:#1E3A5F;text-align:right;line-height:1.25;">ت: {p_esc}</div>',
            css=css_rev,
            archive=FONT_ARCHIVE,
        )
    elif file_key.startswith("pkg"):
        s_clean = series_name.strip()
        top_title = s_clean if "اللغة العربية" in s_clean else f"{s_clean} في اللغة العربية"
        s_top_esc = _html_escape(top_title)
        pn_ar = _to_arabic_digits(str(page_num))
        tp_ar = _to_arabic_digits(str(total_pages))
        css_pkg = f"""
        @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
        body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArBold', sans-serif; }}
        """
        if file_key == "pkg1_rev":
            page.insert_htmlbox(
                fitz.Rect(65, 817, 530, 836),
                f'<div style="font-size:8.8pt;color:#1E3A8A;text-align:center;line-height:1.2;">{s_top_esc} — {t_esc} ({p_esc}) | صفحة {pn_ar} من {tp_ar}</div>',
                css=css_pkg,
                archive=FONT_ARCHIVE,
            )
            if page_num == 22:
                page.insert_htmlbox(
                    fitz.Rect(50, 788, 545, 809),
                    f'<div style="font-size:9.0pt;color:#16305C;text-align:center;line-height:1.2;">مع أطيب التمنيات بالنجاح والتفوق الدائم — {s_top_esc} — {t_esc} ({p_esc})</div>',
                    css=css_pkg,
                    archive=FONT_ARCHIVE,
                )
        elif file_key == "pkg1_exams":
            if page_num <= 41:
                if page_num % 2 == 0:
                    page.insert_htmlbox(
                        fitz.Rect(406, 27, 560, 46),
                        f'<div style="font-size:8.6pt;color:#1B3B6F;text-align:left;line-height:1.2;">{s_top_esc}</div>',
                        css=css_pkg,
                        archive=FONT_ARCHIVE,
                    )
                page.insert_htmlbox(
                    fitz.Rect(24, 799, 224, 818),
                    f'<div style="font-size:8.2pt;color:#1B3B6F;text-align:right;line-height:1.2;">{s_esc} — {t_esc} ({p_esc})</div>',
                    css=css_pkg,
                    archive=FONT_ARCHIVE,
                )
            elif page_num == 42:
                page.insert_htmlbox(
                    fitz.Rect(42, 20, 553, 62),
                    f'<div style="text-align:center;line-height:1.28;">'
                    f'<div style="font-size:13pt;color:#FEF3C7;">نموذج الإجابة النموذجي الشامل (دقيق بنسبة ١٠٠٪)</div>'
                    f'<div style="font-size:8.4pt;color:#FFFFFF;margin-top:2px;">إجابات الـ ٢٠ اختبارًا النهائيًا — الصف الأول الإعدادي — الفصل الدراسي الأول ٢٠٢٦ / ٢٠٢٧م — {s_esc} ({t_esc})</div>'
                    f'</div>',
                    css=css_pkg,
                    archive=FONT_ARCHIVE,
                )
        elif file_key == "pkg1_100q":
            page.insert_htmlbox(
                fitz.Rect(376, 21, 564, 49),
                f'<div style="font-size:8.3pt;color:#1E3A8A;text-align:center;line-height:1.2;">{s_top_esc}</div>'
                f'<div style="font-size:7.6pt;color:#1E3A8A;text-align:center;line-height:1.18;">{t_esc}</div>',
                css=css_pkg,
                archive=FONT_ARCHIVE,
            )
            page.insert_htmlbox(
                fitz.Rect(140, 819, 574, 839),
                f'<div style="font-size:8.8pt;color:#1E3A8A;text-align:left;line-height:1.2;">{s_top_esc} — {t_esc} — {p_esc}</div>',
                css=css_pkg,
                archive=FONT_ARCHIVE,
            )
            page.insert_htmlbox(
                fitz.Rect(22, 819, 130, 839),
                f'<div style="font-size:8.8pt;color:#1E3A8A;text-align:right;line-height:1.2;">صفحة {pn_ar} من {tp_ar}</div>',
                css=css_pkg,
                archive=FONT_ARCHIVE,
            )
        elif file_key == "pkg1_nahw":
            page.insert_htmlbox(
                fitz.Rect(80, 821, 515, 840),
                f'<div style="font-size:8.8pt;color:#0F2C59;text-align:center;line-height:1.2;">{s_top_esc} — {t_esc} ({p_esc}) — صفحة {pn_ar} من {tp_ar}</div>',
                css=css_pkg,
                archive=FONT_ARCHIVE,
            )
            if page_num == 4:
                page.insert_htmlbox(
                    fitz.Rect(65, 733, 530, 753),
                    f'<div style="font-size:9.6pt;color:#B91C1C;text-align:center;line-height:1.2;">انتهت الأسئلة — مع أطيب الأمنيات بالتفوق والنجاح — {s_esc} ({t_esc})</div>',
                    css=css_pkg,
                    archive=FONT_ARCHIVE,
                )
        elif file_key == "pkg2_rev":
            page.insert_htmlbox(
                fitz.Rect(65, 817, 530, 836),
                f'<div style="font-size:8.8pt;color:#1E3A8A;text-align:center;line-height:1.2;">{s_top_esc} — {t_esc} ({p_esc}) | صفحة {pn_ar} من {tp_ar}</div>',
                css=css_pkg,
                archive=FONT_ARCHIVE,
            )
            if page_num == 22:
                page.insert_htmlbox(
                    fitz.Rect(50, 39, 240, 58),
                    f'<div style="font-size:8.8pt;color:#FFFFFF;text-align:center;line-height:1.2;">{s_esc} — {t_esc}</div>',
                    css=css_pkg,
                    archive=FONT_ARCHIVE,
                )
        elif file_key == "pkg2_exams":
            if page_num % 2 == 0:
                page.insert_htmlbox(
                    fitz.Rect(280, 17, 563, 33),
                    f'<div style="font-size:8.4pt;color:#1E3A8A;text-align:left;line-height:1.2;">{s_top_esc} — {t_esc}</div>',
                    css=css_pkg,
                    archive=FONT_ARCHIVE,
                )
                page.insert_htmlbox(
                    fitz.Rect(28, 17, 126, 33),
                    f'<div style="font-size:8.6pt;color:#1E3A8A;text-align:right;line-height:1.2;">{p_esc}</div>',
                    css=css_pkg,
                    archive=FONT_ARCHIVE,
                )
            else:
                page.insert_htmlbox(
                    fitz.Rect(28, 17, 255, 34),
                    f'<div style="font-size:8.0pt;color:#1E3A8A;text-align:right;line-height:1.2;">{s_esc} — {t_esc} ({p_esc})</div>',
                    css=css_pkg,
                    archive=FONT_ARCHIVE,
                )
            page.insert_htmlbox(
                fitz.Rect(75, 823, 520, 841),
                f'<div style="font-size:8.8pt;color:#1E3A8A;text-align:center;line-height:1.2;">{s_top_esc} — {t_esc} ({p_esc}) | صفحة {pn_ar} من {tp_ar}</div>',
                css=css_pkg,
                archive=FONT_ARCHIVE,
            )
        elif file_key == "pkg2_nahw":
            page.insert_htmlbox(
                fitz.Rect(140, 822, 574, 840),
                f'<div style="font-size:8.6pt;color:#991B1B;text-align:left;line-height:1.2;">{s_top_esc} — {t_esc} | {p_esc}</div>',
                css=css_pkg,
                archive=FONT_ARCHIVE,
            )
            page.insert_htmlbox(
                fitz.Rect(22, 822, 130, 840),
                f'<div style="font-size:8.6pt;color:#0F296B;text-align:right;line-height:1.2;">صفحة {pn_ar} من {tp_ar}</div>',
                css=css_pkg,
                archive=FONT_ARCHIVE,
            )
        elif file_key == "pkg3_exam":
            page.insert_htmlbox(
                fitz.Rect(65, 818, 530, 837),
                f'<div style="font-size:8.8pt;color:#1E3A8A;text-align:center;line-height:1.2;">{s_top_esc} — {t_esc} ({p_esc}) | صفحة {pn_ar} من {tp_ar}</div>',
                css=css_pkg,
                archive=FONT_ARCHIVE,
            )
            if page_num == 4:
                page.insert_htmlbox(
                    fitz.Rect(48, 661, 548, 697),
                    f'<div style="font-size:9.2pt;color:#1E3A8A;text-align:center;line-height:1.28;">انتهت الأسئلة — مع أطيب التمنيات بالنجاح والتفوق الباهر — {s_top_esc}</div>'
                    f'<div style="font-size:8.8pt;color:#B91C1C;text-align:center;line-height:1.2;">({t_esc})</div>',
                    css=css_pkg,
                    archive=FONT_ARCHIVE,
                )
        elif file_key == "pkg3_nahw":
            page.insert_htmlbox(
                fitz.Rect(45, 5, 550, 22),
                f'<div style="font-size:8.0pt;color:#1E3A8A;text-align:center;line-height:1.2;">{s_top_esc} — الصف الثالث الإعدادي (٢٠٢٦/٢٠٢٧م) — {t_esc} • {p_esc}</div>',
                css=css_pkg,
                archive=FONT_ARCHIVE,
            )
    else:
        if file_key == "3" and page_num == 119:
            css = f"""
            @font-face {{ font-family: 'ArDisplay'; src: url('{FONT_DISPLAY_NAME}'); }}
            @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
            @font-face {{ font-family: 'ArReg'; src: url('{FONT_REG_NAME}'); }}
            body {{ margin: 0; padding: 0; direction: rtl; font-family: 'ArReg', sans-serif; }}
            """
            page.insert_htmlbox(
                fitz.Rect(45, 28, 550, 85),
                f'<div style="text-align:center;line-height:1.25;">'
                f'<div style="font-family:\'ArBold\';font-size:9.5pt;color:#F3D98B;">{s_esc} — الشهادة الإعدادية (الصف الثالث الإعدادي)</div>'
                f'<div style="font-family:\'ArDisplay\';font-size:16.5pt;color:#FFFFFF;margin-top:1px;">نموذج الإجابة النموذجي الشامل للمراجعة النهائية</div>'
                f'<div style="font-family:\'ArReg\';font-size:9pt;color:#E2E8F0;margin-top:2px;">الفصل الدراسي الأول 2026 / 2027 &nbsp;|&nbsp; {t_prep_esc} &nbsp;|&nbsp; {p_esc}</div>'
                f'</div>',
                css=css,
                archive=FONT_ARCHIVE,
            )

        f_rect = fitz.Rect(110, 813 if file_key == "q110_3" else 816, 555, 834 if file_key == "q110_3" else 837)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)

        page.insert_text(
            fitz.Point(45, 827 if file_key == "q110_3" else 830),
            f"{page_num} / {total_pages}",
            fontname="helv",
            fontsize=9.2,
            color=(0.106, 0.263, 0.196),
        )

    badge_xref = badge_img[1] if badge_img else None
    if badge_img is not None:
        b_rect = fitz.Rect(16, 10, 216, 34)
        if badge_xref:
            page.insert_image(b_rect, xref=badge_xref, overlay=True, keep_proportion=True)
        else:
            badge_xref = page.insert_image(b_rect, stream=badge_img[0], overlay=True, keep_proportion=True)

    header_xref = header_img[1] if header_img else None
    return wm_xref, footer_xref, badge_xref, header_xref


def _make_dual_footer_6_png(series_name: str, teacher_name: str, phone: str) -> bytes:
    """Render transparent dual-side footer for Grade 6 preserving the center red page pill."""
    width_pt, height_pt = 528, 20
    temp_doc = fitz.open()
    tp = temp_doc.new_page(width=width_pt, height=height_pt)
    css = f"""
    @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
    body {{
        margin: 0; padding: 0; direction: rtl;
        font-family: 'ArBold', sans-serif; color: #1E3A5F;
    }}
    table {{ width: 100%; border-collapse: collapse; direction: rtl; }}
    td {{ padding: 0; font-size: 8.6pt; line-height: 1.3; vertical-align: middle; }}
    """
    right_html = f"{_format_mixed_rtl_html(_format_prep_label(teacher_name))} &nbsp;—&nbsp; {_format_phone_html(phone)}"
    left_html = f"{_format_mixed_rtl_html(series_name.strip())} &nbsp;•&nbsp; منهج ٢٠٢٦ / ٢٠٢٧"
    html = (
        f'<table><tr>'
        f'<td style="width:42%;text-align:right;">{right_html}</td>'
        f'<td style="width:16%;"></td>'
        f'<td style="width:42%;text-align:left;">{left_html}</td>'
        f'</tr></table>'
    )
    tp.insert_htmlbox(fitz.Rect(0, 1, width_pt, height_pt), html, css=css, archive=FONT_ARCHIVE)
    pix = tp.get_pixmap(dpi=220, alpha=True)
    temp_doc.close()
    return pix.tobytes("png")


def _make_dual_footer_exam_fin_2_png(series_name: str, teacher_name: str, phone: str) -> bytes:
    """Render transparent dual-side footer for 2 exam fin preserving center exam/page counter."""
    width_pt, height_pt = 535, 20
    temp_doc = fitz.open()
    tp = temp_doc.new_page(width=width_pt, height=height_pt)
    css = f"""
    @font-face {{ font-family: 'ArBold'; src: url('{FONT_BOLD_NAME}'); }}
    body {{
        margin: 0; padding: 0; direction: rtl;
        font-family: 'ArBold', sans-serif; color: #07264D;
        line-height: 1.3;
    }}
    """
    left_html = _format_phone_html(phone)
    right_html = f"{_format_mixed_rtl_html(series_name.strip())} &nbsp;—&nbsp; {_format_mixed_rtl_html(teacher_name.strip())}"
    # Note: MuPDF's insert_htmlbox reverses logical left/right under direction:rtl
    tp.insert_htmlbox(
        fitz.Rect(0, 1, 90, height_pt),
        f'<div style="font-size:8.6pt;text-align:right;">{left_html}</div>',
        css=css,
        archive=FONT_ARCHIVE,
    )
    tp.insert_htmlbox(
        fitz.Rect(298, 1, width_pt, height_pt),
        f'<div style="font-size:8.6pt;text-align:left;">{right_html}</div>',
        css=css,
        archive=FONT_ARCHIVE,
    )
    pix = tp.get_pixmap(dpi=220, alpha=True)
    temp_doc.close()
    return pix.tobytes("png")


def _build_header_png_for_file(
    file_key: str,
    series_name: str,
    teacher_name: str = "",
    phone: str = "",
) -> bytes | None:
    if file_key == "6":
        return _make_footer_png(
            f"{series_name.strip()} — الصف السادس الابتدائي",
            "#1E3A5F",
            260,
            19,
            align="right",
            font_size_pt=9.6,
        )
    if file_key == "rel_5":
        hdr_text = f"{series_name.strip()} — {teacher_name.strip()} | {phone.strip()}"
        return _make_footer_png(hdr_text, "#1D4ED8", 255, 20, align="right", font_size_pt=8.8)
    if file_key == "exam_3":
        hdr_text = f"{series_name.strip()} — {teacher_name.strip()} | {phone.strip()}"
        return _make_footer_png(hdr_text, "#FEF08A", 225, 19, align="right", font_size_pt=7.8)
    if file_key == "exam_fin_1":
        return _make_footer_png(
            f"{series_name.strip()} في اللغة العربية",
            "#1B3B6F",
            150,
            19,
            align="right",
            font_size_pt=8.4,
        )
    if file_key == "exam_fin_2":
        return _make_footer_png(
            f"{series_name.strip()} — {teacher_name.strip()}",
            "#03543F",
            154,
            19,
            align="right",
            font_size_pt=8.2,
        )
    if file_key in ("balaga_1", "balaga_2"):
        grade_txt = "الصف الأول الإعدادي" if file_key == "balaga_1" else "الصف الثاني الإعدادي"
        return _make_footer_png(
            f"{series_name.strip()} في اللغة العربية | الظواهر البلاغية — {grade_txt} (2026 / 2027)",
            "#1A3A6B",
            495,
            20,
            align="center",
            font_size_pt=9.0,
        )
    if file_key == "balaga_3":
        return _make_footer_png(
            f"{series_name.strip()} • الظواهر البلاغية • الصف الثالث الإعدادي",
            "#1E3A8A",
            365,
            20,
            align="left",
            font_size_pt=8.8,
        )
    if file_key == "rel_6":
        return _make_footer_png(
            f"{series_name.strip()} في التربية الدينية الإسلامية — الصف السادس الابتدائي — الفصل الدراسي الأول ٢٠٢٦ / ٢٠٢٧م",
            "#1E3A8A",
            526,
            19,
            align="center",
            font_size_pt=8.6,
        )
    if file_key == "short_1":
        return _make_footer_png(
            f"{series_name.strip()} في اللغة العربية — الصف الأول الإعدادي — الفصل الدراسي الأول",
            "#1E3A5F",
            475,
            20,
            align="center",
            font_size_pt=8.8,
        )
    if file_key == "short_2":
        return _make_footer_png(
            f"{series_name.strip()} في اللغة العربية — الصف الثاني الإعدادي — الفصل الدراسي الأول",
            "#1E3A8A",
            475,
            19,
            align="center",
            font_size_pt=8.8,
        )
    if file_key == "short_3":
        return _make_footer_png(
            f"{series_name.strip()} في اللغة العربية • الصف الثالث الإعدادي • الفصل الدراسي الأول ٢٠٢٦ / ٢٠٢٧م",
            "#0D3B66",
            475,
            20,
            align="center",
            font_size_pt=8.8,
        )
    return None


def _build_footer_png_for_file(file_key: str, series_name: str, teacher_name: str, phone: str) -> bytes:
    if file_key == "4":
        footer_text = f"{series_name.strip()} في اللغة العربية | الصف الرابع الابتدائي | {teacher_name.strip()} — {phone.strip()}"
        return _make_footer_png(footer_text, "#1E3A8A", 458, 20, align="right", font_size_pt=8.8)
    if file_key == "5":
        footer_text = f"{series_name.strip()}  |  {_format_prep_label(teacher_name)}  |  {phone.strip()}"
        return _make_footer_png(footer_text, "#047857", 445, 20, align="center", font_size_pt=8.8)
    if file_key == "6":
        return _make_dual_footer_6_png(series_name, teacher_name, phone)
    if file_key == "exam_3":
        footer_text = f"{series_name.strip()} — {teacher_name.strip()} ({phone.strip()})"
        return _make_footer_png(footer_text, "#0B3D91", 222, 20, align="right", font_size_pt=8.2)
    if file_key == "exam_fin_1":
        footer_text = f"{series_name.strip()} — {teacher_name.strip()} ({phone.strip()})"
        return _make_footer_png(footer_text, "#1B3B6F", 196, 19, align="left", font_size_pt=8.0)
    if file_key == "exam_fin_2":
        return _make_dual_footer_exam_fin_2_png(series_name, teacher_name, phone)
    if file_key in ("balaga_1", "balaga_2"):
        footer_text = f"{series_name.strip()} • {teacher_name.strip()} • {phone.strip()}"
        return _make_footer_png(footer_text, "#047857", 380, 20, align="left", font_size_pt=8.8)
    if file_key == "balaga_3":
        footer_text = f"{series_name.strip()} — {teacher_name.strip()} | {phone.strip()}"
        return _make_footer_png(footer_text, "#047857", 380, 20, align="left", font_size_pt=8.8)
    if file_key == "rel_6":
        footer_text = f"{teacher_name.strip()} • ت: {phone.strip()}"
        return _make_footer_png(footer_text, "#047857", 379, 18, align="left", font_size_pt=8.8)
    if file_key == "short_1":
        footer_text = f"{teacher_name.strip()} — {phone.strip()}"
        return _make_footer_png(footer_text, "#0F2C59", 384, 18, align="left", font_size_pt=8.8)
    if file_key == "short_2":
        footer_text = f"{teacher_name.strip()} | {phone.strip()}"
        return _make_footer_png(footer_text, "#1E3A8A", 379, 18, align="left", font_size_pt=8.8)
    if file_key == "short_3":
        footer_text = f"{series_name.strip()} • {teacher_name.strip()} • ت: {phone.strip()}"
        return _make_footer_png(footer_text, "#0D3B66", 386, 20, align="left", font_size_pt=8.4)
    if file_key == "2":
        footer_text = f"{series_name.strip()} | {teacher_name.strip()} | {phone.strip()}"
        return _make_footer_png(footer_text, "#15365C", 328, 21, align="left", font_size_pt=8.8)
    if file_key == "rel_4":
        footer_text = f"{series_name.strip()} — {teacher_name.strip()} | {phone.strip()}"
        return _make_footer_png(footer_text, "#1E3A5F", 380, 20, align="left", font_size_pt=8.8)
    if file_key == "rel_5":
        return b""
    if file_key in ("rev_1", "rev_2") or file_key.startswith("pkg"):
        return b""
    if file_key.startswith("rel_"):
        footer_text = f"{series_name.strip()}  |  {_format_prep_label(teacher_name)}  |  ت: {phone.strip()}"
        return _make_footer_png(footer_text, "#14532D", 422, 22, align="right", font_size_pt=8.8)
    if file_key in ("q110_1", "q110_2"):
        footer_text = f"{series_name.strip()}  |  {_format_prep_label(teacher_name)}  |  {phone.strip()}"
        return _make_footer_png(footer_text, "#15365C", 424, 21, align="right", font_size_pt=8.8)
    footer_text = f"{series_name.strip()}  |  {_format_prep_label(teacher_name)}  |  {phone.strip()}"
    return _make_footer_png(footer_text, "#1B4332", 445, 21, align="center", font_size_pt=9.0)


def customize_file_pages(
    file_key: str,
    teacher_name: str,
    series_name: str,
    phone: str,
    watermark_text: str,
    watermark_opacity: float = 0.14,
    page_indices: list[int] | None = None,
    is_preview: bool = False,
) -> tuple[fitz.Document, int]:
    """Customize a single PDF file template (`1`, `q1000_1`, `q110_1`, `rel_1`, etc.)."""
    tpl_path = ensure_clean_file_template(file_key)
    doc = fitz.open(tpl_path)
    total_pages = len(doc)

    if page_indices is not None:
        valid_indices = [i for i in page_indices if 0 <= i < total_pages]
        orig_page_nums = [i + 1 for i in valid_indices]
        doc.select(valid_indices)
    else:
        orig_page_nums = list(range(1, total_pages + 1))

    wm_png = _make_watermark_png(watermark_text, watermark_opacity)
    footer_png = _build_footer_png_for_file(file_key, series_name, teacher_name, phone)
    header_png = _build_header_png_for_file(file_key, series_name, teacher_name, phone)
    badge_png = _make_preview_badge_png() if is_preview else None

    wm_xref: int | None = None
    footer_xref: int | None = None
    badge_xref: int | None = None
    header_xref: int | None = None

    for idx, orig_num in enumerate(orig_page_nums):
        if orig_num == 1:
            _stamp_file_cover(doc[idx], file_key, series_name, teacher_name, phone)
        else:
            wm_xref, footer_xref, badge_xref, header_xref = _stamp_file_inner(
                doc[idx],
                file_key=file_key,
                page_num=orig_num,
                total_pages=total_pages,
                series_name=series_name,
                teacher_name=teacher_name,
                phone=phone,
                wm_img=(wm_png, wm_xref),
                footer_img=(footer_png, footer_xref),
                badge_img=(badge_png, badge_xref) if badge_png is not None else None,
                header_img=(header_png, header_xref) if header_png is not None else None,
            )

    return doc, total_pages


def get_static_demo_pages(notebook_id: int) -> list[dict[str, str]]:
    items = SHOWCASE_FILE_PAGES.get(notebook_id, [])
    return [
        {
            "url": f"/media/static/nb_{notebook_id}_demo_{i + 1}.jpg",
            "label": label,
            "page_num": str(page_idx + 1),
        }
        for i, (_, page_idx, label) in enumerate(items)
    ]


def ensure_static_previews(force: bool = False) -> None:
    """Generate the 7 showcase demo pages per product (1..9) using default teacher branding."""
    default_teacher = settings.DEFAULT_TEACHER_NAME
    default_series = settings.DEFAULT_SERIES_NAME
    default_phone = settings.DEFAULT_PHONE
    default_wm = f"{default_series} — {default_teacher} — {default_phone}"

    for nb_id in ALL_PRODUCT_IDS:
        showcase = SHOWCASE_FILE_PAGES[nb_id]
        expected_files = [
            STATIC_PREVIEWS_DIR / f"nb_{nb_id}_demo_{i + 1}.jpg"
            for i in range(len(showcase))
        ]
        cover_thumb = STATIC_PREVIEWS_DIR / f"nb_{nb_id}_cover.jpg"
        inner_thumb = STATIC_PREVIEWS_DIR / f"nb_{nb_id}_inner.jpg"

        if not force and cover_thumb.exists() and inner_thumb.exists() and all(p.exists() for p in expected_files):
            continue

        # Render each showcase page from its clean file template
        per_file_pages: dict[str, list[tuple[int, int]]] = {}
        for out_idx, (fk, page_idx, _) in enumerate(showcase):
            per_file_pages.setdefault(fk, []).append((out_idx, page_idx))

        rendered_imgs: dict[int, fitz.Pixmap] = {}
        for fk, pairs in per_file_pages.items():
            indices = [p_idx for _, p_idx in pairs]
            doc, _ = customize_file_pages(
                file_key=fk,
                teacher_name=default_teacher,
                series_name=default_series,
                phone=default_phone,
                watermark_text=default_wm,
                watermark_opacity=0.14,
                page_indices=indices,
                is_preview=False,
            )
            for local_i, (out_idx, _) in enumerate(pairs):
                if local_i < len(doc):
                    rendered_imgs[out_idx] = doc[local_i].get_pixmap(dpi=135)
            doc.close()

        for out_idx, out_file in enumerate(expected_files):
            pix = rendered_imgs.get(out_idx)
            if pix:
                pix.save(out_file, jpg_quality=86)
        if 0 in rendered_imgs:
            rendered_imgs[0].save(cover_thumb, jpg_quality=85)
        inner_pick = min(2, len(expected_files) - 1)
        if inner_pick in rendered_imgs:
            rendered_imgs[inner_pick].save(inner_thumb, jpg_quality=85)


@dataclass
class PreviewResult:
    preview_id: str
    pages: list[dict[str, str]]
    total_pages: int
    preview_pages: int
    elapsed_ms: int


def generate_product_preview(
    notebook_id: int,
    teacher_name: str,
    series_name: str,
    phone: str,
    watermark_text: str,
    watermark_opacity: float = 0.14,
) -> PreviewResult:
    """Fast live customized 7-page preview using the prebuilt `prod_{id}_preview.pdf`."""
    t0 = time.perf_counter()
    preview_tpl, meta = ensure_product_preview_template(notebook_id)
    doc = fitz.open(preview_tpl)

    wm_png = _make_watermark_png(watermark_text, watermark_opacity)
    badge_png = _make_preview_badge_png()
    footer_cache: dict[str, bytes] = {}
    header_cache: dict[str, bytes | None] = {}
    wm_xref: int | None = None
    badge_xref: int | None = None

    preview_id = uuid.uuid4().hex[:12]
    out_dir = PREVIEWS_DIR / preview_id
    out_dir.mkdir(parents=True, exist_ok=True)

    pages_meta: list[dict[str, str]] = []
    # Sum total pages across distinct source files of this product
    seen_totals: dict[str, int] = {}
    for fk, _, f_total, _ in meta:
        seen_totals[fk] = f_total
    combined_total_pages = sum(seen_totals.values())

    for idx, (fk, orig_num, f_total, label) in enumerate(meta):
        if idx >= len(doc):
            break
        page = doc[idx]
        if orig_num == 1:
            _stamp_file_cover(page, fk, series_name, teacher_name, phone)
        else:
            if fk not in footer_cache:
                footer_cache[fk] = _build_footer_png_for_file(fk, series_name, teacher_name, phone)
            if fk not in header_cache:
                header_cache[fk] = _build_header_png_for_file(fk, series_name, teacher_name, phone)
            hdr_bytes = header_cache[fk]
            # Reuse wm_xref and badge_xref across pages; stamp fresh footer/header if file_key varies
            wm_xref, _, badge_xref, _ = _stamp_file_inner(
                page,
                file_key=fk,
                page_num=orig_num,
                total_pages=f_total,
                series_name=series_name,
                teacher_name=teacher_name,
                phone=phone,
                wm_img=(wm_png, wm_xref),
                footer_img=(footer_cache[fk], None),
                badge_img=(badge_png, badge_xref),
                header_img=(hdr_bytes, None) if hdr_bytes is not None else None,
            )

        img_name = f"page_{idx + 1}.jpg"
        page.get_pixmap(dpi=96).save(out_dir / img_name, jpg_quality=80)
        pages_meta.append(
            {
                "url": f"/media/previews/{preview_id}/{img_name}",
                "label": label,
                "page_num": str(orig_num),
            }
        )

    doc.close()
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return PreviewResult(
        preview_id=preview_id,
        pages=pages_meta,
        total_pages=combined_total_pages,
        preview_pages=len(pages_meta),
        elapsed_ms=elapsed_ms,
    )


def generate_preview_images(
    notebook_id: int,
    teacher_name: str,
    series_name: str,
    phone: str,
    watermark_text: str,
    watermark_opacity: float = 0.14,
) -> PreviewResult:
    return generate_product_preview(
        notebook_id=notebook_id,
        teacher_name=teacher_name,
        series_name=series_name,
        phone=phone,
        watermark_text=watermark_text,
        watermark_opacity=watermark_opacity,
    )


def generate_file_pdf(
    order_code: str,
    file_key: str,
    teacher_name: str,
    series_name: str,
    phone: str,
    watermark_text: str,
    watermark_opacity: float = 0.14,
) -> Path:
    doc, _ = customize_file_pages(
        file_key=file_key,
        teacher_name=teacher_name,
        series_name=series_name,
        phone=phone,
        watermark_text=watermark_text,
        watermark_opacity=watermark_opacity,
        page_indices=None,
        is_preview=False,
    )
    out_path = OUTPUTS_DIR / f"{order_code}_{file_key}.pdf"
    doc.subset_fonts()
    doc.save(out_path, deflate=True, garbage=3)
    doc.close()
    return out_path


def generate_full_pdf(
    order_code: str,
    notebook_id: int,
    teacher_name: str,
    series_name: str,
    phone: str,
    watermark_text: str,
    watermark_opacity: float = 0.14,
) -> Path:
    first_key = PRODUCT_FILES[notebook_id][0][0]
    return generate_file_pdf(
        order_code=order_code,
        file_key=first_key,
        teacher_name=teacher_name,
        series_name=series_name,
        phone=phone,
        watermark_text=watermark_text,
        watermark_opacity=watermark_opacity,
    )
