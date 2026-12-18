from __future__ import annotations

import io
import re
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import fitz
from PIL import Image

from app.config import settings

BASE_DIR = Path(__file__).resolve().parent
WORKSPACE_ROOT = BASE_DIR.parent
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
        reg = "IBMPlexSansArabic-Regular.ttf" if (FONTS_DIR / "IBMPlexSansArabic-Regular.ttf").exists() else "IBMPlexSansArabic-Bold.ttf"
        return fitz.Archive(str(FONTS_DIR)), "Amiri-Bold.ttf", "IBMPlexSansArabic-Bold.ttf", reg

    win_fonts = Path(r"C:\Windows\Fonts")
    bold = next((n for n in ("tahomabd.ttf", "arialbd.ttf", "segoeuib.ttf") if (win_fonts / n).exists()), "arial.ttf")
    reg = next((n for n in ("tahoma.ttf", "arial.ttf", "segoeui.ttf") if (win_fonts / n).exists()), "arial.ttf")
    return fitz.Archive(str(win_fonts)), bold, bold, reg


FONT_ARCHIVE, FONT_DISPLAY_NAME, FONT_BOLD_NAME, FONT_REG_NAME = _resolve_font_archive()

SOURCE_PDFS = {
    1: WORKSPACE_ROOT / "1.pdf",
    2: WORKSPACE_ROOT / "2.pdf",
    3: WORKSPACE_ROOT / "3.pdf",
}

