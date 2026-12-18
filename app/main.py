from __future__ import annotations

import asyncio
import logging
import secrets
import shutil
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import ai_verifier, database, pdf_engine, telegram_bot
from app.config import settings

logger = logging.getLogger("almawadda")

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
RECEIPTS_DIR = BASE_DIR / "data" / "receipts"
RECEIPTS_DIR.mkdir(parents=True, exist_ok=True)


async def _handle_admin_decision(action: str, order_code: str) -> str:
    """Shared handler used by both Telegram inline callbacks and the local /admin dashboard."""
    order = database.get_order_by_code(order_code)
    if not order:
        return f"الطلب {order_code} غير موجود"

    if action == "approve":
        if order["status"] == "approved" and order.get("download_token"):
            return f"الطلب {order_code} معتمد بالفعل"
        nb_ids = order.get("notebook_ids") or [order["notebook_id"]]
        output_files: dict[int, str] = {}
        for nb_id in nb_ids:
            out_path = await asyncio.to_thread(
                pdf_engine.generate_full_pdf,
                order_code=order["order_code"],
                notebook_id=int(nb_id),
                teacher_name=order["teacher_name"],
                series_name=order["series_name"],
                phone=order["phone"],
                watermark_text=order["watermark_text"],
                watermark_opacity=float(order["watermark_opacity"]),
            )
            output_files[int(nb_id)] = str(out_path)
        token = secrets.token_urlsafe(24)
        database.approve_order(
            order_code=order_code,
            download_token=token,
            output_files=output_files,
        )
        return f"تمت الموافقة على الطلب {order_code} وتوليد {len(output_files)} مذكرة بنجاح"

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
        poll_task = asyncio.create_task(
            telegram_bot.telegram_polling_loop(_handle_admin_decision)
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
    notebook_id: int = Field(..., ge=1, le=3)
    teacher_name: str = Field(default=settings.DEFAULT_TEACHER_NAME, min_length=2, max_length=80)
    series_name: str = Field(default=settings.DEFAULT_SERIES_NAME, min_length=2, max_length=80)
    phone: str = Field(default=settings.DEFAULT_PHONE, min_length=6, max_length=30)
    watermark_text: Optional[str] = Field(default=None, max_length=120)
    watermark_opacity: float = Field(default=0.14, ge=0.05, le=0.30)


class OrderCreateRequest(BaseModel):
    notebook_id: Optional[int] = Field(default=None, ge=1, le=3)
    notebook_ids: Optional[list[int]] = Field(default=None)
    teacher_name: str = Field(default=settings.DEFAULT_TEACHER_NAME, min_length=2, max_length=80)
    series_name: str = Field(default=settings.DEFAULT_SERIES_NAME, min_length=2, max_length=80)
    phone: str = Field(default=settings.DEFAULT_PHONE, min_length=6, max_length=30)
    watermark_text: Optional[str] = Field(default=None, max_length=120)
    watermark_opacity: float = Field(default=0.14, ge=0.05, le=0.30)


class RejectRequest(BaseModel):
    reason: str = Field(default="لم يتم تأكيد وصول التحويل في حساب إنستاباي", max_length=240)


def _build_download_links(order: dict) -> list[dict]:
    if order["status"] != "approved" or not order.get("download_token"):
        return []
    token = order["download_token"]
    all_nbs = {nb["id"]: nb for nb in database.list_notebooks()}
    links = []
    for nid in order.get("notebook_ids") or [order["notebook_id"]]:
        nb = all_nbs.get(int(nid))
        links.append(
            {
                "notebook_id": int(nid),
                "grade": nb["grade"] if nb else f"مذكرة {nid}",
                "pages_count": nb["pages_count"] if nb else 0,
                "url": f"/api/download/{token}/{nid}",
            }
        )
    return links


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
        "max_downloads": settings.MAX_DOWNLOADS,
        "download_ttl_hours": settings.DOWNLOAD_TTL_HOURS,
    }


@app.get("/api/notebooks")
async def get_notebooks():
    nbs = database.list_notebooks()
    for nb in nbs:
        nb["demo_pages"] = pdf_engine.get_static_demo_pages(nb["id"])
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


