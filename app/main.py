from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import re
import secrets
import shutil
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from PIL import Image, ImageOps

from fastapi import FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import ai_verifier, database, pdf_engine, telegram_bot, whatsapp_client
from app.config import settings

logger = logging.getLogger("almawadda")

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
RECEIPTS_DIR = BASE_DIR / "data" / "receipts"
RECEIPTS_DIR.mkdir(parents=True, exist_ok=True)

_BG_TASKS: set[asyncio.Task] = set()


_FILE_KEY_SLUGS: dict[str, str] = {
    "1": "الصف_الأول_الإعدادي",
    "2": "الصف_الثاني_الإعدادي",
    "3": "الصف_الثالث_الإعدادي",
    "4": "الصف_الرابع_الابتدائي",
    "5": "الصف_الخامس_الابتدائي",
    "6": "الصف_السادس_الابتدائي",
    "q1000_1": "1000_سؤال_الصف_الأول_الإعدادي",
    "q1000_2": "1000_سؤال_الصف_الثاني_الإعدادي",
    "q1000_3": "1000_سؤال_الصف_الثالث_الإعدادي",
    "q110_1": "110_سؤال_الصف_الأول_الإعدادي",
    "q110_2": "110_سؤال_الصف_الثاني_الإعدادي",
    "q110_3": "110_سؤال_الصف_الثالث_الإعدادي",
    "rel_1": "التربية_الدينية_الصف_الأول_الإعدادي",
    "rel_2": "التربية_الدينية_الصف_الثاني_الإعدادي",
    "rel_3": "التربية_الدينية_الصف_الثالث_الإعدادي",
    "rel_5": "التربية_الدينية_الصف_الخامس_الابتدائي",
    "exam_1": "الامتحانات_الشاملة_الصف_الأول_الإعدادي",
    "exam_2": "الامتحانات_الشاملة_الصف_الثاني_الإعدادي",
    "exam_3": "الامتحانات_الشاملة_الصف_الثالث_الإعدادي",
    "exam_fin_1": "امتحانات_كتاب_الوزارة_الصف_الأول_الإعدادي",
    "exam_fin_2": "امتحانات_كتاب_الوزارة_الصف_الثاني_الإعدادي",
    "balaga_1": "الظواهر_البلاغية_الصف_الأول_الإعدادي",
    "balaga_2": "الظواهر_البلاغية_الصف_الثاني_الإعدادي",
    "balaga_3": "الظواهر_البلاغية_الصف_الثالث_الإعدادي",
    "rel_4": "التربية_الدينية_الصف_الرابع_الابتدائي",
    "rel_6": "التربية_الدينية_الصف_السادس_الابتدائي",
    "short_1": "المذكرة_المختصرة_الصف_الأول_الإعدادي",
    "short_2": "المذكرة_المختصرة_الصف_الثاني_الإعدادي",
    "short_3": "المذكرة_المختصرة_كتاب_الوزارة_الصف_الثالث_الإعدادي",
    "rev_1": "مراجعة_ليلة_الامتحان_الصف_الأول_الإعدادي",
    "rev_2": "مراجعة_ليلة_الامتحان_الصف_الثاني_الإعدادي",
    "pkg1_rev": "الباقة_الامتحانية_مراجعة_ليلة_الامتحان_الصف_الأول_الإعدادي",
    "pkg1_exams": "الباقة_الامتحانية_20_امتحاناً_نهائياً_الصف_الأول_الإعدادي",
    "pkg1_100q": "الباقة_الامتحانية_امتحان_100_سؤال_الصف_الأول_الإعدادي",
    "pkg1_nahw": "الباقة_الامتحانية_مراجعة_النحو_150_سؤالاً_الصف_الأول_الإعدادي",
    "pkg2_rev": "الباقة_الامتحانية_مراجعة_ليلة_الامتحان_الصف_الثاني_الإعدادي",
    "pkg2_exams": "الباقة_الامتحانية_نماذج_نصف_العام_20_اختباراً_الصف_الثاني_الإعدادي",
    "pkg2_nahw": "الباقة_الامتحانية_مراجعة_النحو_170_سؤالاً_الصف_الثاني_الإعدادي",
    "pkg3_exam": "الباقة_الامتحانية_امتحان_مضاعف_شامل_الصف_الثالث_الإعدادي",
    "pkg3_nahw": "الباقة_الامتحانية_مراجعة_النحو_التراكمي_الصف_الثالث_الإعدادي",
}


