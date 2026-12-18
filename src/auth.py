"""
توکن امضاشده — بدون کتابخانه‌ی بیرونی (HMAC-SHA256، استاندارد پایتون).

چرا: امتیاز نباید از کلاینت قابل جعل باشد.
هر شرکت‌کننده یک توکن دارد که فقط سرور می‌تواند امضا کند.
هر نشستِ بازی هم یک توکن دارد که «شناسه‌ی پازل» در آن قفل است؛
امتیاز فقط برای همان پازلی پذیرفته می‌شود که سرور داده.

قالب: base64url(payload_json) + "." + base64url(hmac)
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any

def _load_secret() -> str:
    """کلید امضای نشست‌ها.

    ترتیب: متغیر محیطی SECRET_KEY → فایل ماندگار در DATA_DIR → ساخت تازه.
    کلید در DATA_DIR ذخیره می‌شود تا با هر ری‌استارت نشست‌ها باطل نشوند.
    """
    env = (os.environ.get("SECRET_KEY") or "").strip()
    if env:
        return env

    from pathlib import Path as _Path

    data_dir = _Path(os.environ.get("DATA_DIR") or (_Path(__file__).resolve().parent.parent / "data"))
    key_file = data_dir / ".session_key"
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        if key_file.exists():
            saved = key_file.read_text(encoding="utf-8").strip()
            if len(saved) >= 32:
                return saved
        fresh = base64.urlsafe_b64encode(os.urandom(48)).decode()
        key_file.write_text(fresh, encoding="utf-8")
        try:
            key_file.chmod(0o600)
        except OSError:
            pass
        print(f"[ptg] SECRET_KEY ست نشده — کلید تازه ساخته و در {key_file} نگه داشته شد", flush=True)
        return fresh
    except Exception as exc:  # دیسک فقط‌خواندنی و مانند آن
        print(f"[ptg] WARNING: کلید نشست ماندگار نشد ({exc}) — کلید موقت", flush=True)
        return base64.urlsafe_b64encode(os.urandom(48)).decode()


_SECRET = _load_secret()


def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def sign(payload: dict[str, Any], ttl_seconds: int) -> str:
    """payload را با انقضا امضا کن و رشته‌ی توکن را برگردان."""
    body = dict(payload)
    body["exp"] = int(time.time()) + int(ttl_seconds)
    raw = json.dumps(body, separators=(",", ":"), sort_keys=True).encode()
    mac = hmac.new(_SECRET.encode(), raw, hashlib.sha256).digest()
    return _b64e(raw) + "." + _b64e(mac)


def verify(token: str) -> dict[str, Any] | None:
    """توکن را بررسی کن؛ اگر معتبر و منقضی‌نشده است payload را بده، وگرنه None."""
    if not isinstance(token, str) or token.count(".") != 1:
        return None
    raw_s, mac_s = token.split(".", 1)
    try:
        raw = _b64d(raw_s)
        mac = _b64d(mac_s)
    except Exception:
        return None
    expected = hmac.new(_SECRET.encode(), raw, hashlib.sha256).digest()
    if not hmac.compare_digest(mac, expected):
        return None
    try:
        payload = json.loads(raw.decode())
    except Exception:
        return None
    if int(payload.get("exp", 0)) < int(time.time()):
        return None
    return payload
