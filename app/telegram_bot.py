from __future__ import annotations

import asyncio
import json
import logging
import re
from pathlib import Path
from typing import Any, Callable, Coroutine

import httpx

from app import database
from app.config import settings

logger = logging.getLogger("almawadda.telegram")

AdminCreateOrderFn = Callable[[str, list[int], str, str, str], Coroutine[Any, Any, str]]
DecisionFn = Callable[[str, str], Coroutine[Any, Any, str]]

CATEGORY_TABS: tuple[tuple[str, str], ...] = (
    ("arabic", "المراجعة الشاملة"),
    ("questions", "1000 + 110 سؤال"),
    ("religion", "التربية الدينية"),
    ("exams", "الامتحانات الشاملة"),
    ("rhetoric", "الظواهر البلاغية"),
    ("revision", "مراجعة ليلة الامتحان"),
)

CATEGORY_SHORT: dict[str, str] = {
    "arabic": "مراجعة",
    "questions": "1000+110",
    "religion": "دينية",
    "exams": "امتحانات",
    "rhetoric": "البلاغة",
    "revision": "ليلة الامتحان",
}

_AR_DIGIT_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_ADMIN_SESSIONS: dict[str, dict[str, Any]] = {}


def is_telegram_configured() -> bool:
    return bool(settings.TELEGRAM_BOT_TOKEN and database.get_all_admin_chat_ids())


def is_admin_chat(chat_id: str | int) -> bool:
    return str(chat_id) in set(database.get_all_admin_chat_ids())


def _normalize_digits(text: str) -> str:
    return (text or "").translate(_AR_DIGIT_TRANS)


def _format_nb_short(nb: dict[str, Any]) -> str:
    cat = nb.get("category") or "arabic"
    grade = nb.get("grade") or ""
    nid = int(nb.get("id", 0))
    if cat == "exams" and nid in (17, 18):
        return f"امتحانات الوزارة+110 ({grade})"
    if cat == "exams" and nid in (29, 30, 31):
        return f"الباقة الامتحانية الشاملة ({grade})"
    if cat == "arabic" and nid in (23, 24, 25):
        return f"المختصرة الشاملة — {grade}"
    return f"{CATEGORY_SHORT.get(cat, cat)} — {grade}"


def _format_nb_button_label(nb: dict[str, Any], selected: bool) -> str:
    mark = "✅" if selected else "☐"
    grade = nb.get("grade") or ""
    cat = nb.get("category") or "arabic"
    nid = int(nb.get("id", 0))
    if cat == "exams" and nid in (17, 18):
        return f"{mark} {grade} (كتاب الوزارة + 110)"
    if cat == "exams" and nid in (29, 30, 31):
        return f"{mark} {grade} (الباقة الامتحانية الشاملة)"
    if cat == "arabic" and nid in (23, 24, 25):
        return f"{mark} {grade} (المختصرة الشاملة — 50 ج)"
    return f"{mark} {grade}"