def _build_download_filename(order: dict, file_key: str) -> str:
    raw_series = str(order.get("series_name") or "").strip()
    cleaned_series = re.sub(r'[\\/:*?"<>|]+', "", raw_series)
    cleaned_series = re.sub(r"\s+", "_", cleaned_series).strip("_.")
    safe_series = cleaned_series or "مذكرة"
    grade_slug = _FILE_KEY_SLUGS.get(file_key, f"الصف_{file_key}")
    return f"{safe_series}_{grade_slug}.pdf"


def _normalize_egypt_wa_phone(phone: str) -> Optional[str]:
    digits = re.sub(r"\D+", "", phone or "")
    if not digits:
        return None
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("01") and len(digits) == 11:
        digits = "2" + digits
    elif digits.startswith("1") and len(digits) == 10:
        digits = "20" + digits
    if len(digits) < 10:
        return None
    return digits


def _build_download_links(order: dict, base_url: str = "") -> list[dict]:
    if order["status"] != "approved" or not order.get("download_token"):
        return []
    token = order["download_token"]
    all_nbs = {nb["id"]: nb for nb in database.list_notebooks()}
    origin = (base_url or settings.PUBLIC_BASE_URL or "").rstrip("/")
    links = []
    for nid in order.get("notebook_ids") or [order["notebook_id"]]:
        nid_int = int(nid)
        nb = all_nbs.get(nid_int)
        product_files = pdf_engine.PRODUCT_FILES.get(
            nid_int,
            [(str(nid_int), nb["grade"] if nb else f"مذكرة {nid_int}")],
        )
        for file_key, file_label in product_files:
            rel_url = f"/api/download/{token}/{file_key}"
            links.append(
                {
                    "notebook_id": nid_int,
                    "file_key": file_key,
                    "grade": file_label,
                    "label": file_label,
                    "pages_count": nb["pages_count"] if nb and len(product_files) == 1 else 0,
                    "url": rel_url,
                    "full_url": f"{origin}{rel_url}" if origin else rel_url,
                }
            )
    return links


def _build_whatsapp_url(order: dict, download_links: list[dict]) -> Optional[str]:
    wa_phone = _normalize_egypt_wa_phone(order.get("phone", ""))
    if not wa_phone or not download_links:
        return None
    lines = [
        f"أهلاً بحضرتك {order['teacher_name']}",
        f"تم اعتماد طلبك رقم ({order['order_code']}) في {order['series_name']}، ومذكراتك جاهزة للتحميل المباشر:",
        "",
    ]
    for dl in download_links:
        lines.append(f"• {dl['grade']}: {dl['full_url']}")
    lines.append("")
    lines.append("رابط التحميل متاح لمدة أسبوع كامل (7 أيام) بعدد مرات تحميل مفتوح.")
    return f"https://wa.me/{wa_phone}?text={quote('\n'.join(lines))}"


async def _generate_order_pdfs_bg(order_code: str, notify_chat_id: Optional[str] = None) -> None:
    """Generate customized PDFs in the background so approval never hits HTTP timeouts."""
    order = database.get_order_by_code(order_code)
    if not order:
        return
    try:
        nb_ids = order.get("notebook_ids") or [order["notebook_id"]]
        output_files: dict[str, str] = {}
        for nb_id in nb_ids:
            product_files = pdf_engine.PRODUCT_FILES.get(int(nb_id), [(str(nb_id), "")])
            for file_key, _ in product_files:
                out_path = await asyncio.to_thread(
                    pdf_engine.generate_file_pdf,
                    order_code=order["order_code"],
                    file_key=file_key,
                    teacher_name=order["teacher_name"],
                    series_name=order["series_name"],
                    phone=order["phone"],
                    watermark_text=order["watermark_text"],
                    watermark_opacity=float(order["watermark_opacity"]),
                )
                output_files[file_key] = str(out_path)
        token = secrets.token_urlsafe(24)
        updated = database.approve_order(
            order_code=order_code,
            download_token=token,
            output_files=output_files,
        )
        if updated:
            links = _build_download_links(updated)
            wa_url = _build_whatsapp_url(updated, links)
            wa_api_res = await whatsapp_client.send_download_links_whatsapp(updated, links)
            if wa_api_res.get("sent"):
                database.set_order_status(
                    order_code,
                    status="approved",
                    admin_note="تمت الموافقة وإرسال الرابط تلقائياً على واتساب",
                )
            await telegram_bot.send_ready_whatsapp_prompt(
                updated,
                links,
                wa_url,
                target_chat_id=notify_chat_id,
            )
    except Exception as exc:
        logger.exception("Failed background PDF generation for %s", order_code)
        database.set_order_status(
            order_code,
            status="awaiting_admin",
            admin_note=f"تعذر توليد الملف: {exc}",
        )


