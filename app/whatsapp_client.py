from __future__ import annotations

import logging
import re
from typing import Any, Optional

import httpx

from app.config import settings

logger = logging.getLogger("almawadda.whatsapp")


def is_whatsapp_api_configured() -> bool:
    return bool(settings.WHATSAPP_ACCESS_TOKEN and settings.WHATSAPP_PHONE_NUMBER_ID)


def normalize_egypt_wa_phone(phone: str) -> Optional[str]:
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


async def send_download_links_whatsapp(
    order: dict[str, Any],
    download_links: list[dict[str, Any]],
) -> dict[str, Any]:
    """Send direct PDF download links to the customer via official Meta WhatsApp Cloud API."""
    if not is_whatsapp_api_configured():
        return {"sent": False, "reason": "whatsapp_api_not_configured"}

    wa_phone = normalize_egypt_wa_phone(order.get("phone", ""))
    if not wa_phone or not download_links:
        return {"sent": False, "reason": "invalid_phone_or_links"}

    lines = [
        f"أهلاً بحضرتك {order['teacher_name']}،",
        f"تم اعتماد طلبك رقم ({order['order_code']}) في {order['series_name']} وتجهيز مذكراتك بنجاح:",
        "",
    ]
    for dl in download_links:
        lines.append(f"• {dl['grade']}: {dl['full_url']}")
    lines.append("")
    lines.append("روابط التحميل صالحة لمدة أسبوع كامل (7 أيام) بعدد مرات تحميل مفتوح.")

    url = f"https://graph.facebook.com/v21.0/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": wa_phone,
        "type": "text",
        "text": {"preview_url": True, "body": "\n".join(lines)},
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            data = resp.json()
            if resp.status_code >= 400:
                logger.warning("WhatsApp API error (%s): %s", resp.status_code, data)
                return {"sent": False, "error": data}
            return {"sent": True, "response": data}
    except Exception as exc:
        logger.warning("WhatsApp API request failed: %s", exc)
        return {"sent": False, "error": str(exc)}
