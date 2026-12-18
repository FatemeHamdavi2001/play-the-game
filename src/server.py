"""
PLAY THE GAME — سرور (فقط پایتون استاندارد)

مسیرها:
  GET  /                      بازی
  GET  /healthz               سلامت
  POST /api/register          {first_name, last_name, username, student_id, major, phone, password}
  POST /api/login             {username, password} → {player_token, ...}
  POST /api/begin-round       {player_token, mode,lang,level,time,shields,bonus}
                                  → {round_token, round_id, shuffled_lines, output, seconds, ...}
  POST /api/finish-round      {round_token, seq, shields_used, seconds_left}
                                  → {ok, win, score, correct_lines, ...}   ← امتیاز سمت سرور
  GET  /api/scores            جدول
  POST /api/scores/reset      پاک‌سازی (X-Admin-Token)
  GET  /api/me (Bearer)  اطلاعات شرکت‌کننده

⛔ هیچ‌جای این فایل، خط‌های «درستِ» پازل قبل از پایان دور به کلاینت نمی‌رود.
"""
from __future__ import annotations

import json
import os
import re
import random
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import auth, state, antifraud, passwords, admin_api  # noqa: E402
from src.puzzles import MODE_NAMES  # noqa: E402
from src.admin_password import bootstrap_admin_password, verify_admin_password  # noqa: E402

def _listen_port() -> int:
    """پورت شنود — سازگار با میزبان‌های ابری (Altare / Railway / Render ...).

    ترتیب: PORT → SERVER_PORT → 8000. اگر مقدار «$PORT» یا خالی بود، پیش‌فرض.
    """
    for key in ("PORT", "SERVER_PORT"):
        raw = (os.environ.get(key) or "").strip()
        if raw.isdigit():
            return int(raw)
    return 8000


PORT = _listen_port()
ADMIN_TOKEN = ""  # منسوخ — رمز ادمین در دیتابیس است
ADMIN_CSS = (ROOT / "src" / "admin.css").read_text(encoding="utf-8")
ADMIN_JS = (ROOT / "src" / "admin.js").read_text(encoding="utf-8")


def _asset(name: str, default: str) -> bytes:
    """فایل استاتیک را تازه بخوان (تغییر بدون ری‌استارت دیده شود)."""
    try:
        return (ROOT / "src" / name).read_bytes()
    except Exception:
        return default.encode("utf-8")

GAME_FILE = ROOT / "public" / "play-the-game.html"
if not GAME_FILE.exists():
    GAME_FILE = ROOT / "public" / "index.html"

PLAYER_TOKEN_TTL = 12 * 3600      # اعتبار توکن شرکت‌کننده
ROUND_TOKEN_TTL = 15 * 60         # اعتبار توکن دور
RATE = {"per_min": 90}            # مراسم: همه از یک IP دانشگاه

_lock = threading.Lock()
_rate: dict[str, list[float]] = {}


def _safe_print(*parts, **kw):
    """چاپ مقاوم — کنسول ویندوز با کدپیج قدیمی خطا می‌دهد ولی سرور نباید بمیرد."""
    text = " ".join(str(p) for p in parts)
    try:
        print(text, **kw)
    except Exception:
        try:
            sys.stdout.write(text.encode("ascii", "replace").decode("ascii") + "\n")
            sys.stdout.flush()
        except Exception:
            pass


def rate_ok(ip: str) -> bool:
    now = time.time()
    with _lock:
        arr = [t for t in _rate.get(ip, []) if now - t < 60]
        ok = len(arr) < RATE["per_min"]
        if ok:
            arr.append(now)
        _rate[ip] = arr
        return ok


def clean_digits(raw, max_len=12) -> str:
    """فقط رقم — شماره دانشجویی/تلفن. ارقام فارسی هم پذیرفته می‌شود."""
    s = str(raw or "")
    tr = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    s = s.translate(tr)
    s = "".join(ch for ch in s if ch.isdigit())
    return s[:max_len]