def _schedule_bg_generation(order_code: str, notify_chat_id: Optional[str] = None) -> None:
    task = asyncio.create_task(_generate_order_pdfs_bg(order_code, notify_chat_id=notify_chat_id))
    _BG_TASKS.add(task)
    task.add_done_callback(_BG_TASKS.discard)


async def _handle_admin_bot_create_order(
    chat_id: str,
    notebook_ids: list[int],
    teacher_name: str,
    series_name: str,
    phone: str,
) -> str:
    """Create an approved-for-generation order directly from an authorized Telegram admin."""
    amount = database.calculate_order_amount(notebook_ids)
    order_code = f"MWD-{uuid.uuid4().hex[:6].upper()}"
    wm_text = f"{series_name.strip()} — {teacher_name.strip()} — {phone.strip()}"
    database.create_order(
        order_code=order_code,
        notebook_ids=notebook_ids,
        teacher_name=teacher_name.strip(),
        series_name=series_name.strip(),
        phone=phone.strip(),
        watermark_text=wm_text,
        watermark_opacity=0.14,
        amount=amount,
    )
    database.set_order_status(
        order_code,
        status="generating",
        admin_note=f"طلب مباشر من بوت التليجرام (أدمن {chat_id})",
    )
    _schedule_bg_generation(order_code, notify_chat_id=chat_id)
    return order_code


async def _handle_admin_decision(action: str, order_code: str) -> str:
    """Fast non-blocking handler shared by Telegram callbacks and /admin dashboard."""
    order = database.get_order_by_code(order_code)
    if not order:
        return f"الطلب {order_code} غير موجود (ربما أعيد تشغيل السيرفر المجاني)"

    if action == "approve":
        if order["status"] == "approved" and order.get("download_token"):
            return f"الطلب {order_code} معتمد وجاهز بالفعل"
        if order["status"] == "generating":
            return f"جاري تجهيز المذكرة للطلب {order_code} الآن..."
        database.set_order_status(
            order_code,
            status="generating",
            admin_note="تمت الموافقة — جاري تجهيز ملف PDF الآن",
        )
        _schedule_bg_generation(order_code)
        return f"تمت الموافقة على {order_code} وجاري تجهيز المذكرة في الخلفية"

    if action == "reject":
        database.reject_order(order_code=order_code, reason="لم يتم تأكيد التحويل من المراجعة")
        return f"تم رفض الطلب {order_code}"

    return "إجراء غير معروف"


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()
    await asyncio.to_thread(pdf_engine.ensure_static_previews)

    poll_task: Optional[asyncio.Task] = None
    if telegram_bot.is_telegram_configured():
        webhook_active = await telegram_bot.configure_telegram_delivery()
        if not webhook_active:
            poll_task = asyncio.create_task(
                telegram_bot.telegram_polling_loop(_handle_admin_decision, _handle_admin_bot_create_order)
            )
    try:
        yield
    finally:
        if poll_task:
            poll_task.cancel()
            try:
                await poll_task
            except asyncio.CancelledError:
                pass


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount(
    "/media/static",
    StaticFiles(directory=str(pdf_engine.STATIC_PREVIEWS_DIR)),
    name="media_static",
)
app.mount(
    "/media/previews",
    StaticFiles(directory=str(pdf_engine.PREVIEWS_DIR)),
    name="media_previews",
)
app.mount(
    "/media/receipts",
    StaticFiles(directory=str(RECEIPTS_DIR)),
    name="media_receipts",
)