# Best 7 representative pages (0-based index, human label) for each notebook demo & live preview
SHOWCASE_PAGES: dict[int, list[tuple[int, str]]] = {
    1: [
        (0, "الغلاف الخارجي"),
        (3, "نص الاستماع المقرر"),
        (23, "النص الشعري وتطبيقاته"),
        (42, "القطع النحوية التطبيقية"),
        (48, "بنك 100 سؤال نحو وإملاء"),
        (52, "نموذج امتحاني شامل"),
        (82, "نموذج الإجابة الشامل"),
    ],
    2: [
        (0, "الغلاف الخارجي"),
        (1, "الوحدة الأولى"),
        (4, "درس القراءة"),
        (32, "النص الشعري"),
        (77, "بنك 100 سؤال نحو"),
        (95, "نموذج امتحاني شامل"),
        (108, "نموذج الإجابة الشامل"),
    ],
    3: [
        (0, "الغلاف الخارجي"),
        (2, "درس القراءة المقرر"),
        (18, "اختبار الوحدة الأولى"),
        (85, "قواعد المشتقات الستة"),
        (93, "بنك 100 سؤال نحو"),
        (101, "نموذج البوكلت الشامل"),
        (118, "نموذج الإجابة الشامل"),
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
)

_TASHKEEL_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")


def _norm_ar(text: str) -> str:
    return _TASHKEEL_RE.sub("", text).strip()


def _has_brand(text: str) -> bool:
    norm = _norm_ar(text)
    return any(_norm_ar(kw) in norm for kw in BRAND_KEYWORDS)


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


def _redact_cover_and_inner(doc: fitz.Document, notebook_id: int) -> None:
    p0 = doc[0]
    cover_rects: list[fitz.Rect] = []
    if notebook_id == 1:
        cover_rects = [
            fitz.Rect(95, 48, 500, 93),    # القائد في اللغة العربية (keep المنهج الجديد المطور at y~94..120)
            fitz.Rect(95, 684, 500, 749),  # إعداد الأستاذ / محمد بكر + معلم اللغة العربية
            fitz.Rect(172, 751, 424, 787), # للتواصل والاستفسار: 01224962466
        ]
    elif notebook_id == 2:
        cover_rects = [
            fitz.Rect(170, 212, 425, 282),
            fitz.Rect(145, 530, 450, 620),
        ]
    elif notebook_id == 3:
        cover_rects = [
            fitz.Rect(178, 46, 417, 108),   # سلسلة أيلن / الفصيح in top blue pill
            fitz.Rect(145, 654, 450, 752),  # إعداد + اسم الأستاذ + للتواصل والاستفسار
        ]
    _apply_redactions_safe(p0, cover_rects)

    for pi in range(1, len(doc)):
        page = doc[pi]
        rects: list[fitz.Rect] = []

        if notebook_id == 1:
            if pi == 1:
                rects.append(fitz.Rect(30, 764, 565, 818))
                rects.append(fitz.Rect(175, 548, 420, 582))
            else:
                rects.append(fitz.Rect(95, 814, 500, 841))
        elif notebook_id == 2:
            rects.append(fitz.Rect(14, 813, 345, 840))
        elif notebook_id == 3:
            rects.append(fitz.Rect(15, 813, 580, 841))
            if pi == 118:
                # Clean the entire green header banner on answer-key page 119 so we restamp it cleanly
                rects.append(fitz.Rect(40, 26, 555, 85))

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
                is_1pdf_end_banner = notebook_id == 1 and pi == len(doc) - 1 and 615 < ly0 < 710
                if not (is_header_or_footer or is_1pdf_end_banner):
                    continue
                if not _has_brand(line_txt):
                    continue

                # Check span by span if line mixes curriculum + branding
                def _span_is_brand(stxt: str) -> bool:
                    n = _norm_ar(stxt).strip(" —|/•:«»()")
                    return _has_brand(stxt) or n in (
                        "الأستاذ", "الستاذ", "استاذ", "أستاذ",
                        "الأستاذة", "أستاذة", "إعداد", "عداد", "للتواصل",
                    )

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


def ensure_clean_template(notebook_id: int) -> Path:
    if notebook_id not in SOURCE_PDFS:
        raise ValueError(f"Unknown notebook_id: {notebook_id}")
    src = SOURCE_PDFS[notebook_id]
    dst = TEMPLATES_DIR / f"{notebook_id}_clean.pdf"
    if dst.exists() and dst.stat().st_size > 100_000:
        return dst

    doc = fitz.open(src)
    _strip_diagonal_watermarks(doc)
    _redact_cover_and_inner(doc, notebook_id)
    doc.save(dst, deflate=True, garbage=3)
    doc.close()
    return dst


def ensure_preview_template(notebook_id: int) -> tuple[Path, int]:
    """Build (if missing) a tiny 7-page clean template for ultra-fast live previews."""
    full_tpl = ensure_clean_template(notebook_id)
    with fitz.open(full_tpl) as full_doc:
        total_pages = len(full_doc)

    preview_tpl = TEMPLATES_DIR / f"{notebook_id}_preview.pdf"
    if preview_tpl.exists() and preview_tpl.stat().st_size > 10_000:
        return preview_tpl, total_pages

    showcase = SHOWCASE_PAGES.get(notebook_id, [(i, f"صفحة {i + 1}") for i in range(7)])
    indices = [p_idx for p_idx, _ in showcase if 0 <= p_idx < total_pages]
    doc = fitz.open(full_tpl)
    doc.select(indices)
    doc.save(preview_tpl, deflate=True, garbage=4)
    doc.close()
    return preview_tpl, total_pages


def prebuild_all_templates() -> None:
    """Pre-build clean templates, tiny preview templates, and static showcase JPEGs (used in Dockerfile)."""
    for nb_id in (1, 2, 3):
        ensure_preview_template(nb_id)
    ensure_static_previews(force=False)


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


def _stamp_cover(
    page: fitz.Page,
    notebook_id: int,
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

    if notebook_id == 1:
        # Top navy box: [82.2..513.1], center_x=297.6
        page.insert_htmlbox(
            fitz.Rect(100, 48, 495, 96),
            f'<div style="font-family:\'ArDisplay\';font-size:28pt;color:#F4D35E;line-height:1.3;">{s_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        # Bottom navy box: [51.0..544.3], center_x=297.6
        page.insert_htmlbox(
            fitz.Rect(100, 688, 495, 747),
            f'<div style="font-family:\'ArBold\';font-size:17.5pt;color:#F4D35E;line-height:1.3;">{t_prep_esc}</div>'
            f'<div style="font-family:\'ArReg\';font-size:10.5pt;color:#FFFFFF;margin-top:3px;">معلم اللغة العربية</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        # Gold pill: [168.9, 751.4, 426.4, 787.4], center_x=297.6
        page.insert_htmlbox(
            fitz.Rect(175, 757, 420, 784),
            f'<div style="font-family:\'ArBold\';font-size:11.5pt;color:#0B1C30;line-height:1.45;">للتواصل والاستفسار: {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif notebook_id == 2:
        # Crimson pill: [161.4, 217.9, 433.7, 279.4], center_x=297.5
        page.insert_htmlbox(
            fitz.Rect(166, 222, 429, 277),
            f'<div style="font-family:\'ArDisplay\';font-size:28pt;color:#FFFFFF;line-height:1.35;">{s_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        # White card: [108.9, 528.4, 486.2, 628.9], center_x=297.5
        page.insert_htmlbox(
            fitz.Rect(118, 540, 477, 622),
            f'<div style="font-family:\'ArBold\';font-size:18.5pt;color:#0F2970;line-height:1.4;">{t_prep_esc}</div>'
            f'<div style="font-family:\'ArBold\';font-size:17.5pt;color:#991B1B;margin-top:6px;line-height:1.25;">{p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
    elif notebook_id == 3:
        # Top blue pill: [178.4, 42.0, 416.6, 111.3], center_x=297.5
        page.insert_htmlbox(
            fitz.Rect(184, 52, 411, 105),
            f'<div style="font-family:\'ArDisplay\';font-size:26pt;color:#FFFFFF;line-height:1.35;">{s_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        # Bottom dark teal card: [60.0, 644.8, 535.0, 769.9], center_x=297.5
        page.insert_htmlbox(
            fitz.Rect(88, 652, 507, 715),
            f'<div style="font-family:\'ArReg\';font-size:11pt;color:#F3D98B;line-height:1.25;">إعداد</div>'
            f'<div style="font-family:\'ArBold\';font-size:19pt;color:#FFFFFF;margin-top:3px;line-height:1.3;">{t_raw_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )
        # Outlined phone pill: [169.6, 718.6, 425.4, 752.9], center_x=297.5
        page.insert_htmlbox(
            fitz.Rect(174, 723, 421, 750),
            f'<div style="font-family:\'ArBold\';font-size:11.5pt;color:#FFFFFF;line-height:1.45;">للتواصل والاستفسار: {p_esc}</div>',
            css=base_css,
            archive=FONT_ARCHIVE,
        )


def _stamp_inner_page(
    page: fitz.Page,
    notebook_id: int,
    page_num: int,
    total_pages: int,
    series_name: str,
    teacher_name: str,
    phone: str,
    wm_img: tuple[bytes, int | None],
    footer_img: tuple[bytes, int | None],
    badge_img: tuple[bytes, int | None] | None = None,
) -> tuple[int | None, int | None, int | None]:
    """Stamp watermark, footer, and optional preview badge reusing shared PDF image XRefs."""
    s_esc = _html_escape(series_name)
    t_esc = _html_escape(teacher_name.strip())
    t_prep_esc = _html_escape(_format_prep_label(teacher_name))
    p_esc = _format_phone_html(phone)

    wm_bytes, wm_xref = wm_img
    footer_bytes, footer_xref = footer_img

    pw, ph = page.rect.width, page.rect.height
    if not (notebook_id == 1 and page_num == 2):
        wm_rect = fitz.Rect(pw * 0.14, ph * 0.25, pw * 0.86, ph * 0.72)
        if wm_xref:
            page.insert_image(wm_rect, xref=wm_xref, overlay=True, keep_proportion=True)
        else:
            wm_xref = page.insert_image(wm_rect, stream=wm_bytes, overlay=True, keep_proportion=True)

    if notebook_id == 1 and page_num == 2:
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
    elif notebook_id == 2:
        f_rect = fitz.Rect(16, 815, 344, 836)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)
    else:
        if notebook_id == 3 and page_num == 119:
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

        # Fast shared footer PNG on right/center + crisp ASCII page counter (e.g. "53 / 93") on left
        f_rect = fitz.Rect(110, 816, 555, 837)
        if footer_xref:
            page.insert_image(f_rect, xref=footer_xref, overlay=True, keep_proportion=True)
        else:
            footer_xref = page.insert_image(f_rect, stream=footer_bytes, overlay=True, keep_proportion=True)

        page.insert_text(
            fitz.Point(45, 830),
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

    return wm_xref, footer_xref, badge_xref


def customize_pages(
    notebook_id: int,
    teacher_name: str,
    series_name: str,
    phone: str,
    watermark_text: str,
    watermark_opacity: float = 0.14,
    page_indices: list[int] | None = None,
    is_preview: bool = False,
    use_preview_template: bool = False,
) -> tuple[fitz.Document, int]:
    """Customize either full document, selected indices, or the tiny prebuilt 7-page preview template."""
    if use_preview_template:
        tpl_path, total_pages = ensure_preview_template(notebook_id)
        doc = fitz.open(tpl_path)
        showcase = SHOWCASE_PAGES.get(notebook_id, [(i, f"صفحة {i + 1}") for i in range(len(doc))])
        orig_page_nums = [p_idx + 1 for p_idx, _ in showcase[:len(doc)]]
    else:
        tpl_path = ensure_clean_template(notebook_id)
        doc = fitz.open(tpl_path)
        total_pages = len(doc)

        if page_indices is not None:
            valid_indices = [i for i in page_indices if 0 <= i < total_pages]
            orig_page_nums = [i + 1 for i in valid_indices]
            doc.select(valid_indices)
        else:
            orig_page_nums = list(range(1, total_pages + 1))

    wm_png = _make_watermark_png(watermark_text, watermark_opacity)
    if notebook_id == 2:
        footer_text = f"{series_name.strip()} | {teacher_name.strip()} | {phone.strip()}"
        footer_png = _make_footer_png(footer_text, "#15365C", 328, 21, align="left", font_size_pt=8.8)
    else:
        footer_text = f"{series_name.strip()}  |  {_format_prep_label(teacher_name)}  |  {phone.strip()}"
        footer_png = _make_footer_png(footer_text, "#1B4332", 445, 21, align="center", font_size_pt=9.0)

    badge_png = _make_preview_badge_png() if is_preview else None

    wm_xref: int | None = None
    footer_xref: int | None = None
    badge_xref: int | None = None

    for idx, orig_num in enumerate(orig_page_nums):
        if orig_num == 1:
            _stamp_cover(doc[idx], notebook_id, series_name, teacher_name, phone)
        else:
            wm_xref, footer_xref, badge_xref = _stamp_inner_page(
                doc[idx],
                notebook_id=notebook_id,
                page_num=orig_num,
                total_pages=total_pages,
                series_name=series_name,
                teacher_name=teacher_name,
                phone=phone,
                wm_img=(wm_png, wm_xref),
                footer_img=(footer_png, footer_xref),
                badge_img=(badge_png, badge_xref) if badge_png is not None else None,
            )

    return doc, total_pages


def get_static_demo_pages(notebook_id: int) -> list[dict[str, str]]:
    items = SHOWCASE_PAGES.get(notebook_id, [])
    return [
        {
            "url": f"/media/static/nb_{notebook_id}_demo_{i + 1}.jpg",
            "label": label,
            "page_num": str(page_idx + 1),
        }
        for i, (page_idx, label) in enumerate(items)
    ]


def ensure_static_previews(force: bool = False) -> None:
    """Generate the 7 showcase demo pages per notebook using default teacher branding."""
    default_teacher = settings.DEFAULT_TEACHER_NAME
    default_series = settings.DEFAULT_SERIES_NAME
    default_phone = settings.DEFAULT_PHONE
    default_wm = f"{default_series} — {default_teacher} — {default_phone}"

    for nb_id in (1, 2, 3):
        showcase = SHOWCASE_PAGES[nb_id]
        expected_files = [
            STATIC_PREVIEWS_DIR / f"nb_{nb_id}_demo_{i + 1}.jpg"
            for i in range(len(showcase))
        ]
        cover_thumb = STATIC_PREVIEWS_DIR / f"nb_{nb_id}_cover.jpg"
        inner_thumb = STATIC_PREVIEWS_DIR / f"nb_{nb_id}_inner.jpg"

        if not force and cover_thumb.exists() and inner_thumb.exists() and all(p.exists() for p in expected_files):
            continue

        indices = [p_idx for p_idx, _ in showcase]
        doc, _ = customize_pages(
            notebook_id=nb_id,
            teacher_name=default_teacher,
            series_name=default_series,
            phone=default_phone,
            watermark_text=default_wm,
            watermark_opacity=0.14,
            page_indices=indices,
            is_preview=False,
        )
        for i, out_file in enumerate(expected_files):
            doc[i].get_pixmap(dpi=135).save(out_file, jpg_quality=86)
        # Keep cover & sample inner shortcuts synced with default branding
        doc[0].get_pixmap(dpi=130).save(cover_thumb, jpg_quality=85)
        doc[min(2, len(doc) - 1)].get_pixmap(dpi=130).save(inner_thumb, jpg_quality=85)
        doc.close()


@dataclass
class PreviewResult:
    preview_id: str
    pages: list[dict[str, str]]
    total_pages: int
    preview_pages: int
    elapsed_ms: int


def generate_preview_images(
    notebook_id: int,
    teacher_name: str,
    series_name: str,
    phone: str,
    watermark_text: str,
    watermark_opacity: float = 0.14,
) -> PreviewResult:
    t0 = time.perf_counter()
    showcase = SHOWCASE_PAGES.get(notebook_id, [(i, f"صفحة {i + 1}") for i in range(7)])

    doc, total_pages = customize_pages(
        notebook_id=notebook_id,
        teacher_name=teacher_name,
        series_name=series_name,
        phone=phone,
        watermark_text=watermark_text,
        watermark_opacity=watermark_opacity,
        is_preview=True,
        use_preview_template=True,
    )

    preview_id = uuid.uuid4().hex[:12]
    out_dir = PREVIEWS_DIR / preview_id
    out_dir.mkdir(parents=True, exist_ok=True)

    pages_meta: list[dict[str, str]] = []
    for idx, (orig_idx, label) in enumerate(showcase):
        if idx >= len(doc):
            break
        img_name = f"page_{idx + 1}.jpg"
        pix = doc[idx].get_pixmap(dpi=96)
        pix.save(out_dir / img_name, jpg_quality=80)
        pages_meta.append(
            {
                "url": f"/media/previews/{preview_id}/{img_name}",
                "label": label,
                "page_num": str(orig_idx + 1),
            }
        )

    doc.close()
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return PreviewResult(
        preview_id=preview_id,
        pages=pages_meta,
        total_pages=total_pages,
        preview_pages=len(pages_meta),
        elapsed_ms=elapsed_ms,
    )


def generate_full_pdf(
    order_code: str,
    notebook_id: int,
    teacher_name: str,
    series_name: str,
    phone: str,
    watermark_text: str,
    watermark_opacity: float = 0.14,
) -> Path:
    doc, _ = customize_pages(
        notebook_id=notebook_id,
        teacher_name=teacher_name,
        series_name=series_name,
        phone=phone,
        watermark_text=watermark_text,
        watermark_opacity=watermark_opacity,
        page_indices=None,
        is_preview=False,
    )
    out_path = OUTPUTS_DIR / f"{order_code}_nb{notebook_id}.pdf"
    try:
        doc.subset_fonts()
    except Exception:
        pass
    doc.save(out_path, deflate=False, garbage=1)
    doc.close()
    return out_path
