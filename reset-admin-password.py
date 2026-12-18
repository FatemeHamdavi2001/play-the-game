# -*- coding: utf-8 -*-
"""
بازیابی رمز ادمین — اگر رمز را فراموش کردی.

روش استفاده:
  ۱) سرور را ببند (پنجرهٔ سیاه را ببند)
  ۲) روی reset-admin-password.bat دابل‌کلیک کن
  ۳) رمز جدید را بنویس (یا فقط Enter → رمز پیش‌فرض admin12345)
  ۴) سرور را دوباره اجرا کن و با رمز جدید وارد شو

اگر با پارامتر اجرا شود، بدون سؤال رمز را ست می‌کند:
  python reset-admin-password.py admin12345

اگر دیتابیس پیدا نشد، این ابزار به‌جای خطا، مسیرهای ممکن را نشان می‌دهد.
"""
from __future__ import annotations

import getpass
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _pause(msg: str = "\nEnter برای بستن...") -> None:
    try:
        input(msg)
    except (EOFError, KeyboardInterrupt):
        pass


def find_db() -> Path | None:
    """دیتابیس را در همهٔ مکان‌های ممکن می‌گردد."""
    candidates = []
    if os.environ.get("DATA_DIR"):
        candidates.append(Path(os.environ["DATA_DIR"]) / "ptg.sqlite3")
    candidates += [
        ROOT / "data" / "ptg.sqlite3",
        ROOT / "ptg.sqlite3",
        Path.cwd() / "data" / "ptg.sqlite3",
        Path("/data/ptg.sqlite3"),
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


def main() -> None:
    db = find_db()
    if not db:
        print("❌ دیتابیس پیدا نشد.")
        print("   ابتدا یک بار سرور را اجرا کن تا دیتابیس ساخته شود، بعد این ابزار را بزن.")
        print("   مسیرهای بررسی‌شده:")
        for p in [ROOT / "data" / "ptg.sqlite3", Path("/data/ptg.sqlite3")]:
            print("     ", p)
        _pause()
        return

    print(f"📂 دیتابیس: {db}\n")

    from src.passwords import hash_password, password_problem

    # ۱) آرگومان خط فرمان  ۲) وگرنه رمز تصادفی تازه (بدون رمز ثابت در کد)
    pw = (sys.argv[1] if len(sys.argv) > 1 else "").strip()
    generated = False
    if pw:
        err = password_problem(pw)
        if err:
            print("⚠️  ", err)
            _pause()
            return
        print("رمز از پارامتر خط فرمان گرفته شد.")
    else:
        from src.admin_password import generated_password
        pw = generated_password()
        generated = True
        print("بدون پارامتر اجرا شد → یک رمز تصادفی ساخته شد.")
        print("(اگر رمز دلخواه می‌خواهی: python reset-admin-password.py رمزجدید)")

    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    con.execute(
        "INSERT INTO settings(key,value,updated_at) VALUES ('admin_password_hash',?,strftime('%s','now')) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (hash_password(pw),),
    )
    con.execute(
        "INSERT INTO settings(key,value,updated_at) VALUES ('admin_pw_schema','2',strftime('%s','now')) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value"
    )
    con.commit()
    con.close()

    print("\n✅ رمز ادمین عوض شد.")
    if generated:
        print(f"   رمز تازه: {pw}")
    print("   حالا سرور را اجرا کن و با همین رمز وارد /admin شو.")
    _pause()


if __name__ == "__main__":
    main()