class PreviewRequest(BaseModel):
    notebook_id: int = Field(..., ge=1)
    teacher_name: str = Field(default=settings.DEFAULT_TEACHER_NAME, min_length=2, max_length=80)
    series_name: str = Field(default=settings.DEFAULT_SERIES_NAME, min_length=2, max_length=80)
    phone: str = Field(default=settings.DEFAULT_PHONE, min_length=6, max_length=30)
    watermark_text: Optional[str] = Field(default=None, max_length=120)
    watermark_opacity: float = Field(default=0.14, ge=0.05, le=0.30)


class OrderCreateRequest(BaseModel):
    notebook_id: Optional[int] = Field(default=None, ge=1)
    notebook_ids: Optional[list[int]] = Field(default=None)
    teacher_name: str = Field(default=settings.DEFAULT_TEACHER_NAME, min_length=2, max_length=80)
    series_name: str = Field(default=settings.DEFAULT_SERIES_NAME, min_length=2, max_length=80)
    phone: str = Field(default=settings.DEFAULT_PHONE, min_length=6, max_length=30)
    watermark_text: Optional[str] = Field(default=None, max_length=120)
    watermark_opacity: float = Field(default=0.14, ge=0.05, le=0.30)


class RejectRequest(BaseModel):
    reason: str = Field(default="لم يتم تأكيد وصول التحويل في حساب إنستاباي", max_length=240)


@app.get("/", response_class=HTMLResponse)
async def serve_home():
    index_file = STATIC_DIR / "index.html"
    return HTMLResponse(index_file.read_text(encoding="utf-8"))


@app.get("/admin", response_class=HTMLResponse)
async def serve_admin():
    admin_file = STATIC_DIR / "admin.html"
    return HTMLResponse(admin_file.read_text(encoding="utf-8"))


@app.get("/{asset_name}")
async def serve_root_static(asset_name: str):
    if asset_name in ("tokens.css", "base.css", "styles.css", "app.js", "config.js"):
        return FileResponse(str(STATIC_DIR / asset_name))
    raise HTTPException(status_code=404, detail="Not found")


@app.post("/api/telegram/webhook")
async def telegram_webhook(request: Request):
    if not telegram_bot.is_telegram_configured():
        return {"ok": False}
    try:
        upd = await request.json()
        await telegram_bot.process_telegram_update(upd, _handle_admin_decision, _handle_admin_bot_create_order)
    except Exception as exc:
        logger.warning("Webhook error: %s", exc)
    return {"ok": True}


@app.get("/api/config")
async def get_public_config():
    return {
        "app_name": settings.APP_NAME,
        "demo_mode": settings.DEMO_MODE or not (settings.GEMINI_API_KEY and telegram_bot.is_telegram_configured()),
        "gemini_enabled": bool(settings.GEMINI_API_KEY),
        "telegram_enabled": telegram_bot.is_telegram_configured(),
        "defaults": {
            "teacher_name": settings.DEFAULT_TEACHER_NAME,
            "series_name": settings.DEFAULT_SERIES_NAME,
            "phone": settings.DEFAULT_PHONE,
        },
        "bundle_3_price": settings.BUNDLE_3_PRICE,
        "instapay": {
            "handle": settings.INSTAPAY_HANDLE,
            "phone": settings.INSTAPAY_PHONE,
            "recipient": settings.INSTAPAY_RECIPIENT,
            "url": settings.INSTAPAY_URL,
        },
        "vodafone_cash": {
            "phone": settings.VODAFONE_CASH_PHONE,
            "url": settings.VODAFONE_CASH_URL,
        },
        "max_downloads": 0,
        "download_ttl_hours": max(168, int(settings.DOWNLOAD_TTL_HOURS)),
    }


@app.get("/api/notebooks")
async def get_notebooks():
    nbs = database.list_notebooks()
    for nb in nbs:
        nb["demo_pages"] = pdf_engine.get_static_demo_pages(nb["id"])
        nb["files_count"] = len(pdf_engine.PRODUCT_FILES.get(nb["id"], [(str(nb["id"]), "")]))
    return {
        "notebooks": nbs,
        "bundle_3_price": settings.BUNDLE_3_PRICE,
    }