def _build_catalog_picker_view(session: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    all_nbs = database.list_notebooks()
    by_id = {int(nb["id"]): nb for nb in all_nbs}
    active_cat = session.get("category") or "arabic"
    selected_ids: set[int] = session.setdefault("selected_ids", set())

    selected_nbs = [by_id[nid] for nid in sorted(selected_ids) if nid in by_id]
    cat_title = dict(CATEGORY_TABS).get(active_cat, active_cat)

    lines = ["إنشاء مذكرة جديدة (أدمن)", f"القسم الحالي: {cat_title}", ""]
    if selected_nbs:
        lines.append(f"المختار ({len(selected_nbs)}):")
        for nb in selected_nbs:
            lines.append(f"• {_format_nb_short(nb)}")
    else:
        lines.append("المختار: لم يتم اختيار أي مذكرة بعد.")
    lines.append("")
    lines.append("بدّل بين الأقسام واضغط على المذكرات لاختيار واحدة أو أكثر، ثم اضغط «التالي: الاسم والرقم».")

    rows: list[list[dict[str, str]]] = []
    # Category tabs (2 neat rows: 3 + 2)
    tab_btns = [
        {
            "text": f"• {label}" if key == active_cat else label,
            "callback_data": f"adm:cat:{key}",
        }
        for key, label in CATEGORY_TABS
    ]
    rows.append(tab_btns[:3])
    rows.append(tab_btns[3:])

    # Notebooks in active category
    cat_nbs = [nb for nb in all_nbs if (nb.get("category") or "arabic") == active_cat]
    for nb in cat_nbs:
        nid = int(nb["id"])
        rows.append(
            [
                {
                    "text": _format_nb_button_label(nb, nid in selected_ids),
                    "callback_data": f"adm:tog:{nid}",
                }
            ]
        )

    # Footer actions
    rows.append(
        [
            {"text": "التالي: الاسم والرقم", "callback_data": "adm:next"},
            {"text": "مسح", "callback_data": "adm:clear"},
            {"text": "إلغاء", "callback_data": "adm:cancel"},
        ]
    )

    return "\n".join(lines), {"inline_keyboard": rows}


async def _tg_post(client: httpx.AsyncClient, method: str, payload: dict[str, Any]) -> dict[str, Any]:
    base = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}"
    try:
        resp = await client.post(f"{base}/{method}", json=payload)
        return resp.json()
    except Exception as exc:
        logger.warning("Telegram %s error: %s", method, exc)
        return {"ok": False, "description": str(exc)}


