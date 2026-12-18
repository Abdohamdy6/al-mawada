from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any, Callable, Coroutine

import httpx

from app.config import settings

logger = logging.getLogger("almawadda.telegram")


def is_telegram_configured() -> bool:
    return bool(settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_ADMIN_CHAT_ID)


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
    caption = (
        f"طلب جديد — سلسلة المودة\n"
        f"كود الطلب: {order_code}\n"
        f"المذكرة: {order.get('notebook_grade', '')}\n"
        f"المدرس: {order['teacher_name']}\n"
        f"اسم السلسلة: {order['series_name']}\n"
        f"الهاتف: {order['phone']}\n"
        f"المبلغ المطلوب: {order['amount']} ج.م\n"
        f"--- فحص AI ---\n"
        f"المبلغ المقروء: {ai_result.get('amount')}\n"
        f"رقم المرجع: {ai_result.get('reference_number') or 'غير متاح'}\n"
        f"ملاحظة: {ai_result.get('notes', '')}"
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
                    "reply_markup": __import__("json").dumps(reply_markup, ensure_ascii=False),
                }
                resp = await client.post(url, data=data, files=files)
                resp.raise_for_status()
        return True
    except Exception as exc:
        logger.warning("Failed to send Telegram notification: %s", exc)
        return False


async def telegram_polling_loop(
    on_decision: Callable[[str, str], Coroutine[Any, Any, str]],
) -> None:
    """
    Lightweight local polling loop for Telegram InlineKeyboard callbacks
    (so approvals work locally without ngrok or a public webhook).
    """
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
                    cb = upd.get("callback_query")
                    if not cb:
                        continue
                    data_str = cb.get("data", "")
                    if ":" not in data_str:
                        continue
                    action, order_code = data_str.split(":", 1)
                    if action not in ("approve", "reject"):
                        continue
                    msg = await on_decision(action, order_code)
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
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.debug("Telegram polling error: %s", exc)
                await asyncio.sleep(5)