@app.post("/api/preview")
async def create_preview(req: PreviewRequest):
    nb = database.get_notebook(req.notebook_id)
    if not nb:
        raise HTTPException(status_code=404, detail="المذكرة المطلوبة غير موجودة")

    wm_text = (req.watermark_text or f"{req.series_name} — {req.teacher_name} — {req.phone}").strip()
    result = await asyncio.to_thread(
        pdf_engine.generate_preview_images,
        notebook_id=req.notebook_id,
        teacher_name=req.teacher_name.strip(),
        series_name=req.series_name.strip(),
        phone=req.phone.strip(),
        watermark_text=wm_text,
        watermark_opacity=req.watermark_opacity,
    )
    return {
        "preview_id": result.preview_id,
        "pages": result.pages,
        "images": [p["url"] for p in result.pages],
        "total_pages": result.total_pages,
        "preview_pages": result.preview_pages,
        "elapsed_ms": result.elapsed_ms,
    }


@app.post("/api/orders")
async def create_order(req: OrderCreateRequest):
    ids = req.notebook_ids if req.notebook_ids else ([req.notebook_id] if req.notebook_id else [])
    if not ids:
        raise HTTPException(status_code=400, detail="يرجى اختيار مذكرة واحدة على الأقل")
    try:
        amount = database.calculate_order_amount(ids)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    order_code = f"MWD-{uuid.uuid4().hex[:6].upper()}"
    wm_text = (req.watermark_text or f"{req.series_name} — {req.teacher_name} — {req.phone}").strip()
    order = database.create_order(
        order_code=order_code,
        notebook_ids=ids,
        teacher_name=req.teacher_name.strip(),
        series_name=req.series_name.strip(),
        phone=req.phone.strip(),
        watermark_text=wm_text,
        watermark_opacity=req.watermark_opacity,
        amount=amount,
    )
    return {
        "order": order,
        "instapay": {
            "handle": settings.INSTAPAY_HANDLE,
            "phone": settings.INSTAPAY_PHONE,
            "recipient": settings.INSTAPAY_RECIPIENT,
            "url": settings.INSTAPAY_URL,
            "amount": amount,
        },
        "vodafone_cash": {
            "phone": settings.VODAFONE_CASH_PHONE,
            "url": settings.VODAFONE_CASH_URL,
            "amount": amount,
        },
    }


def _compute_image_hashes(raw_bytes: bytes) -> tuple[str, str]:
    """Compute exact SHA-256 and 64-bit perceptual difference hash (dHash) of a receipt image."""
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    with Image.open(io.BytesIO(raw_bytes)) as img:
        gray = ImageOps.exif_transpose(img).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
        pixels = gray.tobytes()
    bits = 0
    for y in range(8):
        row_start = y * 9
        for x in range(8):
            if pixels[row_start + x] > pixels[row_start + x + 1]:
                bits |= 1 << (y * 8 + x)
    return sha256, f"{bits:016x}"