@app.post("/api/orders/{order_code}/receipt")
async def upload_receipt(order_code: str, receipt: UploadFile = File(...)):
    order = database.get_order_by_code(order_code)
    if not order:
        raise HTTPException(status_code=404, detail="كود الطلب غير موجود")

    ext = Path(receipt.filename or "receipt.jpg").suffix.lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        raise HTTPException(status_code=400, detail="يرجى رفع صورة بصيغة JPG أو PNG أو WebP")

    dest = RECEIPTS_DIR / f"{order_code}_{uuid.uuid4().hex[:6]}{ext}"
    with dest.open("wb") as f:
        shutil.copyfileobj(receipt.file, f)

    ai_result = await ai_verifier.verify_instapay_receipt(
        image_path=dest,
        expected_amount=order["amount"],
        order_id=order["id"],
    )

    accepted = bool(ai_result.get("accepted_by_ai"))
    new_status = "awaiting_admin" if accepted else "rejected"
    note = ai_result.get("notes") or ""
    ref = ai_result.get("reference_number")

    updated = database.save_receipt_and_ai(
        order_code=order_code,
        receipt_path=f"/media/receipts/{dest.name}",
        ai_result=ai_result,
        new_status=new_status,
        instapay_ref=ref,
        admin_note=None if accepted else note,
    )

    telegram_sent = False
    if accepted:
        telegram_sent = await telegram_bot.send_order_notification(
            order=updated or order,
            receipt_path=dest,
            ai_result=ai_result,
        )

    return {
        "order": updated,
        "ai_result": ai_result,
        "telegram_sent": telegram_sent,
    }


@app.get("/api/orders/{order_code}")
async def get_order_status(order_code: str):
    order = database.get_order_by_code(order_code)
    if not order:
        raise HTTPException(status_code=404, detail="الطلب غير موجود")
    links = _build_download_links(order)
    return {
        "order": order,
        "download_url": links[0]["url"] if links else None,
        "download_links": links,
    }


def _validate_download_order(order: Optional[dict]) -> dict:
    if not order or order["status"] != "approved":
        raise HTTPException(status_code=404, detail="رابط التحميل غير صالح أو غير مفعل")

    # Allow enough downloads for every notebook in the bundle (e.g. 3 * 3)
    bundle_count = max(1, len(order.get("notebook_ids") or [1]))
    allowed_hits = int(order["max_downloads"]) * bundle_count
    if order["download_count"] >= allowed_hits:
        raise HTTPException(
            status_code=403,
            detail="تم استنفاد الحد الأقصى لمرات التحميل المسموحة لهذا الطلب.",
        )

    if order.get("expires_at"):
        exp = datetime.fromisoformat(order["expires_at"])
        if datetime.now(timezone.utc) > exp:
            raise HTTPException(status_code=403, detail="انتهت صلاحية رابط التحميل المؤقت.")
    return order


@app.get("/api/download/{token}/{notebook_id}")
async def download_bundle_notebook(token: str, notebook_id: int):
    order = _validate_download_order(database.get_order_by_token(token))
    files_map = order.get("output_files") or {}
    path_str = files_map.get(str(notebook_id))
    if not path_str:
        raise HTTPException(status_code=404, detail="هذه المذكرة غير مشمولة في الطلب")
    pdf_path = Path(path_str)
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="ملف المذكرة غير موجود على الخادم")

    database.increment_download_count(order["order_code"])
    filename = f"سلسلة_المودة_الصف_{notebook_id}_{order['order_code']}.pdf"
    return FileResponse(path=str(pdf_path), media_type="application/pdf", filename=filename)


@app.get("/api/download/{token}")
async def download_customized_pdf(token: str):
    order = _validate_download_order(database.get_order_by_token(token))
    pdf_path = Path(order["output_pdf_path"] or "")
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="ملف المذكرة غير موجود على الخادم")

    database.increment_download_count(order["order_code"])
    filename = f"سلسلة_المودة_الصف_{order['notebook_id']}_{order['order_code']}.pdf"
    return FileResponse(path=str(pdf_path), media_type="application/pdf", filename=filename)


def _check_admin(x_admin_pin: Optional[str]) -> None:
    if settings.ADMIN_PIN and x_admin_pin != settings.ADMIN_PIN:
        raise HTTPException(status_code=401, detail="رمز الإدارة غير صحيح")


@app.get("/api/admin/orders")
async def admin_list_orders(x_admin_pin: Optional[str] = Header(default=None)):
    _check_admin(x_admin_pin)
    orders = database.list_orders(limit=100)
    for o in orders:
        o["download_links"] = _build_download_links(o)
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
    x_admin_pin: Optional[str] = Header(default=None),
):
    _check_admin(x_admin_pin)
    msg = await _handle_admin_decision("approve", order_code)
    order = database.get_order_by_code(order_code)
    if not order:
        raise HTTPException(status_code=404, detail=msg)
    order["download_links"] = _build_download_links(order)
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
