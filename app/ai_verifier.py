from __future__ import annotations

import base64
import hashlib
import json
import logging
import mimetypes
import re
from pathlib import Path
from typing import Any

import httpx

from app.config import settings
from app.database import is_reference_used

logger = logging.getLogger("almawadda.ai")


async def verify_instapay_receipt(
    image_path: Path,
    expected_amount: int,
    order_id: int | None = None,
) -> dict[str, Any]:
    """
    Verify an InstaPay transfer screenshot using Gemini Vision (or structured Demo simulation
    when GEMINI_API_KEY is not configured locally).
    """
    if not settings.GEMINI_API_KEY:
        digest = hashlib.sha256(image_path.read_bytes()).hexdigest()[:10].upper()
        demo_ref = f"IPN-DEMO-{digest}"
        duplicate = is_reference_used(demo_ref, exclude_order_id=order_id)
        if duplicate:
            return {
                "accepted_by_ai": False,
                "reject_reason": "duplicate_reference",
                "demo_mode": True,
                "is_instapay_receipt": True,
                "amount": expected_amount,
                "recipient": settings.INSTAPAY_RECIPIENT,
                "date_time": "وضع تجريبي محلي",
                "reference_number": demo_ref,
                "confidence": 0.95,
                "notes": "تم اكتشاف استخدام نفس صورة الإيصال أو رقم المرجع في طلب سابق.",
            }
        return {
            "accepted_by_ai": True,
            "reject_reason": None,
            "demo_mode": True,
            "is_instapay_receipt": True,
            "amount": expected_amount,
            "recipient": settings.INSTAPAY_RECIPIENT,
            "date_time": "وضع تجريبي محلي",
            "reference_number": demo_ref,
            "confidence": 0.96,
            "notes": "فحص تجريبي محلي (أضف GEMINI_API_KEY في ملف .env للتفعيل الفعلي على الصور الحقيقية).",
        }

    mime, _ = mimetypes.guess_type(str(image_path))
    mime = mime or "image/jpeg"
    b64_data = base64.b64encode(image_path.read_bytes()).decode("ascii")

    prompt = (
        "You are verifying an Egyptian bank/wallet transfer screenshot (InstaPay or Vodafone Cash).\n"
        f"Expected minimum amount: {expected_amount} EGP.\n"
        f"Expected recipient hint: {settings.INSTAPAY_RECIPIENT} or {settings.INSTAPAY_HANDLE} or {settings.INSTAPAY_PHONE}.\n"
        "Return ONLY valid JSON with these exact keys:\n"
        "{\n"
        '  "is_instapay_receipt": boolean,\n'
        '  "payment_method": "instapay" or "vodafone_cash" or "other",\n'
        '  "amount": number or null,\n'
        '  "recipient": string or null,\n'
        '  "date_time": string or null,\n'
        '  "reference_number": string or null,\n'
        '  "confidence": number between 0 and 1,\n'
        '  "notes": "short Arabic summary explaining verification result"\n'
        "}"
    )

    candidate_models = list(
        dict.fromkeys(
            m for m in (settings.GEMINI_MODEL, "gemini-2.5-flash", "gemini-2.5-flash-lite") if m
        )
    )
    headers = {"x-goog-api-key": settings.GEMINI_API_KEY}
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime, "data": b64_data}},
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }

    parsed = None
    async with httpx.AsyncClient(timeout=6.0) as client:
        for model_name in candidate_models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            try:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
                raw_text = re.sub(r"^```json\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE)
                parsed = json.loads(raw_text)
                if isinstance(parsed, dict):
                    break
            except Exception as exc:
                logger.warning("Gemini model %s failed: %s", model_name, type(exc).__name__)
                parsed = None
                continue

    if parsed is None:
        return {
            "accepted_by_ai": False,
            "reject_reason": None,
            "demo_mode": False,
            "is_instapay_receipt": False,
            "amount": None,
            "recipient": None,
            "date_time": None,
            "reference_number": None,
            "confidence": 0.0,
            "notes": "خادم جيميناي مشغول حالياً — يرجى مراجعة صورة الإيصال يدوياً.",
        }

    is_receipt = bool(parsed.get("is_instapay_receipt"))
    amount_val = parsed.get("amount")
    ref = (parsed.get("reference_number") or "").strip()

    if ref and is_reference_used(ref, exclude_order_id=order_id):
        parsed["accepted_by_ai"] = False
        parsed["reject_reason"] = "duplicate_reference"
        parsed["demo_mode"] = False
        parsed["notes"] = f"رقم المرجع ({ref}) مستخدم في طلب سابق."
        return parsed

    if not is_receipt:
        parsed["accepted_by_ai"] = False
        parsed["reject_reason"] = None
        parsed["demo_mode"] = False
        parsed.setdefault("notes", "الصورة المرفوعة لا تبدو كإيصال تحويل إنستاباي أو فودافون كاش.")
        return parsed

    try:
        numeric_amount = float(amount_val) if amount_val is not None else None
    except (TypeError, ValueError):
        numeric_amount = None

    if numeric_amount is None:
        parsed["accepted_by_ai"] = False
        parsed["reject_reason"] = None
        parsed["demo_mode"] = False
        parsed["notes"] = f"تعذر قراءة المبلغ تلقائياً (المطلوب {expected_amount} ج.م) — يرجى المراجعة يدوياً."
        return parsed

    if numeric_amount < float(expected_amount):
        parsed["accepted_by_ai"] = False
        parsed["reject_reason"] = "amount_too_low"
        parsed["demo_mode"] = False
        parsed["notes"] = (
            f"المبلغ المقروء ({amount_val}) أقل من المطلوب ({expected_amount} ج.م)."
        )
        return parsed

    parsed["accepted_by_ai"] = True
    parsed["reject_reason"] = None
    parsed["demo_mode"] = False
    return parsed