async def configure_telegram_delivery() -> bool:
    """
    If PUBLIC_BASE_URL is configured (production), register Telegram Webhook so only the live
    server handles button presses and commands (preventing local/duplicate instance conflicts).
    Otherwise clear any old webhook so local polling works cleanly.
    """
    if not is_telegram_configured():
        return False

    base = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            await client.post(
                f"{base}/setMyCommands",
                json={
                    "commands": [
                        {"command": "new", "description": "إنشاء مذكرة ورابط تحميل مباشر"},
                        {"command": "admins", "description": "عرض قائمة الأدمنز"},
                        {"command": "myid", "description": "معرفة رقم حسابي (Chat ID)"},
                        {"command": "cancel", "description": "إلغاء العملية الحالية"},
                    ]
                },
            )
            if settings.PUBLIC_BASE_URL:
                webhook_url = f"{settings.PUBLIC_BASE_URL}/api/telegram/webhook"
                resp = await client.post(
                    f"{base}/setWebhook",
                    json={"url": webhook_url, "allowed_updates": ["message", "callback_query"]},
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
    """Verify bot token via getMe and send a live test message to all configured admin chats."""
    admin_ids = database.get_all_admin_chat_ids()
    if not settings.TELEGRAM_BOT_TOKEN or not admin_ids:
        return {"ok": False, "detail": "إعدادات التليجرام غير مكتملة في ملف .env"}

    base = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            me_resp = await client.get(f"{base}/getMe")
            me_data = me_resp.json()
            if not me_data.get("ok"):
                return {"ok": False, "detail": f"توكن البوت غير صالح: {me_data.get('description')}"}

            bot_user = me_data["result"].get("username", "")
            sent_to: list[str] = []
            errors: list[str] = []
            for cid in admin_ids:
                msg_data = await _tg_post(
                    client,
                    "sendMessage",
                    {
                        "chat_id": cid,
                        "text": (
                            f"تم ربط بوت سلسلة المودة بنجاح (@{bot_user}). "
                            "ستصلك إشعارات الطلبات وإيصالات الدفع هنا فوراً.\n"
                            "لإنشاء مذكرة مباشرة أرسل /new"
                        ),
                    },
                )
                if msg_data.get("ok"):
                    sent_to.append(cid)
                else:
                    errors.append(f"{cid}: {msg_data.get('description')}")

            if not sent_to:
                return {
                    "ok": False,
                    "bot_username": bot_user,
                    "detail": (
                        f"البوت صالح (@{bot_user}) لكن تعذر الإرسال ({'; '.join(errors)}). "
                        "تأكد من فتح البوت والضغط على Start."
                    ),
                }
            return {
                "ok": True,
                "bot_username": bot_user,
                "detail": f"تم إرسال رسالة اختبار بنجاح عبر @{bot_user} إلى {len(sent_to)} حساب.",
            }
    except Exception as exc:
        return {"ok": False, "detail": f"تعذر الاتصال بخادم تيليجرام: {exc}"}


async def send_order_notification(
    order: dict[str, Any],
    receipt_path: Path,
    ai_result: dict[str, Any],
) -> bool:
    """Send the receipt photo + AI summary + Approve/Reject inline buttons to all admins."""
    admin_ids = database.get_all_admin_chat_ids()
    if not settings.TELEGRAM_BOT_TOKEN or not admin_ids:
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

    photo_bytes = receipt_path.read_bytes()
    url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendPhoto"
    any_ok = False
    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            for cid in admin_ids:
                try:
                    files = {"photo": (receipt_path.name, photo_bytes, "image/jpeg")}
                    data = {
                        "chat_id": cid,
                        "caption": caption[:1000],
                        "reply_markup": json.dumps(reply_markup, ensure_ascii=False),
                    }
                    resp = await client.post(url, data=data, files=files)
                    if resp.status_code == 200 and resp.json().get("ok"):
                        any_ok = True
                    else:
                        logger.warning("sendPhoto to %s failed: %s", cid, resp.text[:200])
                except Exception as exc:
                    logger.warning("Failed sending photo to %s: %s", cid, exc)
        return any_ok
    except Exception as exc:
        logger.warning("Failed to send Telegram notification: %s", exc)
        return False


async def send_ready_whatsapp_prompt(
    order: dict[str, Any],
    download_links: list[dict[str, Any]],
    whatsapp_url: str | None,
    target_chat_id: str | None = None,
) -> None:
    """Notify admin(s) on Telegram once full PDFs finish generating, with a one-tap WhatsApp button."""
    recipients = [str(target_chat_id)] if target_chat_id else database.get_all_admin_chat_ids()
    if not settings.TELEGRAM_BOT_TOKEN or not recipients:
        return

    order_code = order["order_code"]
    lines = [
        f"جاهز للتسليم — الطلب {order_code}",
        f"الأستاذ: {order['teacher_name']} ({order['phone']})",
        f"السلسلة: {order['series_name']}",
        "",
        "روابط التحميل المباشرة:",
    ]
    for dl in download_links:
        lines.append(f"- {dl['grade']}: {dl['full_url']}")

    kb: list[list[dict[str, str]]] = []
    if whatsapp_url:
        kb.append([{"text": "إرسال الرابط للعميل على واتساب", "url": whatsapp_url}])
    kb.append([{"text": "إنشاء مذكرة جديدة", "callback_data": "adm:start"}])

    text = "\n".join(lines)
    async with httpx.AsyncClient(timeout=15.0) as client:
        for cid in recipients:
            await _tg_post(
                client,
                "sendMessage",
                {
                    "chat_id": cid,
                    "text": text,
                    "reply_markup": {"inline_keyboard": kb},
                },
            )


async def _handle_message_update(
    client: httpx.AsyncClient,
    msg: dict[str, Any],
    on_admin_create_order: AdminCreateOrderFn | None,
) -> None:
    chat = msg.get("chat") or {}
    if "id" not in chat:
        return
    chat_id = str(chat["id"])
    text = (msg.get("text") or "").strip()
    if not text:
        return

    # Extract command ignoring optional @botusername suffix
    parts = text.split()
    cmd = parts[0].split("@")[0].lower() if parts and parts[0].startswith("/") else ""

    if cmd == "/myid":
        await _tg_post(
            client,
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": (
                    f"رقم حسابك (Chat ID) هو:\n{chat_id}\n\n"
                    "أرسله لمدير النظام لإضافتك كأدمن في البوت."
                ),
            },
        )
        return

    if not is_admin_chat(chat_id):
        await _tg_post(
            client,
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": (
                    "عذراً، هذا البوت مخصص لإدارة سلسلة المودة فقط.\n"
                    "لمعرفة رقم حسابك أرسل /myid"
                ),
            },
        )
        return

    if cmd in ("/start", "/new"):
        session: dict[str, Any] = {
            "step": "pick_notebooks",
            "category": "arabic",
            "selected_ids": set(),
        }
        _ADMIN_SESSIONS[chat_id] = session
        picker_text, picker_markup = _build_catalog_picker_view(session)
        await _tg_post(
            client,
            "sendMessage",
            {"chat_id": chat_id, "text": picker_text, "reply_markup": picker_markup},
        )
        return

    if cmd == "/cancel":
        _ADMIN_SESSIONS.pop(chat_id, None)
        await _tg_post(
            client,
            "sendMessage",
            {"chat_id": chat_id, "text": "تم إلغاء العملية الحالية. للبدء من جديد أرسل /new"},
        )
        return

    if cmd == "/admins":
        env_ids = settings.get_env_admin_chat_ids()
        db_rows = database.list_telegram_admins()
        lines = ["قائمة أدمنز البوت:"]
        lines.append("")
        lines.append("الأدمن الرئيسي (ملف .env):")
        for eid in env_ids:
            lines.append(f"• {eid}")
        lines.append("")
        lines.append("الأدمنز المضافون من البوت:")
        if db_rows:
            for row in db_rows:
                lbl = f" ({row['label']})" if row.get("label") else ""
                lines.append(f"• {row['chat_id']}{lbl}")
        else:
            lines.append("• لا يوجد حالياً")
        lines.append("")
        lines.append("لإضافة أدمن جديد:")
        lines.append("1) اطلب منه فتح البوت وإرسال /myid")
        lines.append("2) أرسل هنا: /addadmin رقم_الحساب الاسم_اختياري")
        lines.append("وللحذف أرسل: /removeadmin رقم_الحساب")
        await _tg_post(client, "sendMessage", {"chat_id": chat_id, "text": "\n".join(lines)})
        return

    if cmd == "/addadmin":
        if len(parts) < 2:
            await _tg_post(
                client,
                "sendMessage",
                {
                    "chat_id": chat_id,
                    "text": "طريقة الاستخدام:\n/addadmin 123456789 أحمد (الاسم اختياري)\nاطلب من الشخص إرسال /myid للبوت لمعرفة رقمه.",
                },
            )
            return
        new_cid = _normalize_digits(parts[1]).strip()
        label = " ".join(parts[2:]).strip()[:60]
        if not re.fullmatch(r"-?\d{5,20}", new_cid):
            await _tg_post(
                client,
                "sendMessage",
                {"chat_id": chat_id, "text": "رقم الحساب (Chat ID) غير صالح. يجب أن يكون أرقاماً فقط."},
            )
            return
        added = database.add_telegram_admin(new_cid, label=label, added_by=chat_id)
        if not added:
            await _tg_post(client, "sendMessage", {"chat_id": chat_id, "text": "تعذر إضافة الأدمن."})
            return
        lbl_txt = f" ({label})" if label else ""
        await _tg_post(
            client,
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": f"تمت إضافة الأدمن {new_cid}{lbl_txt} بنجاح. يمكنه الآن استخدام /new واستلام إشعارات الطلبات.",
            },
        )
        # Send welcome message (best-effort in case they haven't pressed Start yet)
        await _tg_post(
            client,
            "sendMessage",
            {
                "chat_id": new_cid,
                "text": "تمت إضافتك كأدمن في بوت سلسلة المودة. أرسل /new لإنشاء مذكرة ورابط تحميل مباشر.",
            },
        )
        return

    if cmd == "/removeadmin":
        if len(parts) < 2:
            await _tg_post(
                client,
                "sendMessage",
                {"chat_id": chat_id, "text": "طريقة الاستخدام:\n/removeadmin 123456789"},
            )
            return
        target_cid = _normalize_digits(parts[1]).strip()
        if target_cid in settings.get_env_admin_chat_ids():
            await _tg_post(
                client,
                "sendMessage",
                {
                    "chat_id": chat_id,
                    "text": "هذا الحساب معرّف كأدمن رئيسي في ملف .env ولا يمكن حذفه من البوت.",
                },
            )
            return
        removed = database.remove_telegram_admin(target_cid)
        if removed:
            _ADMIN_SESSIONS.pop(target_cid, None)
            await _tg_post(
                client,
                "sendMessage",
                {"chat_id": chat_id, "text": f"تم حذف الأدمن {target_cid} بنجاح."},
            )
        else:
            await _tg_post(
                client,
                "sendMessage",
                {"chat_id": chat_id, "text": f"الحساب {target_cid} غير موجود ضمن الأدمنز المضافين."},
            )
        return

    # Ignore unknown slash commands
    if cmd:
        await _tg_post(
            client,
            "sendMessage",
            {"chat_id": chat_id, "text": "أمر غير معروف. استخدم /new لإنشاء مذكرة أو /admins لإدارة الأدمنز."},
        )
        return

    # Handle active wizard text steps
    session = _ADMIN_SESSIONS.get(chat_id)
    if not session:
        return

    step = session.get("step")
    if step == "ask_teacher":
        if len(text) < 2:
            await _tg_post(
                client,
                "sendMessage",
                {"chat_id": chat_id, "text": "اكتب اسم الأستاذ بشكل صحيح (حرفان على الأقل):"},
            )
            return
        session["teacher_name"] = text[:80]
        session["step"] = "ask_series"
        await _tg_post(
            client,
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": "اكتب اسم السلسلة (كما سيظهر على الغلاف والصفحات):",
                "reply_markup": {
                    "inline_keyboard": [
                        [{"text": f"استخدام «{settings.DEFAULT_SERIES_NAME}»", "callback_data": "adm:def_series"}],
                        [{"text": "إلغاء", "callback_data": "adm:cancel"}],
                    ]
                },
            },
        )
        return

    if step == "ask_series":
        if len(text) < 2:
            await _tg_post(
                client,
                "sendMessage",
                {"chat_id": chat_id, "text": "اكتب اسم السلسلة بشكل صحيح (حرفان على الأقل):"},
            )
            return
        session["series_name"] = text[:80]
        session["step"] = "ask_phone"
        await _tg_post(
            client,
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": "اكتب رقم هاتف المدرس (مثال: 01090301110):",
                "reply_markup": {
                    "inline_keyboard": [[{"text": "إلغاء", "callback_data": "adm:cancel"}]]
                },
            },
        )
        return

    if step == "ask_phone":
        digits = re.sub(r"\D+", "", _normalize_digits(text))
        if len(digits) < 6:
            await _tg_post(
                client,
                "sendMessage",
                {"chat_id": chat_id, "text": "رقم الهاتف غير صحيح. اكتب رقماً صالحاً (مثال: 01090301110):"},
            )
            return
        selected_ids = sorted(session.get("selected_ids") or [])
        teacher_name = session.get("teacher_name") or settings.DEFAULT_TEACHER_NAME
        series_name = session.get("series_name") or settings.DEFAULT_SERIES_NAME
        _ADMIN_SESSIONS.pop(chat_id, None)

        if not selected_ids or on_admin_create_order is None:
            await _tg_post(
                client,
                "sendMessage",
                {"chat_id": chat_id, "text": "تعذر إنشاء الطلب. أرسل /new للمحاولة من جديد."},
            )
            return

        order_code = await on_admin_create_order(chat_id, selected_ids, teacher_name, series_name, text[:30])
        await _tg_post(
            client,
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": (
                    f"جاري تجهيز المذكرات الآن (كود الطلب {order_code})...\n"
                    "سيصلك رابط التحميل المباشر خلال ثوانٍ."
                ),
                "reply_markup": {
                    "inline_keyboard": [[{"text": "إنشاء مذكرة جديدة", "callback_data": "adm:start"}]]
                },
            },
        )


