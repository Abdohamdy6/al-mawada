from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Any, Callable, Coroutine

import httpx

from app.config import settings

logger = logging.getLogger("almawadda.telegram")


def is_telegram_configured() -> bool:
    return bool(settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_ADMIN_CHAT_ID)


async def configure_telegram_delivery() -> bool:
    """
    If PUBLIC_BASE_URL is configured (production), register Telegram Webhook so only the live
    server handles button presses (preventing local/duplicate instance conflicts).
    Otherwise clear any old webhook so local polling works cleanly.
    """
    if not is_telegram_configured():
        return False

    base = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            if settings.PUBLIC_BASE_URL:
                webhook_url = f"{settings.PUBLIC_BASE_URL}/api/telegram/webhook"
                resp = await client.post(
                    f"{base}/setWebhook",
                    json={"url": webhook_url, "allowed_updates": ["callback_query"]},
                )
                data = resp.json()
                logger.info("Telegram setWebhook(%s): %s", webhook_url, data)
                return bool(data.get("ok"))
            else:
                resp = await client.post(f"{base}/deleteWebhook")
                data = resp.json()
                logger.info("Telegram deleteWebhook for local polling: %s", data)
                return False
    except Exception as exc:
        logger.warning("Failed configuring Telegram webhook: %s", exc)
        return False


async def send_test_message() -> dict[str, Any]:
    """Verify bot token via getMe and send a live test message to admin chat."""
    if not is_telegram_configured():
        return {"ok": False, "detail": "إعدادات التليجرام غير مكتملة في ملف .env"}

    base = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            me_resp = await client.get(f"{base}/getMe")
            me_data = me_resp.json()
            if not me_data.get("ok"):
                return {"ok": False, "detail": f"توكن البوت غير صالح: {me_data.get('description')}"}

            bot_user = me_data["result"].get("username", "")
            msg_resp = await client.post(
                f"{base}/sendMessage",
                json={
                    "chat_id": settings.TELEGRAM_ADMIN_CHAT_ID,
                    "text": f"تم ربط بوت سلسلة المودة بنجاح (@{bot_user}). ستصلك إشعارات الطلبات وإيصالات الدفع هنا فوراً.",
                },
            )
            msg_data = msg_resp.json()
            if not msg_data.get("ok"):
                return {
                    "ok": False,
                    "bot_username": bot_user,
                    "detail": f"البوت صالح (@{bot_user}) لكن تعذر إرسال الرسالة للحساب {settings.TELEGRAM_ADMIN_CHAT_ID}: {msg_data.get('description')}. تأكد من فتح البوت والضغط على Start.",
                }
            return {
                "ok": True,
                "bot_username": bot_user,
                "detail": f"تم إرسال رسالة اختبار بنجاح إلى حسابك عبر @{bot_user}",
            }
    except Exception as exc:
        return {"ok": False, "detail": f"تعذر الاتصال بخادم تيليجرام: {exc}"}