USERNAME_RE = re.compile(r"^[A-Za-z0-9._]{3,20}$")


def valid_student_id(sid: str) -> bool:
    return sid.isdigit() and 6 <= len(sid) <= 12


def valid_phone(ph: str) -> bool:
    # 09xxxxxxxxx یا +989...  — بعد از نرمال‌سازی
    return ph.isdigit() and (len(ph) == 11 and ph.startswith("09")) or (len(ph) == 12 and ph.startswith("989"))


def clean_name(raw, max_len=24) -> str:
    s = (raw or "بی‌نام")
    s = str(s).replace("<", "").replace(">", "").strip()
    return (s or "بی‌نام")[:max_len]


def admin_ok(headers) -> bool:
    """توکن ادمین = همان امضای auth با kind=admin."""
    a = headers.get("Authorization", "")
    tok = a[7:].strip() if a.startswith("Bearer ") else headers.get("X-Admin-Token", "")
    p = auth.verify(tok) if tok else None
    return bool(p and p.get("kind") == "admin")


class H(BaseHTTPRequestHandler):
    server_version = "PTG/2.0"
    protocol_version = "HTTP/1.1"

    # ---------- plumbing ----------
    def _send(self, code, body: bytes, ctype="application/json; charset=utf-8", cacheable=False):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=120" if cacheable else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode())

    def _fail(self, msg, code=400):
        self._json({"ok": False, "error": msg}, code)

    def _ip(self):
        fwd = self.headers.get("X-Forwarded-For", "")
        return (fwd.split(",")[0].strip() if fwd else (self.client_address[0] or ""))

    def log_message(self, fmt, *args):
        try:
            _safe_print("[ptg]", self._ip(), fmt % args, flush=True)
        except Exception:
            pass

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 32_000:
            return {}
        try:
            v = json.loads(self.rfile.read(n).decode("utf-8"))
            return v if isinstance(v, dict) else {}
        except Exception:
            return {}

    # ---------- routes ----------
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            state.ensure_ready()
            u = urlparse(self.path)
            p, q = u.path, parse_qs(u.query)
            if p == "/healthz":
                return self._json({"ok": True, "time": int(time.time()), "flags": state.flag_count(),
                                   "version": os.getenv("PTG_REVISION", "local")})
            if p in {"/api/scores", "/api/active", "/api/me", "/api/profile", "/api/my-stage",
                     "/api/topics", "/api/site", "/api/majors"}:
                row = self._player()
                if not row:
                    return self._fail("اول وارد حساب کاربری شو", 401)
            if p == "/api/scores":
                return self._json(state.stage_scores())
            if p == "/api/me":
                return self._json({"ok": bool(row),
                                   "name": row["name"] if row else None,
                                   "username": row["username"] if row else None,
                                   "student_id": row["student_id"] if row else None,
                                   "major": row["major"] if row else None})
            if p == "/api/profile":
                prof = state.player_profile(row["id"])
                if not prof:
                    return self._json({"ok": False, "error": "حساب پیدا نشد"}, 404)
                return self._json({"ok": True, **prof})
            if p == "/api/active":
                return self._json({"ok": True, **admin_api.stage_public()})
            if p == "/api/my-stage":
                cfg = state.get_active()
                key = f"{int(cfg.get('stage') or 0)}:{int(cfg.get('start_at') or 0)}"
                res = state.stage_result(row["id"], key)
                if not res:
                    return self._json({"ok": True, "played": False})
                return self._json({"ok": True, "played": True,
                                   "score": int(res.get("score") or 0),
                                   "win": bool(res.get("win"))})
            if p == "/api/topics":
                from src import puzzles as _pz
                return self._json({"ok": True, "topics": _pz.MODE_NAMES})
            if p == "/api/site":
                st = state.get_settings()
                st.pop("admin_password_hash", None)
                return self._json({"ok": True, **st, "now": int(time.time())})
            if p == "/api/majors":
                return self._json(state.major_stats())
            if p == "/api/admin/overview":
                if not admin_ok(self.headers):
                    return self._fail("دسترسی ادمین لازم است", 403)
                return admin_api.overview(self)
            if p == "/api/admin/active":
                if not admin_ok(self.headers):
                    return self._fail("دسترسی ادمین لازم است", 403)
                return self._json({"ok": True, "stage": admin_api.stage_effective()})
            if p == "/api/admin/players":
                if not admin_ok(self.headers):
                    return self._fail("دسترسی ادمین لازم است", 403)
                return admin_api.players_list(self, q)
            if p == "/api/admin/results":
                if not admin_ok(self.headers):
                    return self._fail("دسترسی ادمین لازم است", 403)
                return admin_api.results(self, q)
            if p == "/api/admin/settings":
                if not admin_ok(self.headers):
                    return self._fail("دسترسی ادمین لازم است", 403)
                return admin_api.settings_get(self)
            if p == "/api/admin/export.csv":
                if not admin_ok(self.headers):
                    return self._fail("دسترسی ادمین لازم است", 403)
                return admin_api.results_csv(self)
            if p == "/api/admin/backup.sqlite3":
                if not admin_ok(self.headers):
                    return self._fail("دسترسی ادمین لازم است", 403)
                data = state.backup_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/x-sqlite3")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Content-Disposition", 'attachment; filename="ptg-backup.sqlite3"')
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)
                return
            if p == "/assets/lobby.webp":
                return self._send(200, (ROOT / "assets/lobby.webp").read_bytes(), "image/webp")
            if p.startswith("/fonts/") and p.endswith(".woff2"):
                f = ROOT / "assets" / "fonts" / p.split("/")[-1]
                if not f.exists():
                    return self._fail("font not found", 404)
                return self._send(200, f.read_bytes(), "font/woff2", cacheable=True)
            if p in ("/admin", "/admin/", "/admin.html"):
                return self._send(200, admin_api.ADMIN_HTML.encode("utf-8"), "text/html; charset=utf-8")
            if p == "/admin.css":
                return self._send(200, _asset("admin.css", ADMIN_CSS), "text/css; charset=utf-8")
            if p == "/admin.js":
                return self._send(200, _asset("admin.js", ADMIN_JS), "application/javascript; charset=utf-8")
            if p in ("/", "/index.html", "/play-the-game.html"):
                try:
                    data = GAME_FILE.read_bytes()
                except FileNotFoundError:
                    return self._fail("public/play-the-game.html ساخته نشده — npm run build", 503)
                return self._send(200, data, "text/html; charset=utf-8")
            return self._fail("not found", 404)
        except Exception as e:
            _safe_print("[ptg] GET error:", e, flush=True)
            return self._fail("internal error", 500)

    def do_POST(self):
        try:
            state.ensure_ready()
            p = urlparse(self.path).path
            if not rate_ok(self._ip()):
                return self._fail("درخواست زیاد است؛ کمی صبر کن", 429)
            if p == "/api/register":
                return self.register()
            if p == "/api/login":
                return self.login()
            if p == "/api/profile":
                return self.save_profile()
            if p == "/api/password":
                return self.change_my_password()
            if p == "/api/begin-round":
                return self.begin_round()
            if p == "/api/click":
                return self.click()
            if p == "/api/finish-round":
                return self.finish_round()
            if p == "/api/admin/login":
                return admin_api.admin_login(self, verify_admin_password)
            if p == "/api/admin/active":
                if not admin_ok(self.headers):
                    return self._fail("دسترسی ادمین لازم است", 403)
                return admin_api.stage_save(self)
            if p == "/api/admin/stage":
                if not admin_ok(self.headers):
                    return self._fail("دسترسی ادمین لازم است", 403)
                return admin_api.stage_save(self)
            if p == "/api/admin/open":
                if not admin_ok(self.headers):
                    return self._fail("دسترسی ادمین لازم است", 403)
                return admin_api.stage_action(self, "open")
            if p == "/api/admin/close":
                if not admin_ok(self.headers):
                    return self._fail("دسترسی ادمین لازم است", 403)
                return admin_api.stage_action(self, "close")
            if p == "/api/admin/player":
                if not admin_ok(self.headers):
                    return self._fail("دسترسی ادمین لازم است", 403)
                return admin_api.player_action(self)
            if p == "/api/admin/settings":
                if not admin_ok(self.headers):
                    return self._fail("دسترسی ادمین لازم است", 403)
                return admin_api.settings_save(self)
            if p == "/api/admin/password":
                if not admin_ok(self.headers):
                    return self._fail("دسترسی ادمین لازم است", 403)
                return admin_api.password_change(self)
            if p == "/api/scores/reset":
                return self.reset_scores()
            return self._fail("not found", 404)
        except Exception as e:
            _safe_print("[ptg] POST error:", e, flush=True)
            return self._fail("internal error", 500)

    # ---------- handlers ----------
    def register(self):
        """ثبت‌نام: نام، نام خانوادگی، نام کاربری، شماره دانشجویی، رشته، تلفن، رمز عبور."""
        if state.get_setting("registration_open") == "0":
            return self._fail("ثبت‌نام فعلاً بسته است", 403)
        body = self._body()
        first = clean_name(body.get("first_name"), 24)
        last = clean_name(body.get("last_name"), 32)
        username = str(body.get("username") or "").strip()
        sid = clean_digits(body.get("student_id"), 12)
        raw_major = str(body.get("major") or "").strip()
        major = clean_name(raw_major, 40) if raw_major else ""
        phone = clean_digits(body.get("phone"), 12)
        password = str(body.get("password") or "")

        name = f"{first} {last}".strip()

        if len(first) < 2:
            return self._fail("نام را کامل بنویس", 400)
        if len(last) < 2:
            return self._fail("نام خانوادگی را کامل بنویس", 400)
        if username.lower() == "admin":
            return self._fail("این نام کاربری برای مدیریت رزرو شده است", 409)
        if not USERNAME_RE.match(username):
            return self._fail("نام کاربری: ۳ تا ۲۰ کاراکتر، فقط حروف/عدد/نقطه/زیرخط", 400)
        if not valid_student_id(sid):
            return self._fail("شماره دانشجویی باید ۶ تا ۱۲ رقم باشد", 400)
        if not raw_major or raw_major in ("نامشخص",):
            return self._fail("رشتهٔ تحصیلی را انتخاب کن", 400)
        if not valid_phone(phone):
            return self._fail("شماره تلفن باید با ۰۹ شروع شود (۱۱ رقم)", 400)
        pw_err = passwords.password_problem(password)
        if pw_err:
            return self._fail(pw_err, 400)

        if state.find_player_by_username(username):
            return self._fail("این نام کاربری قبلاً ثبت شده — وارد شو یا نام دیگری بگذار", 409)
        if state.find_player_by_sid(sid):
            return self._fail("این شماره دانشجویی قبلاً ثبت‌نام کرده — از «ورود» استفاده کن", 409)

        pw_hash = passwords.hash_password(password)
        tmp = auth.sign({"kind": "player", "n": name}, ttl_seconds=PLAYER_TOKEN_TTL)
        pid = state.create_player(
            name, tmp, self._ip(),
            student_id=sid, phone=phone, first_name=first, last_name=last,
            username=username, password_hash=pw_hash, major=major,
        )
        final = auth.sign({"kind": "player", "pid": pid, "n": name}, ttl_seconds=PLAYER_TOKEN_TTL)
        with state.connect() as con:
            con.execute("UPDATE players SET recover_token=? WHERE id=?", (final, pid))
        return self._json({
            "ok": True, "player_token": final, "name": name, "first_name": first,
            "last_name": last, "username": username, "student_id": sid, "major": major,
            "player_id": pid, "returning": False,
        })

    def login(self):
        """ورود با نام کاربری + رمز عبور."""
        body = self._body()
        username = str(body.get("username") or "").strip()
        password = str(body.get("password") or "")
        row = state.find_player_by_username(username) if username else None
        if username.lower() == "admin":
            # Older databases may have a player with this username. Only the
            # administrator password may ever issue an administrator session.
            if not row or not row.get("password_hash") or not passwords.verify_password(password, row["password_hash"]):
                return admin_api.admin_login(self, verify_admin_password, body)
        if not row or not row.get("password_hash"):
            return self._json({"ok": False, "error": "نام کاربری یا رمز عبور اشتباه است"}, 401)
        if int(row.get("blocked") or 0):
            return self._json({"ok": False, "error": "این حساب مسدود شده است — با برگزارکننده تماس بگیر"}, 403)
        if not passwords.verify_password(password, row["password_hash"]):
            # تأخیر کوچک برای کند کردن حدس رمز
            time.sleep(0.35)
            return self._json({"ok": False, "error": "نام کاربری یا رمز عبور اشتباه است"}, 401)

        pid = int(row["id"])
        tok = auth.sign({"kind": "player", "pid": pid, "n": row["name"]}, ttl_seconds=PLAYER_TOKEN_TTL)
        state.update_player(pid, row["name"], row["phone"], tok)   # توکن بازیابی تازه
        return self._json({
            "ok": True, "player_token": tok, "name": row["name"],
            "first_name": row.get("first_name", ""), "last_name": row.get("last_name", ""),
            "username": row.get("username", ""), "student_id": row.get("student_id", ""),
            "major": row.get("major", ""), "player_id": pid, "returning": True,
        })

    # ---------- پروفایل کاربر ----------
    def _player(self, token=None):
        if not token:
            header = self.headers.get("Authorization", "")
            token = header[7:] if header.startswith("Bearer ") else ""
        payload = auth.verify(token) if token else None
        if not payload or payload.get("kind") != "player" or not payload.get("pid"):
            return None
        row = state.get_player_by_token(token)
        if not row or row["blocked"] or row["id"] != payload["pid"]:
            return None
        return row

    def save_profile(self):
        body = self._body()
        row = self._player(body.get("player_token"))
        if not row:
            return self._json({"ok": False, "error": "اول وارد شو"}, 401)
        pid = row["id"]

        first = clean_name(body.get("first_name"), 24) if "first_name" in body else None
        last = clean_name(body.get("last_name"), 32) if "last_name" in body else None
        if first is not None and len(first) < 2:
            return self._fail("نام را کامل بنویس", 400)
        if last is not None and len(last) < 2:
            return self._fail("نام خانوادگی را کامل بنویس", 400)

        phone = None
        if "phone" in body:
            phone = clean_digits(body.get("phone"), 12)
            if not valid_phone(phone):
                return self._fail("شماره تلفن باید با ۰۹ شروع شود (۱۱ رقم)", 400)

        major = None
        if "major" in body:
            raw_major = str(body.get("major") or "").strip()
            major = clean_name(raw_major, 40) if raw_major else ""
            if not major or major == "نامشخص":
                return self._fail("رشتهٔ تحصیلی را انتخاب کن", 400)

        avatar = None
        if "avatar" in body:
            avatar = str(body.get("avatar") or "").strip()
            # یا ایموجی/حروف اول (حداکثر ۱۶ نویسه، بدون تگ)، یا تصویر data:image
            if len(avatar) > 200000:
                return self._fail("تصویر پروفایل خیلی بزرگ است", 400)
            if avatar and not avatar.startswith("data:image/"):
                if len(avatar) > 16 or any(c in avatar for c in "<>\n\r\t"):
                    return self._fail("تصویر پروفایل نامعتبر است", 400)

        bio = None
        if "bio" in body:
            bio = " ".join(str(body.get("bio") or "").split())[:160]
            if any(c in bio for c in "<>"):
                return self._fail("متن دربارهٔ من نامعتبر است", 400)

        state.update_profile(pid, first_name=first, last_name=last,
                             phone=phone, major=major, avatar=avatar, bio=bio)
        prof = state.player_profile(pid)
        return self._json({"ok": True, **prof})

    def change_my_password(self):
        body = self._body()
        row = self._player(body.get("player_token"))
        if not row:
            return self._json({"ok": False, "error": "اول وارد شو"}, 401)
        pid = row["id"]
        if not row.get("password_hash"):
            return self._json({"ok": False, "error": "حساب پیدا نشد"}, 404)
        current = str(body.get("current") or "")
        new = str(body.get("new") or "")
        if not passwords.verify_password(current, row["password_hash"]):
            time.sleep(0.3)
            return self._json({"ok": False, "error": "رمز فعلی درست نیست"}, 400)
        pw_err = passwords.password_problem(new)
        if pw_err:
            return self._json({"ok": False, "error": pw_err}, 400)
        if passwords.verify_password(new, row["password_hash"]):
            return self._json({"ok": False, "error": "رمز جدید با رمز فعلی یکی است"}, 400)
        state.set_password(pid, passwords.hash_password(new))
        state.audit("player", "password_change", f"pid={pid}")
        return self._json({"ok": True})

    def begin_round(self):
        b = self._body()
        row = self._player(str(b.get("player_token") or ""))
        if not row:
            return self._json({"ok": False, "error": "شرکت‌کننده نامعتبر"}, 401)
        if not row.get("student_id") or not row.get("phone") or not row.get("password_hash"):
            return self._json({"ok": False, "error": "ثبت‌نام کامل نیست — نام، شماره دانشجویی و تلفن لازم است"}, 403)
        pid = int(row["id"])
        player_name = row["name"]

        # ⛔ بازیکن تنظیمات را انتخاب نمی‌کند — سرور می‌گوید این مرحله چه بازی‌ای فعال است
        eff = admin_api.stage_effective()
        if eff["state"] != "open":
            msg = "این مرحله هنوز باز نشده — منتظر اعلام برگزارکننده باش" if eff["state"] == "soon" \
                else "این مرحله بسته است"
            return self._json({"ok": False, "error": msg}, 403)
        cfg = state.get_active()
        stage = int(cfg.get("stage") or 0)
        stage_key = f"{stage}:{int(cfg.get('start_at') or 0)}"

        # ⛔ هر شرکت‌کننده در هر مرحله فقط یک‌بار بازی می‌کند؛ نتیجهٔ اول ثبت و قفل می‌شود
        done = state.stage_result(pid, stage_key)
        if done:
            return self._json({
                "ok": False,
                "already_played": True,
                "score": int(done.get("score") or 0),
                "win": bool(done.get("win")),
                "error": "شما این مرحله را قبلاً بازی کرده‌اید — نتیجه‌تان ثبت شده است",
            }, 403)
        # دور نیمه‌کاره (رفرش/قطع اتصال) امتیاز ندارد و جای دور تازه را باز می‌کند
        state.release_open_rounds(pid, stage_key)

        mode = str(cfg.get("mode") or "sort")
        lang = str(cfg.get("lang") or "js")
        level = int(cfg.get("level") or 2)
        time_req = int(cfg.get("time") or 30)
        shields_req = int(cfg.get("shields", 1))
        bonus_req = int(cfg.get("bonus", 2))

        try:
            rd, puzzle_key = antifraud.make_round(lang, level, mode, time_req, shields_req, bonus_req)
        except ValueError as e:
            return self._fail(str(e))

        solution = rd.shuffled
        if mode == "predict":
            choices = rd.puzzle["choices"][:]
            random.shuffle(choices)
            solution = [choices.index(rd.puzzle["output"])]
        round_id = state.create_round(pid, puzzle_key, rd.puzzle.get("title", ""), mode, lang, level,
                                      len(rd.lines), json.dumps(solution), rd.seconds, rd.bonus)
        with state.connect() as con:
            con.execute("UPDATE rounds SET stage=?, stage_key=? WHERE id=?", (stage, stage_key, round_id))
        token = auth.sign({
            "kind": "round",
            "rid": round_id, "pid": pid,
            "pk": puzzle_key[:16],
            "mode": mode, "lang": lang, "level": level,
            "n": len(rd.lines), "sec": rd.seconds, "bon": rd.bonus,
            "iat": int(rd.started_at),
        }, ttl_seconds=ROUND_TOKEN_TTL)

        # ⛔ فقط خط‌های به‌هم‌ریخته + خروجی. ترتیب درست هرگز فرستاده نمی‌شود.
        payload = {
            "ok": True,
            "round_id": round_id,
            "round_token": token,
            "mode": mode, "lang": lang, "level": level,
            "lines": antifraud.shuffled_codes(rd),
            "line_count": len(rd.lines),
            "output": rd.puzzle.get("output", ""),
            "title": rd.puzzle.get("title", ""),
            "seconds": rd.seconds,
            "shields": rd.shields,
            "bonus": rd.bonus,
            "window_s": antifraud.allowed_window(rd),
        }
        if mode == "predict":
            payload.update(lines=rd.lines, choices=choices, output="")
        elif mode == "flash":
            payload["preview"] = rd.lines
        return self._json(payload)

    def click(self):
        """تأیید هر کلیک — کلاینت هرگز نمی‌داند خطِ بعدی کدام است."""
        b = self._body()
        tok = auth.verify(str(b.get("round_token") or ""))
        if not tok or tok.get("kind") != "round":
            return self._json({"ok": False, "error": "توکن دور نامعتبر"}, 401)
        player = self._player()
        if not player or player["id"] != tok["pid"]:
            return self._fail("ورود مجدد لازم است", 401)
        rid = int(tok["rid"])
        row = state.get_round(rid)
        if not row:
            return self._json({"ok": False, "error": "دور پیدا نشد"}, 404)
        if row["status"] not in ("issued", "playing") or row["mode"] == "predict":
            return self._json({"ok": False, "error": "دور تمام شده"}, 409)

        try:
            idx = int(b.get("index"))
            correct_order = json.loads(row["correct_order"] or "[]")
            n = len(correct_order)
        except Exception:
            return self._fail("درخواست نامعتبر")

        if not (0 <= idx < n):
            return self._fail("جای خط نامعتبر")

        fixed = int(row["fixed"])
        if fixed >= n:
            return self._fail("این دور تکمیل شده است", 409)
        # در «فضای نمایش»، خطِ درست بعدی = جای نمایشِ خط شمارهٔ fixed
        inv = [0] * n
        for show_i, orig_i in enumerate(correct_order):
            inv[orig_i] = show_i
        expected = inv[fixed]
        is_correct = (idx == expected)

        if is_correct:
            st_new = state.bump_round_state(rid, add_fixed=1, click=idx,
                                            status="playing" if row["status"] == "issued" else None)
            return self._json({"ok": True, "correct": True, "fixed": st_new["fixed"], "total": n,
                               "done": st_new["fixed"] == n})
        else:
            st_new = state.bump_round_state(rid, add_mistake=1, click=idx,
                                            status="playing" if row["status"] == "issued" else None)
            return self._json({"ok": True, "correct": False, "fixed": st_new["fixed"], "total": n,
                               "mistakes": st_new["mistakes"]})

    def finish_round(self):
        b = self._body()
        tok = auth.verify(str(b.get("round_token") or ""))
        if not tok or tok.get("kind") != "round":
            return self._json({"ok": False, "error": "توکن دور نامعتبر/منقضی"}, 401)
        player = self._player()
        if not player or player["id"] != tok["pid"]:
            return self._fail("ورود مجدد لازم است", 401)
        rid = int(tok["rid"])
        rd_row = state.get_round(rid)
        if not rd_row:
            return self._json({"ok": False, "error": "دور پیدا نشد"}, 404)
        if rd_row["status"] not in ("issued", "playing"):
            return self._json({"ok": False, "error": "این دور قبلاً ثبت شده"}, 409)

        _prow = state.get_player(int(tok["pid"])) if tok.get("pid") else None
        score_sid = (_prow or {}).get("student_id", "")
        score_major = (_prow or {}).get("major", "")
        score_name = clean_name(_prow["name"]) if _prow else "بی‌نام"

        try:
            seq = [int(x) for x in (b.get("seq") or [])]
        except Exception:
            return self._fail("seq نامعتبر")
        try:
            seconds_left = int(b.get("seconds_left") or 0)
        except Exception:
            seconds_left = 0
        client_score = b.get("client_score")

        # ---- بازسازی از داده‌های خود سرور (نه از کلاینت) ----
        lang, level, mode = rd_row["lang"], int(rd_row["level"]), rd_row["mode"]
        correct_order = json.loads(rd_row["correct_order"] or "[]")
        n = len(correct_order)
        if n < 2 and mode != "predict":
            return self._fail("داده‌های دور ناقص است", 500)

        # ---- اعتبارسنجی زمانی: از لحظهٔ صدور ----
        issued = int(rd_row["issued_at"])
        elapsed = int(time.time()) - issued
        window = int(rd_row["seconds"]) + int(rd_row["bonus"]) * n + antifraud.MAX_DURATION_GRACE_S
        if elapsed > window:
            state.add_flag("window_exceeded", f"round={rid} elapsed={elapsed}s window={window}s", rid, tok.get("pid"))
            state.mark_round(rid, status="done", finished_at=int(time.time()))
            return self._json({"ok": False, "error": f"زمان مجاز دور گذشته ({elapsed}s > {window}s)", "flagged": True}, 403)

        if mode == "predict":
            fixed = int(b.get("choice") == correct_order[0])
        elif b.get("forfeit"):
            fixed = min(int(rd_row["fixed"]), n - 1)
        else:
            if len(seq) != n or sorted(seq) != list(range(n)):
                return self._fail("ترتیب نامعتبر است")
            fixed = 0
            for idx in seq:
                if correct_order[idx] != fixed:
                    break
                fixed += 1
        win = fixed == n
        seconds_left = min(seconds_left, int(rd_row["seconds"]))
        score = antifraud.final_score(fixed, win, seconds_left, n)
        score_id = state.add_score(
            player_id=tok.get("pid"), name=score_name,
            stage=rd_row["stage"],
            student_id=score_sid, major=score_major, mode=mode, lang=lang, level=level,
            lines=f"{fixed}/{n}", score=score, client_score=client_score,
            win=int(win), time_left=seconds_left,
            duration_ms=int(b.get("duration_ms") or 0),
            created_at=int(time.time()), ip=self._ip(), round_id=rid,
        )
        if not score_id:
            return self._fail("این نتیجه قبلاً ثبت شده است", 409)
        return self._json({
            "ok": True, "win": win, "score": score,
            "correct_lines": fixed, "total_lines": n,
            "mistakes": n - fixed, "server_trusted": True,
        })

    def admin_active(self):
        """منسوخ — به admin_api منتقل شد."""
        return admin_api.stage_save(self)

    def reset_scores(self):
        if not admin_ok(self.headers):
            return self._fail("دسترسی ادمین لازم است", 403)
        return self._json({"ok": True, "deleted": state.delete_all_scores()})


state.init()
with state.connect() as _con:
    _source, _warn = bootstrap_admin_password(_con, passwords.hash_password)
    _con.commit()
    if _warn:
        _safe_print("[ptg] " + _warn)

def local_ip() -> str:
    """آی‌پی LAN برای این‌که گوشی‌ها هم بتوانند وصل شوند."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    try:
        srv = ThreadingHTTPServer(("0.0.0.0", PORT), H)
    except OSError as e:
        _safe_print(f"[ptg] خطا: پورت {PORT} آزاد نیست ({e.strerror}). PORT=8010 را امتحان کن.", flush=True)
        sys.exit(2)
    _safe_print(f"[ptg] ready → http://localhost:{PORT}  |  http://{local_ip()}:{PORT}", flush=True)
    _safe_print(f"[ptg] db={state.DB_PATH}", flush=True)
    srv.serve_forever()