async def _verify_and_notify_receipt_bg(
    order_code: str,
    receipt_path: Path,
    expected_amount: int,
    order_id: int,
    dup_image_order: Optional[str],
) -> None:
    """Run Gemini AI verification in background and notify admin on Telegram with any warnings."""
    try:
        ai_result = await asyncio.wait_for(
            ai_verifier.verify_instapay_receipt(
                image_path=receipt_path,
                expected_amount=expected_amount,
                order_id=order_id,
            ),
            timeout=20.0,
        )
    except Exception as exc:
        logger.warning("AI verification skipped/timed out for %s: %s", order_code, exc)
        ai_result = {
            "accepted_by_ai": False,
            "reject_reason": None,
            "amount": None,
            "reference_number": None,
            "notes": "تعذر الفحص التلقائي حالياً — يرجى مراجعة صورة الإيصال يدوياً.",
        }

    warnings: list[str] = []
    if dup_image_order and dup_image_order != order_code:
        warnings.append(f"صورة الإيصال مكررة (مستخدمة سابقاً في الطلب {dup_image_order})")

    reject_reason = ai_result.get("reject_reason")
    if reject_reason == "duplicate_reference":
        warnings.append("رقم المرجع مكرر ومستخدم في طلب سابق")
    elif reject_reason == "amount_too_low":
        amt = ai_result.get("amount")
        if amt is not None:
            try:
                f_amt = float(amt)
                amt_str = str(int(f_amt)) if f_amt.is_integer() else str(f_amt)
            except (TypeError, ValueError):
                amt_str = str(amt)
            warnings.append(f"المبلغ المقروء ({amt_str} ج.م) أقل من المطلوب ({expected_amount} ج.م)")
        else:
            warnings.append(f"المبلغ المقروء أقل من المطلوب ({expected_amount} ج.م)")

    ai_result["warnings"] = warnings
    if warnings:
        ai_result["accepted_by_ai"] = False

    current_order = database.get_order_by_code(order_code)
    if current_order and current_order.get("status") == "awaiting_admin":
        updated_order = database.save_receipt_and_ai(
            order_code=order_code,
            receipt_path=current_order.get("receipt_path") or f"/media/receipts/{receipt_path.name}",
            ai_result=ai_result,
            new_status="awaiting_admin",
            instapay_ref=ai_result.get("reference_number"),
            admin_note=None,
        )
        if updated_order:
            current_order = updated_order

    if current_order:
        try:
            await telegram_bot.send_order_notification(
                order=current_order,
                receipt_path=receipt_path,
                ai_result=ai_result,
            )
        except Exception:
            logger.exception("Failed sending Telegram notification for %s", order_code)


@app.post("/api/orders/{order_code}/receipt")
async def upload_receipt(order_code: str, receipt: UploadFile = File(...)):
    order = database.get_order_by_code(order_code)
    if not order:
        raise HTTPException(status_code=404, detail="كود الطلب غير موجود")

    ext = Path(receipt.filename or "receipt.jpg").suffix.lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        raise HTTPException(status_code=400, detail="يرجى رفع صورة بصيغة JPG أو PNG أو WebP")

    raw_bytes = await receipt.read()
    if not raw_bytes or len(raw_bytes) > 15 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="حجم الصورة غير صالح (الحد الأقصى 15 ميجابايت)")

    try:
        sha256, dhash = _compute_image_hashes(raw_bytes)
    except Exception:
        raise HTTPException(status_code=400, detail="الملف المرفوع ليس صورة صالحة")

    dup_order = database.find_duplicate_receipt_hash(sha256, dhash)

    dest = RECEIPTS_DIR / f"{order_code}_{uuid.uuid4().hex[:6]}{ext}"
    dest.write_bytes(raw_bytes)
    if not dup_order:
        database.register_receipt_hash(sha256, dhash, order_code)

    initial_ai = {"accepted_by_ai": False, "notes": "جارٍ فحص الإيصال تلقائياً في الخلفية..."}
    updated = database.save_receipt_and_ai(
        order_code=order_code,
        receipt_path=f"/media/receipts/{dest.name}",
        ai_result=initial_ai,
        new_status="awaiting_admin",
        instapay_ref=None,
        admin_note=None,
    )

    task = asyncio.create_task(
        _verify_and_notify_receipt_bg(
            order_code=order_code,
            receipt_path=dest,
            expected_amount=order["amount"],
            order_id=order["id"],
            dup_image_order=dup_order,
        )
    )
    _BG_TASKS.add(task)
    task.add_done_callback(_BG_TASKS.discard)

    return {
        "order": updated,
        "received": True,
    }


@app.get("/api/orders/{order_code}")
async def get_order_status(order_code: str, request: Request):
    order = database.get_order_by_code(order_code)
    if not order:
        raise HTTPException(status_code=404, detail="الطلب غير موجود")
    origin = settings.PUBLIC_BASE_URL or str(request.base_url).rstrip("/")
    links = _build_download_links(order, base_url=origin)
    return {
        "order": order,
        "download_url": links[0]["url"] if links else None,
        "download_links": links,
    }