async def _handle_callback_update(
    client: httpx.AsyncClient,
    cb: dict[str, Any],
    on_decision: DecisionFn,
    on_admin_create_order: AdminCreateOrderFn | None,
) -> None:
    cb_id = cb["id"]
    msg_obj = cb.get("message") or {}
    chat_id = str((msg_obj.get("chat") or {}).get("id") or (cb.get("from") or {}).get("id") or "")
    msg_id = msg_obj.get("message_id")
    data_str = cb.get("data", "")

    if not is_admin_chat(chat_id):
        await _tg_post(
            client,
            "answerCallbackQuery",
            {"callback_query_id": cb_id, "text": "غير مصرح لك بهذا الإجراء.", "show_alert": True},
        )
        return

    # Existing order approval/rejection callbacks
    if data_str.startswith("approve:") or data_str.startswith("reject:"):
        action, order_code = data_str.split(":", 1)
        msg = await on_decision(action, order_code)
        await _tg_post(
            client,
            "answerCallbackQuery",
            {"callback_query_id": cb_id, "text": msg[:180], "show_alert": True},
        )
        if msg_id is not None:
            await _tg_post(
                client,
                "editMessageCaption",
                {
                    "chat_id": chat_id,
                    "message_id": msg_id,
                    "caption": (msg_obj.get("caption") or "") + f"\n\n[{msg}]",
                },
            )
        return

    if not data_str.startswith("adm:"):
        return

    parts = data_str.split(":")
    action = parts[1] if len(parts) > 1 else ""
    arg = parts[2] if len(parts) > 2 else ""

    if action == "start":
        session = {
            "step": "pick_notebooks",
            "category": "arabic",
            "selected_ids": set(),
        }
        _ADMIN_SESSIONS[chat_id] = session
        picker_text, picker_markup = _build_catalog_picker_view(session)
        await _tg_post(client, "answerCallbackQuery", {"callback_query_id": cb_id})
        await _tg_post(
            client,
            "sendMessage",
            {"chat_id": chat_id, "text": picker_text, "reply_markup": picker_markup},
        )
        return

    if action == "cancel":
        _ADMIN_SESSIONS.pop(chat_id, None)
        await _tg_post(client, "answerCallbackQuery", {"callback_query_id": cb_id, "text": "تم الإلغاء"})
        if msg_id is not None:
            await _tg_post(
                client,
                "editMessageText",
                {"chat_id": chat_id, "message_id": msg_id, "text": "تم إلغاء إنشاء الطلب."},
            )
        return

    session = _ADMIN_SESSIONS.get(chat_id)
    if not session:
        await _tg_post(
            client,
            "answerCallbackQuery",
            {"callback_query_id": cb_id, "text": "انتهت الجلسة — أرسل /new للبدء من جديد.", "show_alert": True},
        )
        return

    if action == "cat" and arg in dict(CATEGORY_TABS):
        session["category"] = arg
        picker_text, picker_markup = _build_catalog_picker_view(session)
        await _tg_post(client, "answerCallbackQuery", {"callback_query_id": cb_id})
        if msg_id is not None:
            await _tg_post(
                client,
                "editMessageText",
                {
                    "chat_id": chat_id,
                    "message_id": msg_id,
                    "text": picker_text,
                    "reply_markup": picker_markup,
                },
            )
        return

    if action == "tog" and arg.isdigit():
        nid = int(arg)
        sel: set[int] = session.setdefault("selected_ids", set())
        if nid in sel:
            sel.remove(nid)
        else:
            sel.add(nid)
        picker_text, picker_markup = _build_catalog_picker_view(session)
        await _tg_post(client, "answerCallbackQuery", {"callback_query_id": cb_id})
        if msg_id is not None:
            await _tg_post(
                client,
                "editMessageText",
                {
                    "chat_id": chat_id,
                    "message_id": msg_id,
                    "text": picker_text,
                    "reply_markup": picker_markup,
                },
            )
        return

    if action == "clear":
        session["selected_ids"] = set()
        picker_text, picker_markup = _build_catalog_picker_view(session)
        await _tg_post(client, "answerCallbackQuery", {"callback_query_id": cb_id, "text": "تم مسح الاختيارات"})
        if msg_id is not None:
            await _tg_post(
                client,
                "editMessageText",
                {
                    "chat_id": chat_id,
                    "message_id": msg_id,
                    "text": picker_text,
                    "reply_markup": picker_markup,
                },
            )
        return

    if action == "next":
        sel = session.get("selected_ids") or set()
        if not sel:
            await _tg_post(
                client,
                "answerCallbackQuery",
                {"callback_query_id": cb_id, "text": "اختر مذكرة واحدة على الأقل أولاً", "show_alert": True},
            )
            return
        by_id = {int(nb["id"]): nb for nb in database.list_notebooks()}
        summary = "\n".join(f"• {_format_nb_short(by_id[nid])}" for nid in sorted(sel) if nid in by_id)
        session["step"] = "ask_teacher"
        await _tg_post(client, "answerCallbackQuery", {"callback_query_id": cb_id})
        if msg_id is not None:
            await _tg_post(
                client,
                "editMessageText",
                {
                    "chat_id": chat_id,
                    "message_id": msg_id,
                    "text": f"تم اختيار ({len(sel)}):\n{summary}",
                },
            )
        await _tg_post(
            client,
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": "اكتب اسم الأستاذ (كما سيظهر على الغلاف والصفحات):",
                "reply_markup": {
                    "inline_keyboard": [[{"text": "إلغاء", "callback_data": "adm:cancel"}]]
                },
            },
        )
        return

    if action == "def_series":
        if session.get("step") != "ask_series":
            await _tg_post(client, "answerCallbackQuery", {"callback_query_id": cb_id})
            return
        session["series_name"] = settings.DEFAULT_SERIES_NAME
        session["step"] = "ask_phone"
        await _tg_post(client, "answerCallbackQuery", {"callback_query_id": cb_id})
        if msg_id is not None:
            await _tg_post(
                client,
                "editMessageText",
                {
                    "chat_id": chat_id,
                    "message_id": msg_id,
                    "text": f"اسم السلسلة: {settings.DEFAULT_SERIES_NAME}",
                },
            )
        await _tg_post(
            client,
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": "اكتب رقم هاتف المدرس (مثال: 01090301110):",
                "reply_markup": {
                    "inline_keyboard": [[{"text": "إلغاء", "callback_data": "adm:cancel"}]]
                },
            },
        )


async def process_telegram_update(
    upd: dict[str, Any],
    on_decision: DecisionFn,
    on_admin_create_order: AdminCreateOrderFn | None = None,
) -> None:
    if not settings.TELEGRAM_BOT_TOKEN:
        return
    async with httpx.AsyncClient(timeout=15.0) as client:
        if "message" in upd and upd["message"]:
            await _handle_message_update(client, upd["message"], on_admin_create_order)
        elif "callback_query" in upd and upd["callback_query"]:
            await _handle_callback_update(client, upd["callback_query"], on_decision, on_admin_create_order)


async def telegram_polling_loop(
    on_decision: DecisionFn,
    on_admin_create_order: AdminCreateOrderFn | None = None,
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
                    params={
                        "timeout": 25,
                        "offset": offset,
                        "allowed_updates": json.dumps(["message", "callback_query"]),
                    },
                )
                payload = resp.json()
                for upd in payload.get("result", []):
                    offset = upd["update_id"] + 1
                    await process_telegram_update(upd, on_decision, on_admin_create_order)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.debug("Telegram polling error: %s", exc)
                await asyncio.sleep(5)
