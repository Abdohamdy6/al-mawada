from __future__ import annotations

import os
import re
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)


class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "سلسلة المودة")
    DEMO_MODE: bool = os.getenv("DEMO_MODE", "true").lower() in ("1", "true", "yes")

    # Default customization identity
    DEFAULT_TEACHER_NAME: str = os.getenv("DEFAULT_TEACHER_NAME", "أستاذ / حمدي مريم")
    DEFAULT_SERIES_NAME: str = os.getenv("DEFAULT_SERIES_NAME", "سلسلة المودة")
    DEFAULT_PHONE: str = os.getenv("DEFAULT_PHONE", "01090301110")

    # InstaPay & Vodafone Cash details shown to customers
    INSTAPAY_HANDLE: str = os.getenv("INSTAPAY_HANDLE", "hamdymariam@instapay")
    INSTAPAY_PHONE: str = os.getenv("INSTAPAY_PHONE", "01090301110")
    INSTAPAY_RECIPIENT: str = os.getenv("INSTAPAY_RECIPIENT", "أستاذ / حمدي مريم — سلسلة المودة")
    INSTAPAY_URL: str = os.getenv("INSTAPAY_URL", "https://ipn.eg/S/hamdymariam/instapay/5yi6Hv")

    VODAFONE_CASH_PHONE: str = os.getenv("VODAFONE_CASH_PHONE", "01090301110")
    VODAFONE_CASH_URL: str = os.getenv("VODAFONE_CASH_URL", "http://vf.eg/vfcash?id=mt&qrId=zanUWx")

    # Gemini Vision API for receipt verification
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    # Public site URL (used for Telegram Webhook & WhatsApp download links in production)
    PUBLIC_BASE_URL: str = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")

    # Telegram Bot for instant hybrid approval (supports comma-separated IDs)
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    TELEGRAM_ADMIN_CHAT_ID: str = os.getenv("TELEGRAM_ADMIN_CHAT_ID", "").strip()
    TELEGRAM_ADMIN_CHAT_IDS: str = os.getenv("TELEGRAM_ADMIN_CHAT_IDS", "").strip()

    def get_env_admin_chat_ids(self) -> list[str]:
        raw = f"{self.TELEGRAM_ADMIN_CHAT_ID},{self.TELEGRAM_ADMIN_CHAT_IDS}"
        seen: set[str] = set()
        out: list[str] = []
        for part in re.split(r"[,;\s]+", raw):
            cid = part.strip()
            if cid and cid not in seen:
                seen.add(cid)
                out.append(cid)
        return out

    # Optional WhatsApp Cloud API (Meta) for automatic download link delivery
    WHATSAPP_ACCESS_TOKEN: str = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    WHATSAPP_PHONE_NUMBER_ID: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()

    # Local admin dashboard password
    ADMIN_PIN: str = os.getenv("ADMIN_PIN", "1234").strip()

    # Notebook prices in EGP & 3-notebook bundle discount
    PRICE_NOTEBOOK_1: int = int(os.getenv("PRICE_NOTEBOOK_1", "100"))
    PRICE_NOTEBOOK_2: int = int(os.getenv("PRICE_NOTEBOOK_2", "100"))
    PRICE_NOTEBOOK_3: int = int(os.getenv("PRICE_NOTEBOOK_3", "100"))
    BUNDLE_3_PRICE: int = int(os.getenv("BUNDLE_3_PRICE", "280"))

    # Download security (0 = unlimited downloads, 168 hours = 7 days)
    MAX_DOWNLOADS: int = int(os.getenv("MAX_DOWNLOADS", "0"))
    DOWNLOAD_TTL_HOURS: int = int(os.getenv("DOWNLOAD_TTL_HOURS", "168"))


settings = Settings()
