from __future__ import annotations

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.config import settings

DB_PATH = Path(__file__).resolve().parent / "data" / "almawadda.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS notebooks (
                id INTEGER PRIMARY KEY,
                category TEXT NOT NULL DEFAULT 'arabic',
                title TEXT NOT NULL,
                grade TEXT NOT NULL,
                term TEXT NOT NULL,
                pages_count INTEGER NOT NULL,
                price INTEGER NOT NULL,
                description TEXT NOT NULL,
                highlights_json TEXT NOT NULL,
                cover_url TEXT NOT NULL,
                inner_url TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_code TEXT UNIQUE NOT NULL,
                notebook_id INTEGER NOT NULL,
                notebook_ids_json TEXT,
                teacher_name TEXT NOT NULL,
                series_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                watermark_text TEXT NOT NULL,
                watermark_opacity REAL NOT NULL DEFAULT 0.14,
                amount INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending_payment',
                receipt_path TEXT,
                ai_result_json TEXT,
                instapay_ref TEXT,
                admin_note TEXT,
                download_token TEXT UNIQUE,
                download_count INTEGER NOT NULL DEFAULT 0,
                max_downloads INTEGER NOT NULL DEFAULT 0,
                expires_at TEXT,
                output_pdf_path TEXT,
                output_files_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(notebook_id) REFERENCES notebooks(id)
            );

            CREATE TABLE IF NOT EXISTS used_references (
                instapay_ref TEXT PRIMARY KEY,
                order_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(order_id) REFERENCES orders(id)
            );

            CREATE TABLE IF NOT EXISTS used_receipt_hashes (
                sha256 TEXT PRIMARY KEY,
                dhash TEXT NOT NULL,
                order_code TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS telegram_admins (
                chat_id TEXT PRIMARY KEY,
                label TEXT NOT NULL DEFAULT '',
                added_by TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )

        nb_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(notebooks)").fetchall()
        }
        if "category" not in nb_cols:
            conn.execute("ALTER TABLE notebooks ADD COLUMN category TEXT NOT NULL DEFAULT 'arabic'")

        # Safe migration for existing DB created before multi-notebook support
        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(orders)").fetchall()
        }
        if "notebook_ids_json" not in cols:
            conn.execute("ALTER TABLE orders ADD COLUMN notebook_ids_json TEXT")
        if "output_files_json" not in cols:
            conn.execute("ALTER TABLE orders ADD COLUMN output_files_json TEXT")

        seed_rows = [
            (
                1,
                "arabic",
                "المراجعة الشاملة — لغة عربية",
                "الصف الأول الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                93,
                settings.PRICE_NOTEBOOK_1,
                "شرح وتدريبات المنهج كامل + بنك 100 سؤال + 15 نموذجاً بالإجابة.",
                json.dumps(
                    [
                        "93 صفحة للطباعة وجهاً وظهرًا",
                        "15 نموذجاً امتحانياً بنموذج الإجابة",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_1_cover.jpg",
                "/media/static/nb_1_inner.jpg",
            ),
            (
                2,
                "arabic",
                "المراجعة الشاملة — لغة عربية",
                "الصف الثاني الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                133,
                settings.PRICE_NOTEBOOK_2,
                "نصوص كتاب الوزارة مشكّلة + 15 سؤالاً لكل فقرة + بنوك نحو وإجابة.",
                json.dumps(
                    [
                        "133 صفحة بتشكيل كامل للنصوص",
                        "نموذج إجابة شامل في النهاية",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_2_cover.jpg",
                "/media/static/nb_2_inner.jpg",
            ),
            (
                3,
                "arabic",
                "المراجعة الشاملة — لغة عربية",
                "الصف الثالث الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                138,
                settings.PRICE_NOTEBOOK_3,
                "تغطية الوحدات + 300 سؤال + 10 نماذج بوكلت بالإجابة النموذجية.",
                json.dumps(
                    [
                        "138 صفحة بمواصفات الشهادة الإعدادية",
                        "10 نماذج بوكلت بنموذج الإجابة",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_3_cover.jpg",
                "/media/static/nb_3_inner.jpg",
            ),
            (
                4,
                "questions",
                "باقة 1000 + 110 سؤال",
                "الصف الأول الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                48,
                50,
                "ملفان معاً: بنك الـ 1000 سؤال الشامل + مذكرة الـ 110 سؤال نحو وإملاء بالإجابات.",
                json.dumps(
                    [
                        "ملف 1000 سؤال (41 ص) + ملف 110 سؤال (7 ص)",
                        "تشمل الملفين معاً بسعر 50 ج.م",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_4_cover.jpg",
                "/media/static/nb_4_inner.jpg",
            ),
            (
                5,
                "questions",
                "باقة 1000 + 110 سؤال",
                "الصف الثاني الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                49,
                50,
                "ملفان معاً: بنك الـ 1000 سؤال الشامل + مذكرة الـ 110 سؤال نحو وإملاء بالإجابات.",
                json.dumps(
                    [
                        "ملف 1000 سؤال (41 ص) + ملف 110 سؤال (8 ص)",
                        "تشمل الملفين معاً بسعر 50 ج.م",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_5_cover.jpg",
                "/media/static/nb_5_inner.jpg",
            ),
            (
                6,
                "questions",
                "باقة 1000 + 110 سؤال",
                "الصف الثالث الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                49,
                50,
                "ملفان معاً: بنك الـ 1000 سؤال الشامل + مذكرة الـ 110 سؤال نحو وإملاء بالإجابات.",
                json.dumps(
                    [
                        "ملف 1000 سؤال (41 ص) + ملف 110 سؤال (8 ص)",
                        "تشمل الملفين معاً بسعر 50 ج.م",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_6_cover.jpg",
                "/media/static/nb_6_inner.jpg",
            ),
            (
                7,
                "religion",
                "التربية الدينية الإسلامية",
                "الصف الأول الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                51,
                50,
                "المذكرة الشاملة (س و ج) + 443 تدريباً + 5 امتحانات شاملة بالإجابات.",
                json.dumps(
                    [
                        "51 صفحة للمنهج المطور كاملاً",
                        "5 امتحانات شاملة بنماذج الإجابة",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_7_cover.jpg",
                "/media/static/nb_7_inner.jpg",
            ),
            (
                8,
                "religion",
                "التربية الدينية الإسلامية",
                "الصف الثاني الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                51,
                50,
                "المذكرة الشاملة (س و ج) + 653 تدريباً + 5 امتحانات شاملة بالإجابات.",
                json.dumps(
                    [
                        "51 صفحة للمنهج المطور كاملاً",
                        "5 امتحانات شاملة بنماذج الإجابة",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_8_cover.jpg",
                "/media/static/nb_8_inner.jpg",
            ),
            (
                9,
                "religion",
                "التربية الدينية الإسلامية",
                "الصف الثالث الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                51,
                50,
                "المذكرة الشاملة (س و ج) + تدريبات بعد كل درس + 5 امتحانات بالإجابات.",
                json.dumps(
                    [
                        "51 صفحة وفق مواصفات الشهادة الإعدادية",
                        "5 امتحانات شاملة بنماذج الإجابة",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_9_cover.jpg",
                "/media/static/nb_9_inner.jpg",
            ),
            (
                10,
                "arabic",
                "المراجعة الشاملة — لغة عربية",
                "الصف السادس الابتدائي",
                "الفصل الدراسي الأول 2026 / 2027",
                128,
                100,
                "شرح وتدريبات المنهج المطور + 300 سؤال مراجعة + 25 اختباراً وامتحاناً بالإجابة النموذجية.",
                json.dumps(
                    [
                        "128 صفحة طباعة وجهاً وظهراً",
                        "25 اختباراً وامتحاناً بنموذج إجابة كامل",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_10_cover.jpg",
                "/media/static/nb_10_inner.jpg",
            ),
            (
                11,
                "exams",
                "الامتحانات الشاملة — لغة عربية",
                "الصف الأول الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                61,
                50,
                "20 امتحاناً شاملاً مطابقاً للمواصفات بنظام البوكلت + 20 نموذج إجابة تفصيلياً.",
                json.dumps(
                    [
                        "20 امتحاناً شاملاً بجميع فروع المنهج",
                        "20 نموذج إجابة كاملاً في نهاية الملف",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_11_cover.jpg",
                "/media/static/nb_11_inner.jpg",
            ),
            (
                12,
                "exams",
                "الامتحانات الشاملة — لغة عربية",
                "الصف الثاني الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                61,
                50,
                "20 امتحاناً شاملاً مطابقاً للمواصفات بنظام البوكلت + 20 نموذج إجابة تفصيلياً.",
                json.dumps(
                    [
                        "20 امتحاناً شاملاً بجميع فروع المنهج",
                        "20 نموذج إجابة كاملاً في نهاية الملف",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_12_cover.jpg",
                "/media/static/nb_12_inner.jpg",
            ),
            (
                13,
                "exams",
                "الامتحانات الشاملة — لغة عربية",
                "الصف الثالث الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                72,
                50,
                "20 نموذج امتحان بوكلت + 8 اختبارات استرشادية + ملحق الإجابات النموذجية المضغوط.",
                json.dumps(
                    [
                        "28 امتحاناً (20 نموذجاً + 8 اختبارات استرشادية)",
                        "ملحق الإجابات النموذجية في نهاية المذكرة",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_13_cover.jpg",
                "/media/static/nb_13_inner.jpg",
            ),
            (
                14,
                "arabic",
                "المراجعة الشاملة — لغة عربية",
                "الصف الرابع الابتدائي",
                "الفصل الدراسي الأول 2026 / 2027",
                99,
                100,
                "شرح وتدريبات المنهج كامل + بنوك أسئلة على كل وحدة + نماذج امتحانات بالإجابة.",
                json.dumps(
                    [
                        "99 صفحة من كتاب الوزارة والتقييمات",
                        "مراجعة شاملة ونماذج امتحانات بالإجابة",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_14_cover.jpg",
                "/media/static/nb_14_inner.jpg",
            ),
            (
                15,
                "arabic",
                "المراجعة الشاملة — لغة عربية",
                "الصف الخامس الابتدائي",
                "الفصل الدراسي الأول 2026 / 2027",
                96,
                100,
                "المراجعة الشاملة لنصوص المنهج + بنوك أسئلة لكل وحدة + 10 نماذج نهائية بالإجابة.",
                json.dumps(
                    [
                        "96 صفحة بتشكيل كامل وتنسيق للطباعة",
                        "10 نماذج نهائية بنموذج الإجابة الشامل",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_15_cover.jpg",
                "/media/static/nb_15_inner.jpg",
            ),
            (
                16,
                "religion",
                "التربية الدينية الإسلامية",
                "الصف الخامس الابتدائي",
                "الفصل الدراسي الأول 2026 / 2027",
                45,
                50,
                "شرح وتدريبات كتاب المدرسة (س و ج) + 300 سؤال متنوع + 10 اختبارات شاملة بالإجابة.",
                json.dumps(
                    [
                        "45 صفحة شاملة الوحدات الثلاث",
                        "10 اختبارات شاملة بنموذج الإجابة الكامل",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_16_cover.jpg",
                "/media/static/nb_16_inner.jpg",
            ),
            (
                17,
                "exams",
                "عرض امتحانات كتاب الوزارة + 110 سؤال",
                "الصف الأول الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                57,
                50,
                "ملفان معاً: 20 اختباراً نهائياً من الدروس الأصلية بكتاب الوزارة بالإجابة + مذكرة الـ 110 سؤال نحو وإملاء.",
                json.dumps(
                    [
                        "ملف 20 امتحاناً نهائياً (50 ص) + ملف 110 سؤال (7 ص)",
                        "عرض خاص: الملفان معاً بسعر 50 ج.م",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_17_cover.jpg",
                "/media/static/nb_17_inner.jpg",
            ),
            (
                18,
                "exams",
                "عرض امتحانات كتاب الوزارة + 110 سؤال",
                "الصف الثاني الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                58,
                50,
                "ملفان معاً: 20 نموذج امتحان نهائي لنصف العام بالإجابة النموذجية + مذكرة الـ 110 سؤال نحو وإملاء.",
                json.dumps(
                    [
                        "ملف 20 امتحاناً نهائياً (50 ص) + ملف 110 سؤال (8 ص)",
                        "عرض خاص: الملفان معاً بسعر 50 ج.م",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_18_cover.jpg",
                "/media/static/nb_18_inner.jpg",
            ),
            (
                19,
                "rhetoric",
                "الظواهر البلاغية — لغة عربية",
                "الصف الأول الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                27,
                50,
                "شرح وافٍ بأمثلة من دروس المنهج + 100 سؤال اختيار + 50 صح وخطأ + تدريبات النصوص الشعرية بالإجابة.",
                json.dumps(
                    [
                        "27 صفحة شاملة شرح وتدريبات الظواهر البلاغية",
                        "150 سؤالاً وتدريبات النصوص الشعرية بنموذج الإجابة",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_19_cover.jpg",
                "/media/static/nb_19_inner.jpg",
            ),
            (
                20,
                "rhetoric",
                "الظواهر البلاغية — لغة عربية",
                "الصف الثاني الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                24,
                50,
                "شرح وافٍ بأمثلة من دروس المنهج + 100 سؤال اختيار + 50 صح وخطأ + تدريبات النصوص الشعرية بالإجابة.",
                json.dumps(
                    [
                        "24 صفحة شاملة شرح وتدريبات الظواهر البلاغية",
                        "150 سؤالاً وتدريبات النصوص الشعرية بنموذج الإجابة",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_20_cover.jpg",
                "/media/static/nb_20_inner.jpg",
            ),
            (
                21,
                "rhetoric",
                "الظواهر البلاغية — لغة عربية",
                "الصف الثالث الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                27,
                50,
                "شرح وافٍ بأمثلة من المنهج + 100 سؤال اختيار + 50 صواب وخطأ + 6 صفحات تطبيقات شعرية بالإجابة.",
                json.dumps(
                    [
                        "27 صفحة مطابقة لكتاب الوزارة — الشهادة الإعدادية",
                        "150 سؤالاً + تطبيقات النصوص الشعرية بنموذج الإجابة",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_21_cover.jpg",
                "/media/static/nb_21_inner.jpg",
            ),
            (
                22,
                "religion",
                "التربية الدينية الإسلامية",
                "الصف الرابع الابتدائي",
                "الفصل الدراسي الأول 2026 / 2027",
                94,
                50,
                "شرح شامل (س و ج) لـ 21 درساً + 54 سؤالاً لكل درس + 20 اختباراً شاملاً بالإجابة النموذجية.",
                json.dumps(
                    [
                        "94 صفحة شاملة الوحدات الثلاث بتلوين الآيات والأحاديث",
                        "20 اختباراً متكاملاً وشاملاً مع الإجابة النموذجية",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_22_cover.jpg",
                "/media/static/nb_22_inner.jpg",
            ),
            (
                23,
                "arabic",
                "المذكرة المختصرة الشاملة — لغة عربية",
                "الصف الأول الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                70,
                50,
                "ملخص كل درس في 10 سطور + أهم 10 كلمات + 50 سؤالاً لكل درس + 8 امتحانات بالإجابة.",
                json.dumps(
                    [
                        "70 صفحة مركّزة ومختصرة شاملة جميع الدروس",
                        "3 امتحانات وحدات + 5 امتحانات نهائية بنموذج الإجابة",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_23_cover.jpg",
                "/media/static/nb_23_inner.jpg",
            ),
            (
                24,
                "arabic",
                "المذكرة المختصرة الشاملة — لغة عربية",
                "الصف الثاني الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                77,
                50,
                "ملخصات مركّزة للوحدات الثلاث (12 درساً) + مفردات + 60 سؤالاً لكل درس + 8 امتحانات بالإجابة.",
                json.dumps(
                    [
                        "77 صفحة بتمييز مواطن الجمال باللون الأحمر",
                        "3 اختبارات وحدات + 5 نماذج شاملة مع ملحق الإجابات",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_24_cover.jpg",
                "/media/static/nb_24_inner.jpg",
            ),
            (
                25,
                "arabic",
                "المذكرة المختصرة الشاملة لكتاب الوزارة — لغة عربية",
                "الصف الثالث الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                98,
                50,
                "تلخيص كل درس في 10 سطور + مفردات + 70 سؤالاً لكل درس + نحو + 20 نموذجاً واختباراً بالإجابة.",
                json.dumps(
                    [
                        "98 صفحة شاملة النحو و15 نموذجاً استرشادياً + 5 اختبارات",
                        "مواطن الجمال مميزة بالأحمر مع ملحق إجابات مضغوط",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_25_cover.jpg",
                "/media/static/nb_25_inner.jpg",
            ),
            (
                26,
                "religion",
                "التربية الدينية الإسلامية",
                "الصف السادس الابتدائي",
                "الفصل الدراسي الأول 2026 / 2027",
                64,
                50,
                "شرح وافٍ (س و ج — 13 سؤالاً لكل درس) + تدريبات متنوعة + 8 اختبارات بالإجابة النموذجية.",
                json.dumps(
                    [
                        "64 صفحة شاملة الوحدات الثلاث بتدريبات عقب كل درس",
                        "3 اختبارات وحدات + 5 اختبارات نهائية مع نموذج الإجابة",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_26_cover.jpg",
                "/media/static/nb_26_inner.jpg",
            ),
            (
                27,
                "revision",
                "مراجعة ليلة الامتحان — لغة عربية",
                "الصف الأول الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                32,
                50,
                "ملخص المنهج كاملاً في 20 صفحة مركّزة + قواعد النحو والإملاء والتعبير + 5 اختبارات شاملة بنصوص الاستماع.",
                json.dumps(
                    [
                        "32 صفحة مركّزة 100% من الدروس المقررة بكتاب الوزارة",
                        "5 اختبارات شاملة (وش وظهر) + ملحق نصوص الاستماع",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_27_cover.jpg",
                "/media/static/nb_27_inner.jpg",
            ),
            (
                28,
                "revision",
                "مراجعة ليلة الامتحان الشاملة — لغة عربية",
                "الصف الثاني الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                32,
                50,
                "ملخص الوحدات الثلاث + بنك الظواهر البلاغية وقطع النحو المجابة + 5 اختبارات شاملة بملحق الاستماع.",
                json.dumps(
                    [
                        "32 صفحة شاملة الوحدات الثلاث وبنك النحو والبلاغة",
                        "5 اختبارات شاملة منقولة نصاً من كتاب المدرسة",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_28_cover.jpg",
                "/media/static/nb_28_inner.jpg",
            ),
            (
                29,
                "exams",
                "الباقة الامتحانية الشاملة",
                "الصف الأول الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                80,
                50,
                "4 ملفات كاملة: مراجعة ليلة الامتحان (22 صفحة) + 20 امتحاناً نهائياً بالإجابة (50 صفحة) + امتحان 100 سؤال + مراجعة النحو (150 سؤالاً).",
                json.dumps(
                    [
                        "باقة كاملة من 4 ملفات (80 صفحة) شاملة المنهج والنحو",
                        "مراجعة ليلة الامتحان + 20 امتحاناً نهائياً + 100 سؤال + 150 نحو",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_29_cover.jpg",
                "/media/static/nb_29_inner.jpg",
            ),
            (
                30,
                "exams",
                "الباقة الامتحانية الشاملة",
                "الصف الثاني الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                67,
                50,
                "3 ملفات كاملة: مراجعة ليلة الامتحان (22 صفحة) + نماذج نصف العام (20 اختباراً، 41 صفحة) + مراجعة النحو الشاملة (170 سؤالاً).",
                json.dumps(
                    [
                        "باقة كاملة من 3 ملفات (67 صفحة) جاهزة للطباعة",
                        "مراجعة ليلة الامتحان + 20 اختباراً + 170 سؤال نحو",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_30_cover.jpg",
                "/media/static/nb_30_inner.jpg",
            ),
            (
                31,
                "exams",
                "الباقة الامتحانية الشاملة",
                "الصف الثالث الإعدادي",
                "الفصل الدراسي الأول 2026 / 2027",
                8,
                50,
                "ملفان كاملان: امتحان مضاعف شامل وفق نماذج الوزارة الاسترشادية (4 صفحات) + مراجعة النحو (النماذج الاسترشادية و50 سؤالاً تراكمياً).",
                json.dumps(
                    [
                        "ملفان مركّزان (8 صفحات) مطابقة لمواصفات الشهادة الإعدادية",
                        "امتحان مضاعف شامل + مراجعة النحو الشاملة والتراكمية",
                    ],
                    ensure_ascii=False,
                ),
                "/media/static/nb_31_cover.jpg",
                "/media/static/nb_31_inner.jpg",
            ),
        ]

        for row in seed_rows:
            conn.execute(
                """
                INSERT INTO notebooks (
                    id, category, title, grade, term, pages_count, price,
                    description, highlights_json, cover_url, inner_url
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    category = excluded.category,
                    title = excluded.title,
                    grade = excluded.grade,
                    term = excluded.term,
                    pages_count = excluded.pages_count,
                    price = excluded.price,
                    description = excluded.description,
                    highlights_json = excluded.highlights_json,
                    cover_url = excluded.cover_url,
                    inner_url = excluded.inner_url
                """,
                row,
            )

        # Ensure all existing/old links have unlimited downloads and 7-day (168h) validity
        conn.execute("UPDATE orders SET max_downloads = 0 WHERE max_downloads != 0")
        min_ttl = timedelta(hours=max(168, int(settings.DOWNLOAD_TTL_HOURS)))
        now_dt = datetime.now(timezone.utc)
        approved_rows = conn.execute(
            "SELECT id, expires_at, updated_at, created_at FROM orders WHERE status = 'approved' AND download_token IS NOT NULL"
        ).fetchall()
        for ar in approved_rows:
            base_dt = _parse_iso_utc(ar["updated_at"]) or _parse_iso_utc(ar["created_at"]) or now_dt
            min_exp = base_dt + min_ttl
            cur_exp = _parse_iso_utc(ar["expires_at"])
            if cur_exp is None or cur_exp < min_exp:
                conn.execute(
                    "UPDATE orders SET expires_at = ? WHERE id = ?",
                    (min_exp.isoformat(), ar["id"]),
                )


def _parse_iso_utc(val: str | None) -> datetime | None:
    if not val:
        return None
    try:
        dt = datetime.fromisoformat(val)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def list_notebooks() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM notebooks ORDER BY id ASC").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["highlights"] = json.loads(d.pop("highlights_json"))
            out.append(d)
        return out


def get_admin_stats() -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_orders,
                SUM(CASE WHEN status IN ('awaiting_admin', 'generating') THEN 1 ELSE 0 END) AS awaiting_admin,
                SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) AS approved_orders,
                SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) AS rejected_orders,
                SUM(CASE WHEN status = 'pending_payment' THEN 1 ELSE 0 END) AS pending_payment,
                COALESCE(SUM(CASE WHEN status = 'approved' THEN amount ELSE 0 END), 0) AS approved_revenue
            FROM orders
            """
        ).fetchone()
        return {
            "total_orders": int(row["total_orders"] or 0),
            "awaiting_admin": int(row["awaiting_admin"] or 0),
            "approved_orders": int(row["approved_orders"] or 0),
            "rejected_orders": int(row["rejected_orders"] or 0),
            "pending_payment": int(row["pending_payment"] or 0),
            "approved_revenue": int(row["approved_revenue"] or 0),
        }


def get_notebook(notebook_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        r = conn.execute("SELECT * FROM notebooks WHERE id = ?", (notebook_id,)).fetchone()
        if not r:
            return None
        d = dict(r)
        d["highlights"] = json.loads(d.pop("highlights_json"))
        return d


def calculate_order_amount(notebook_ids: list[int]) -> int:
    unique_ids = sorted(set(notebook_ids))
    if not unique_ids:
        raise ValueError("يجب اختيار مذكرة واحدة على الأقل")
    all_nbs = {nb["id"]: nb for nb in list_notebooks()}
    for nid in unique_ids:
        if nid not in all_nbs:
            raise ValueError(f"المذكرة رقم {nid} غير موجودة")
    if {1, 2, 3}.issubset(unique_ids):
        other_sum = sum(int(all_nbs[nid]["price"]) for nid in unique_ids if nid not in (1, 2, 3))
        return settings.BUNDLE_3_PRICE + other_sum
    return sum(int(all_nbs[nid]["price"]) for nid in unique_ids)


def _hydrate_order(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["ai_result"] = json.loads(d["ai_result_json"]) if d.get("ai_result_json") else None
    if d.get("notebook_ids_json"):
        d["notebook_ids"] = json.loads(d["notebook_ids_json"])
    else:
        d["notebook_ids"] = [d["notebook_id"]]
    if d.get("output_files_json"):
        d["output_files"] = json.loads(d["output_files_json"])
    elif d.get("output_pdf_path"):
        d["output_files"] = {str(d["notebook_id"]): d["output_pdf_path"]}
    else:
        d["output_files"] = {}
    return d


def create_order(
    order_code: str,
    notebook_ids: list[int],
    teacher_name: str,
    series_name: str,
    phone: str,
    watermark_text: str,
    watermark_opacity: float,
    amount: int,
) -> dict[str, Any]:
    clean_ids = sorted(set(notebook_ids))
    primary_id = clean_ids[0]
    now = _now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO orders (
                order_code, notebook_id, notebook_ids_json, teacher_name, series_name, phone,
                watermark_text, watermark_opacity, amount, status,
                max_downloads, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending_payment', ?, ?, ?)
            """,
            (
                order_code,
                primary_id,
                json.dumps(clean_ids),
                teacher_name,
                series_name,
                phone,
                watermark_text,
                watermark_opacity,
                amount,
                0,
                now,
                now,
            ),
        )
    return get_order_by_code(order_code)  # type: ignore[return-value]


def get_order_by_code(order_code: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        r = conn.execute(
            """
            SELECT o.*, n.grade AS notebook_grade, n.title AS notebook_title, n.pages_count AS notebook_pages
            FROM orders o
            JOIN notebooks n ON n.id = o.notebook_id
            WHERE o.order_code = ?
            """,
            (order_code,),
        ).fetchone()
        if not r:
            return None
        d = _hydrate_order(r)
        all_nbs = {nb["id"]: nb for nb in list_notebooks()}
        d["selected_grades"] = [
            f"{all_nbs[nid]['title']} ({all_nbs[nid]['grade']})"
            for nid in d["notebook_ids"]
            if nid in all_nbs
        ]
        return d


def get_order_by_token(token: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        r = conn.execute(
            "SELECT * FROM orders WHERE download_token = ?", (token,)
        ).fetchone()
        return _hydrate_order(r) if r else None


def is_reference_used(instapay_ref: str, exclude_order_id: int | None = None) -> bool:
    ref = instapay_ref.strip()
    if not ref:
        return False
    with get_conn() as conn:
        r = conn.execute(
            "SELECT order_id FROM used_references WHERE instapay_ref = ?", (ref,)
        ).fetchone()
        if not r:
            return False
        if exclude_order_id is not None and r["order_id"] == exclude_order_id:
            return False
        return True


def save_receipt_and_ai(
    order_code: str,
    receipt_path: str,
    ai_result: dict[str, Any],
    new_status: str,
    instapay_ref: str | None = None,
    admin_note: str | None = None,
) -> dict[str, Any] | None:
    now = _now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE orders
            SET receipt_path = ?, ai_result_json = ?, status = ?,
                instapay_ref = COALESCE(?, instapay_ref),
                admin_note = COALESCE(?, admin_note),
                updated_at = ?
            WHERE order_code = ?
            """,
            (
                receipt_path,
                json.dumps(ai_result, ensure_ascii=False),
                new_status,
                instapay_ref,
                admin_note,
                now,
                order_code,
            ),
        )
        if instapay_ref and new_status == "awaiting_admin":
            row = conn.execute(
                "SELECT id FROM orders WHERE order_code = ?", (order_code,)
            ).fetchone()
            if row:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO used_references (instapay_ref, order_id, created_at)
                    VALUES (?, ?, ?)
                    """,
                    (instapay_ref.strip(), row["id"], now),
                )
    return get_order_by_code(order_code)


def find_duplicate_receipt_hash(
    sha256: str,
    dhash: str,
    max_hamming: int = 4,
) -> str | None:
    """Return existing order_code if this receipt image (exact or perceptually similar) was already uploaded."""
    with get_conn() as conn:
        exact = conn.execute(
            "SELECT order_code FROM used_receipt_hashes WHERE sha256 = ?",
            (sha256,),
        ).fetchone()
        if exact:
            return str(exact["order_code"])

        target_int = int(dhash, 16)
        rows = conn.execute(
            "SELECT dhash, order_code FROM used_receipt_hashes"
        ).fetchall()
        for row in rows:
            try:
                dist = (int(row["dhash"], 16) ^ target_int).bit_count()
            except ValueError:
                continue
            if dist <= max_hamming:
                return str(row["order_code"])
    return None


def register_receipt_hash(sha256: str, dhash: str, order_code: str) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO used_receipt_hashes (sha256, dhash, order_code, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (sha256, dhash, order_code, _now_iso()),
        )


def update_order_ai_result(
    order_code: str,
    ai_result: dict[str, Any],
    instapay_ref: str | None = None,
) -> dict[str, Any] | None:
    """Persist background AI verification metadata without altering the order's workflow status."""
    now = _now_iso()
    clean_ref = instapay_ref.strip() if isinstance(instapay_ref, str) and instapay_ref.strip() else None
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE orders
            SET ai_result_json = ?,
                instapay_ref = COALESCE(?, instapay_ref),
                updated_at = ?
            WHERE order_code = ?
            """,
            (
                json.dumps(ai_result, ensure_ascii=False),
                clean_ref,
                now,
                order_code,
            ),
        )
        if clean_ref and ai_result.get("accepted_by_ai"):
            row = conn.execute(
                "SELECT id, status FROM orders WHERE order_code = ?", (order_code,)
            ).fetchone()
            if row and row["status"] != "rejected":
                conn.execute(
                    """
                    INSERT OR IGNORE INTO used_references (instapay_ref, order_id, created_at)
                    VALUES (?, ?, ?)
                    """,
                    (clean_ref, row["id"], now),
                )
    return get_order_by_code(order_code)


def set_order_status(order_code: str, status: str, admin_note: str | None = None) -> dict[str, Any] | None:
    now = _now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE orders
            SET status = ?,
                admin_note = COALESCE(?, admin_note),
                updated_at = ?
            WHERE order_code = ?
            """,
            (status, admin_note, now, order_code),
        )
    return get_order_by_code(order_code)


def approve_order(
    order_code: str,
    download_token: str,
    output_files: dict[str, str],
    admin_note: str = "تمت الموافقة وإصدار المذكرات",
) -> dict[str, Any] | None:
    now = datetime.now(timezone.utc)
    ttl_hours = max(168, int(settings.DOWNLOAD_TTL_HOURS))
    expires = (now + timedelta(hours=ttl_hours)).isoformat()
    first_path = next(iter(output_files.values()), "")
    str_map = {str(k): v for k, v in output_files.items()}
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE orders
            SET status = 'approved',
                download_token = ?,
                output_pdf_path = ?,
                output_files_json = ?,
                max_downloads = 0,
                expires_at = ?,
                admin_note = ?,
                updated_at = ?
            WHERE order_code = ?
            """,
            (
                download_token,
                first_path,
                json.dumps(str_map, ensure_ascii=False),
                expires,
                admin_note,
                now.isoformat(),
                order_code,
            ),
        )
    return get_order_by_code(order_code)


def reject_order(order_code: str, reason: str = "لم يتم تأكيد التحويل") -> dict[str, Any] | None:
    now = _now_iso()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, instapay_ref FROM orders WHERE order_code = ?", (order_code,)
        ).fetchone()
        if row and row["instapay_ref"]:
            conn.execute(
                "DELETE FROM used_references WHERE order_id = ?", (row["id"],)
            )
        conn.execute(
            """
            UPDATE orders
            SET status = 'rejected',
                admin_note = ?,
                updated_at = ?
            WHERE order_code = ?
            """,
            (reason, now, order_code),
        )
    return get_order_by_code(order_code)


def increment_download_count(order_code: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE orders SET download_count = download_count + 1, updated_at = ? WHERE order_code = ?",
            (_now_iso(), order_code),
        )


def list_orders(limit: int = 50) -> list[dict[str, Any]]:
    all_nbs = {nb["id"]: nb for nb in list_notebooks()}
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT o.*, n.grade AS notebook_grade, n.title AS notebook_title
            FROM orders o
            JOIN notebooks n ON n.id = o.notebook_id
            ORDER BY o.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        out = []
        for r in rows:
            d = _hydrate_order(r)
            d["selected_grades"] = [
                f"{all_nbs[nid]['title']} ({all_nbs[nid]['grade']})"
                for nid in d["notebook_ids"]
                if nid in all_nbs
            ]
            out.append(d)
        return out


def get_admin_stats() -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_orders,
                SUM(CASE WHEN status IN ('awaiting_admin', 'generating') THEN 1 ELSE 0 END) AS awaiting_admin,
                SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) AS approved_orders,
                SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) AS rejected_orders,
                SUM(CASE WHEN status = 'pending_payment' THEN 1 ELSE 0 END) AS pending_payment,
                COALESCE(SUM(CASE WHEN status = 'approved' THEN amount ELSE 0 END), 0) AS approved_revenue
            FROM orders
            """
        ).fetchone()
        return {
            "total_orders": int(row["total_orders"] or 0),
            "awaiting_admin": int(row["awaiting_admin"] or 0),
            "approved_orders": int(row["approved_orders"] or 0),
            "rejected_orders": int(row["rejected_orders"] or 0),
            "pending_payment": int(row["pending_payment"] or 0),
            "approved_revenue": int(row["approved_revenue"] or 0),
        }


def list_telegram_admins() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT chat_id, label, added_by, created_at FROM telegram_admins ORDER BY created_at ASC"
        ).fetchall()
        return [dict(r) for r in rows]


def add_telegram_admin(chat_id: str, label: str = "", added_by: str = "") -> bool:
    cid = str(chat_id).strip()
    if not re.fullmatch(r"-?\d+", cid):
        return False
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO telegram_admins (chat_id, label, added_by, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET
                label = CASE WHEN excluded.label != '' THEN excluded.label ELSE telegram_admins.label END,
                added_by = excluded.added_by
            """,
            (cid, label.strip(), str(added_by).strip(), _now_iso()),
        )
    return True


def remove_telegram_admin(chat_id: str) -> bool:
    cid = str(chat_id).strip()
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM telegram_admins WHERE chat_id = ?", (cid,))
        return cur.rowcount > 0


def get_all_admin_chat_ids() -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for cid in settings.get_env_admin_chat_ids():
        if cid not in seen:
            seen.add(cid)
            out.append(cid)
    for row in list_telegram_admins():
        cid = str(row["chat_id"]).strip()
        if cid and cid not in seen:
            seen.add(cid)
            out.append(cid)
    return out
