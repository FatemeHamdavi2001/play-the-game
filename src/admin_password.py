# -*- coding: utf-8 -*-
"""
مدیریت رمز ادمین — رفع باگ «رمز اشتباهه» در نسخهٔ قبلی.

مشکل قبلی:
  اگر ADMIN_PASSWORD روی سیستم ست نشده بود، هیچ راهی برای ورود به پنل نبود
  و پیام «رمز اشتباه است» نمایش داده می‌شد — بن‌بست کامل.

راه‌حل:
  ۱) رمز ادمین فقط در دیتابیس ذخیره می‌شود (هش PBKDF2)
  ۲) اگر هیچ رمزی در دیتابیس نبود، خودکار با ADMIN_PASSWORD ساخته می‌شود
  ۳) اگر آن هم نبود → رمز پیش‌فرض admin12345 با هشدار واضح (قابل تغییر از پنل)
  ۴)اگر رمز را فراموش کردی:  python reset-admin-password.py
"""
from __future__ import annotations

import os
import secrets


# نسخهٔ طرح رمز ادمین. اگر دیتابیسی از نسخهٔ قدیمی (v6) باقی مانده باشد،
# رمزش با سیستم جدید نمی‌خواند و کاربر «رمز اشتباهه» می‌گیرد — پس یک بار ریست می‌شود.
PW_SCHEMA_KEY = "admin_pw_schema"
PW_SCHEMA_VERSION = "2"

_ALPHABET = "abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generated_password(length: int = 14) -> str:
    """رمز تصادفی خوانا (بدون کاراکترهای گیج‌کننده)."""
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))


def _generated_warn(password: str) -> str:
    return (
        f"🔐 رمز ادمین ساخته شد: {password}\n"
        "   همین حالا از پنل ادمین → تنظیمات عوضش کن،"
        " یا ADMIN_PASSWORD را در متغیرهای محیطی بگذار."
    )


def bootstrap_admin_password(con, hash_password) -> tuple[str, str]:
    """رمز ادمین را تضمین می‌کند. برمی‌گرداند (منبع، هشدار).

    منبع: "env" | "db" | "generated"
      • ADMIN_PASSWORD ست شده باشد → همان در هر بوت اعمال می‌شود (منبع حقیقت).
      • وگرنه اگر رمزی در دیتابیس باشد → دست نمی‌خورد.
      • وگرنه یک رمز تصادفی ساخته و یک‌بار در لاگ چاپ می‌شود.
    """
    env_pw = (os.environ.get("ADMIN_PASSWORD") or "").strip()
    row = con.execute("SELECT value FROM settings WHERE key='admin_password_hash'").fetchone()
    ver = con.execute("SELECT value FROM settings WHERE key=?", (PW_SCHEMA_KEY,)).fetchone()

    if env_pw:
        set_admin_password(con, hash_password, env_pw)
        con.execute(
            "INSERT INTO settings(key,value,updated_at) VALUES (?,?,strftime('%s','now')) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (PW_SCHEMA_KEY, PW_SCHEMA_VERSION),
        )
        return "env", ""

    if row and row["value"] and ver and ver["value"] == PW_SCHEMA_VERSION:
        return "db", ""

    pw = generated_password()
    set_admin_password(con, hash_password, pw)
    con.execute(
        "INSERT INTO settings(key,value,updated_at) VALUES (?,?,strftime('%s','now')) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (PW_SCHEMA_KEY, PW_SCHEMA_VERSION),
    )
    return "generated", _generated_warn(pw)


def set_admin_password(con, hash_password, password: str) -> None:
    con.execute(
        "INSERT INTO settings(key,value,updated_at) VALUES ('admin_password_hash',?,strftime('%s','now')) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (hash_password(password),),
    )


def verify_admin_password(con, verify_password, password: str) -> bool:
    row = con.execute("SELECT value FROM settings WHERE key='admin_password_hash'").fetchone()
    if not row or not row["value"]:
        return False
    return verify_password(password, row["value"])