async def send_order_notification(
    order: dict[str, Any],
    receipt_path: Path,
    ai_result: dict[str, Any],
) -> bool:
    """Send the receipt photo + AI summary + Approve/Reject inline buttons to admin on Telegram."""
    if not is_telegram_configured():
        return False

    order_code = order["order_code"]
    grades = " + ".join(order.get("selected_grades") or [order.get("notebook_grade", "")])
    ai_verdict = "مقبول مبدئياً" if ai_result.get("accepted_by_ai") else "يحتاج مراجعة يدوية"
    amount_read = ai_result.get("amount")
    amount_text = str(amount_read) if amount_read is not None else "غير مقروء"
    notes_text = str(ai_result.get("notes") or "")[:300]
    warnings = [str(w).strip() for w in (ai_result.get("warnings") or []) if str(w).strip()]
    warning_line = f"تحذير: {' | '.join(warnings)}\n" if warnings else ""
    caption = (
        f"طلب جديد — سلسلة المودة\n"
        f"كود الطلب: {order_code}\n"
        f"المذكرات: {grades}\n"
        f"المدرس: {order['teacher_name']}\n"
        f"اسم السلسلة: {order['series_name']}\n"
        f"الهاتف: {order['phone']}\n"
        f"المبلغ المطلوب: {order['amount']} ج.م\n"
        f"--- فحص AI ---\n"
        f"{warning_line}"
        f"حالة الفحص (AI): {ai_verdict}\n"
        f"المبلغ المقروء: {amount_text}\n"
        f"رقم المرجع: {ai_result.get('reference_number') or 'غير متاح'}\n"
        f"ملاحظة: {notes_text}"
    )

    reply_markup = {
        "inline_keyboard": [
            [
                {"text": "موافقة وإرسال المذكرة", "callback_data": f"approve:{order_code}"},
                {"text": "رفض الطلب", "callback_data": f"reject:{order_code}"},
            ]
        ]
    }

    url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendPhoto"
    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            with receipt_path.open("rb") as f:
                files = {"photo": (receipt_path.name, f, "image/jpeg")}
                data = {
                    "chat_id": settings.TELEGRAM_ADMIN_CHAT_ID,
                    "caption": caption[:1000],
                    "reply_markup": json.dumps(reply_markup, ensure_ascii=False),
                }
                resp = await client.post(url, data=data, files=files)
                resp.raise_for_status()
        return True
    except Exception as exc:
        logger.warning("Failed to send Telegram notification: %s", exc)
        return False


async def send_ready_whatsapp_prompt(
    order: dict[str, Any],
    download_links: list[dict[str, Any]],
    whatsapp_url: str | None,
) -> None:
    """Notify admin on Telegram once full PDFs finish generating, with a one-tap WhatsApp button."""
    if not is_telegram_configured():
        return

    order_code = order["order_code"]
    lines = [
        f"جاهز للتسليم — الطلب {order_code}",
        f"الأستاذ: {order['teacher_name']} ({order['phone']})",
        "",
        "روابط التحميل المباشرة:",
    ]
    for dl in download_links:
        lines.append(f"- {dl['grade']}: {dl['full_url']}")

    payload: dict[str, Any] = {
        "chat_id": settings.TELEGRAM_ADMIN_CHAT_ID,
        "text": "\n".join(lines),
    }
    if whatsapp_url:
        payload["reply_markup"] = {
            "inline_keyboard": [
                [{"text": "إرسال الرابط للعميل على واتساب", "url": whatsapp_url}]
            ]
        }

    base = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            await client.post(f"{base}/sendMessage", json=payload)
    except Exception as exc:
        logger.warning("Failed to send ready WhatsApp prompt: %s", exc)


async def process_telegram_update(
    upd: dict[str, Any],
    on_decision: Callable[[str, str], Coroutine[Any, Any, str]],
) -> None:
    cb = upd.get("callback_query")
    if not cb:
        return
    data_str = cb.get("data", "")
    if ":" not in data_str:
        return
    action, order_code = data_str.split(":", 1)
    if action not in ("approve", "reject"):
        return

    msg = await on_decision(action, order_code)
    base = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}"
    async with httpx.AsyncClient(timeout=15.0) as client:
        await client.post(
            f"{base}/answerCallbackQuery",
            json={"callback_query_id": cb["id"], "text": msg[:180], "show_alert": True},
        )
        if cb.get("message"):
            await client.post(
                f"{base}/editMessageCaption",
                json={
                    "chat_id": cb["message"]["chat"]["id"],
                    "message_id": cb["message"]["message_id"],
                    "caption": (cb["message"].get("caption") or "") + f"\n\n[{msg}]",
                },
            )


async def telegram_polling_loop(
    on_decision: Callable[[str, str], Coroutine[Any, Any, str]],
) -> None:
    """Fallback local polling loop when PUBLIC_BASE_URL is not set."""
    if not is_telegram_configured():
        return

    base = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}"
    offset = 0
    async with httpx.AsyncClient(timeout=35.0) as client:
        while True:
            try:
                resp = await client.get(
                    f"{base}/getUpdates",
                    params={"timeout": 25, "offset": offset},
                )
                payload = resp.json()
                for upd in payload.get("result", []):
                    offset = upd["update_id"] + 1
                    await process_telegram_update(upd, on_decision)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.debug("Telegram polling error: %s", exc)
                await asyncio.sleep(5)