def _validate_download_order(order: Optional[dict]) -> dict:
    if not order or order["status"] != "approved":
        raise HTTPException(status_code=404, detail="رابط التحميل غير صالح أو غير مفعل")

    if order.get("expires_at"):
        exp = datetime.fromisoformat(order["expires_at"])
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > exp:
            raise HTTPException(status_code=403, detail="انتهت صلاحية رابط التحميل المؤقت.")
    return order


@app.get("/api/download/{token}/{file_key}")
async def download_bundle_notebook(token: str, file_key: str):
    order = _validate_download_order(database.get_order_by_token(token))
    files_map = order.get("output_files") or {}
    path_str = files_map.get(file_key)
    if not path_str:
        raise HTTPException(status_code=404, detail="هذه المذكرة غير مشمولة في الطلب")
    pdf_path = Path(path_str)
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="ملف المذكرة غير موجود على الخادم")

    database.increment_download_count(order["order_code"])
    filename = _build_download_filename(order, file_key)
    return FileResponse(path=str(pdf_path), media_type="application/pdf", filename=filename)


@app.get("/api/download/{token}")
async def download_customized_pdf(token: str):
    order = _validate_download_order(database.get_order_by_token(token))
    pdf_path = Path(order["output_pdf_path"] or "")
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="ملف المذكرة غير موجود على الخادم")

    database.increment_download_count(order["order_code"])
    nb_id = int(order["notebook_id"])
    primary_key = pdf_engine.PRODUCT_FILES.get(nb_id, [(str(nb_id), "")])[0][0]
    filename = _build_download_filename(order, primary_key)
    return FileResponse(path=str(pdf_path), media_type="application/pdf", filename=filename)


def _check_admin(x_admin_pin: Optional[str]) -> None:
    if settings.ADMIN_PIN and x_admin_pin != settings.ADMIN_PIN:
        raise HTTPException(status_code=401, detail="رمز الإدارة غير صحيح")


@app.get("/api/admin/orders")
async def admin_list_orders(request: Request, x_admin_pin: Optional[str] = Header(default=None)):
    _check_admin(x_admin_pin)
    origin = settings.PUBLIC_BASE_URL or str(request.base_url).rstrip("/")
    orders = database.list_orders(limit=100)
    for o in orders:
        links = _build_download_links(o, base_url=origin)
        o["download_links"] = links
        o["whatsapp_url"] = _build_whatsapp_url(o, links)
    return {"orders": orders}


@app.get("/api/admin/stats")
async def admin_stats(x_admin_pin: Optional[str] = Header(default=None)):
    _check_admin(x_admin_pin)
    stats = database.get_admin_stats()
    stats["telegram_enabled"] = telegram_bot.is_telegram_configured()
    stats["gemini_enabled"] = bool(settings.GEMINI_API_KEY)
    stats["demo_mode"] = settings.DEMO_MODE
    return stats


@app.post("/api/admin/test-telegram")
async def admin_test_telegram(x_admin_pin: Optional[str] = Header(default=None)):
    _check_admin(x_admin_pin)
    res = await telegram_bot.send_test_message()
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("detail", "تعذر الإرسال"))
    return res


@app.post("/api/admin/orders/{order_code}/approve")
async def admin_approve_order(
    order_code: str,
    request: Request,
    x_admin_pin: Optional[str] = Header(default=None),
):
    _check_admin(x_admin_pin)
    msg = await _handle_admin_decision("approve", order_code)
    order = database.get_order_by_code(order_code)
    if not order:
        raise HTTPException(status_code=404, detail=msg)
    origin = settings.PUBLIC_BASE_URL or str(request.base_url).rstrip("/")
    links = _build_download_links(order, base_url=origin)
    order["download_links"] = links
    order["whatsapp_url"] = _build_whatsapp_url(order, links)
    return {"message": msg, "order": order}


@app.post("/api/admin/orders/{order_code}/reject")
async def admin_reject_order(
    order_code: str,
    req: RejectRequest = RejectRequest(),
    x_admin_pin: Optional[str] = Header(default=None),
):
    _check_admin(x_admin_pin)
    updated = database.reject_order(order_code=order_code, reason=req.reason)
    if not updated:
        raise HTTPException(status_code=404, detail="الطلب غير موجود")
    return {"message": f"تم رفض الطلب {order_code}", "order": updated}
