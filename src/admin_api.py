# -*- coding: utf-8 -*-
"""
API و صفحهٔ پنل ادمین — همهٔ مدیریت سایت از اینجا.

قابلیت‌ها:
  • انتخاب بازی/زبان/سطح/زمان/شیلد/جایزه/مرحله (همان چیزهایی که نسخهٔ ۵ داشت)
  • زمان‌بندی خودکار مرحله (روز و ساعت شروع + مدت باز بودن)
  • باز/بسته‌کردن دستی + شمارش معکوس واقعی روی صفحهٔ اول
  • مدیریت بازیکن‌ها: مسدود/آزاد، آزادکردن شمارهٔ دانشجویی، بازنشانی رمز، حذف
  • نتایج و خروجی CSV + پرچم‌های ضدتقلب
  • تنظیمات : عنوان سایت، باز/بستهٔ ثبت‌نام، رشته‌های تحصیلی، رمز ادمین
  • گزارش عملیات (audit)
"""
from __future__ import annotations

import csv
import io
import json
import time
from urllib.parse import parse_qs

from src import auth, state
from src.passwords import hash_password, password_problem, verify_password

# ---------------------------------------------------------------- صفحهٔ پنل
ADMIN_HTML = r'''<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#11081a">
<title>پنل مدیریت — PLAY THE GAME</title>
<link rel="stylesheet" href="/admin.css">
</head>
<body>
<section id="panel" class="panel" hidden>
  <header class="topbar">
    <div class="brand">
      <div class="mark sm">{};</div>
      <div><b>PLAY THE GAME</b><span>پنل برگزارکننده</span></div>
    </div>
    <nav class="tabs">
      <button data-tab="dash" class="on">داشبورد</button>
      <button data-tab="stage">مدیریت مسابقه</button>
      <button data-tab="players">بازیکن‌ها</button>
      <button data-tab="results">نتایج</button>
      <button data-tab="settings">تنظیمات</button>
    </nav>
    <div class="acts">
      <button id="logout" class="btn danger sm">خروج</button>
    </div>
  </header>

  <main>
    <!-- داشبورد -->
    <div class="tab on" id="tab-dash">
      <div class="stats" id="stats"></div>
      <div class="grid2">
        <div class="card">
          <div class="card-head"><h2>وضعیت فعلی</h2><span id="state-pill" class="pill">…</span></div>
          <div id="current-info" class="muted">…</div>
        </div>
        <div class="card">
          <div class="card-head"><h2>آخرین فعالیت</h2></div>
          <div id="audit" class="audit"></div>
        </div>
      </div>
    </div>

    <!-- مرحله -->
    <div class="tab" id="tab-stage">
      <div class="card">
        <div class="card-head"><h2>تنظیم مسابقه</h2><span id="save-msg" class="muted"></span></div>
        <div class="form-cols">
          <div class="field"><label>عنوان مرحله</label><input id="f-title" placeholder="مرحلهٔ ۱ — مرتب‌سازی"></div>
          <div class="field"><label>شمارهٔ مرحله</label><input id="f-stage" type="number" min="1" value="1"></div>
          <div class="field"><label for="f-mode">نوع مسابقه</label><select id="f-mode"></select></div>
          <div class="field"><label>زبان کد</label><select id="f-lang">
            <option value="js">JavaScript</option><option value="py">Python</option>
            <option value="cpp">C++</option><option value="java">Java</option>
          </select></div>
          <div class="field"><label>سطح</label><select id="f-level">
            <option value="1">آسان</option><option value="2" selected>متوسط</option><option value="3">سخت</option>
          </select></div>
          <div class="field"><label>مدت شمارش معکوس (ثانیه)</label><input id="f-time" type="number" min="10" max="120" value="30"></div>
          <div class="field"><label>تعداد شیلد</label><input id="f-shields" type="number" min="0" max="3" value="1"></div>
          <div class="field"><label>جایزهٔ هر خط (ثانیه)</label><input id="f-bonus" type="number" min="0" max="6" value="2"></div>
        </div>

        <hr>
        <h3>زمان‌بندی</h3>
        <div class="seg" id="sched-seg">
          <button type="button" data-mode="manual" class="on">دستی (همین حالا باز کنم)</button>
          <button type="button" data-mode="auto">خودکار (تاریخ و ساعت)</button>
        </div>
        <div class="form-cols" id="sched-auto" hidden>
          <div class="field"><label>شروع</label><input id="f-start" type="datetime-local"></div>
          <div class="field"><label>مدت باز بودن (دقیقه)</label><input id="f-window" type="number" min="1" max="600" value="60"></div>
        </div>

        <div class="row">
          <button class="btn primary" id="btn-save">💾 ذخیره</button>
          <button class="btn ghost" id="btn-open">▶ باز کردن الان</button>
          <button class="btn danger" id="btn-close">■ بستن</button>
        </div>
        <p class="hint">برای مسابقهٔ جدید، شمارهٔ مرحله را افزایش بده. در حالت دستی ابتدا ذخیره کن و سپس «باز کردن الان» را بزن.</p>
        <p id="stage-note" class="hint"></p>
      </div>
    </div>

    <!-- بازیکن‌ها -->
    <div class="tab" id="tab-players">
      <div class="card">
        <div class="card-head">
          <h2>بازیکن‌ها</h2>
          <input id="pl-search" class="search" placeholder="جست‌وجو…">
        </div>
        <div class="table-wrap">
          <table id="pl-table">
            <thead><tr><th>#</th><th>نام</th><th>کاربری</th><th>دانشجویی</th><th>رشته</th><th>مسابقه</th><th>بهترین</th><th>عملیات</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- نتایج -->
    <div class="tab" id="tab-results">
      <div class="card">
        <div class="card-head">
          <h2>نتایج</h2>
          <button class="btn ghost sm" id="btn-csv">⬇ CSV</button>
          <button class="btn ghost sm" id="btn-backup" title="دانلود کل دیتابیس — برای پشتیبان‌گیری">💾 بکاپ</button>
        </div>
        <div class="table-wrap">
          <table id="res-table">
            <thead><tr><th>#</th><th>نام</th><th>کاربری</th><th>رشته</th><th>خط‌ها</th><th>امتیاز</th><th>زمان</th><th>پرچم</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- تنظیمات -->
    <div class="tab" id="tab-settings">
      <div class="grid2">
        <div class="card">
          <h2>تنظیمات سایت</h2>
          <div class="field"><label>عنوان سایت</label><input id="s-title"></div>
          <div class="field"><label>زیرعنوان</label><input id="s-sub"></div>
          <label class="check"><input id="s-reg" type="checkbox"> ثبت‌نام باز باشد</label>
          <div class="field"><label>رشته‌های تحصیلی (هر خط یکی)</label><textarea id="s-majors" rows="7"></textarea></div>
          <button class="btn primary" id="btn-save-settings">💾 ذخیرهٔ تنظیمات</button>
        </div>
        <div class="card">
          <h2>رمز ادمین</h2>
          <form id="pw-form">
            <div class="field"><label>رمز فعلی</label><input id="pw-old" type="password" dir="ltr"></div>
            <div class="field"><label>رمز جدید</label><input id="pw-new" type="password" dir="ltr"></div>
            <div class="field"><label>تکرار رمز جدید</label><input id="pw-new2" type="password" dir="ltr"></div>
            <button class="btn primary" type="submit">تغییر رمز</button>
          </form>
          <p class="hint">اگر دسترسی به رمز فعلی نداری، از <b>reset-admin-password.bat</b> استفاده کن.</p>
        </div>
      </div>
    </div>
  </main>
</section>

<script src="/admin.js"></script>
</body>
</html>'''


# ---------------------------------------------------------------- API
def _ip(h) -> str:
    fwd = h.headers.get("X-Forwarded-For", "")
    return (fwd.split(",")[0].strip() if fwd else h.client_address[0]) or "?"


def _json_body(h) -> dict:
    try:
        n = int(h.headers.get("Content-Length") or 0)
        if n <= 0 or n > 64_000:
            return {}
        v = json.loads(h.rfile.read(n).decode())
        return v if isinstance(v, dict) else {}
    except Exception:
        return {}


def _safe_str(v, n=120) -> str:
    s = str(v or "").replace("<", "").replace(">", "").strip()
    return s[:n]


# ---------------- وضعیت مرحله ----------------
def stage_view() -> dict:
    cfg = state.get_active()
    return {
        "mode": cfg.get("mode", "sort"), "lang": cfg.get("lang", "js"),
        "level": int(cfg.get("level") or 2), "time": int(cfg.get("time") or 30),
        "shields": int(cfg.get("shields") or 1), "bonus": int(cfg.get("bonus") or 2),
        "stage": int(cfg.get("stage") or 1), "title": cfg.get("title", ""),
        "open": int(cfg.get("open") or 0),
        "start_at": int(cfg.get("start_at") or 0),
        "end_at": int(cfg.get("end_at") or 0),
        "auto": int(cfg.get("auto") or 0),
        "now": int(time.time()),
    }


def stage_effective() -> dict:
    """
    وضعیت مؤثر با زمان‌بندی:
      • اگر auto و start_at در آینده → بسته ولی «به‌زودی»
      • اگر auto و بین start و end → باز
      • اگر auto و بعد از end → بسته
      • اگر دستی → همان open
    """
    v = stage_view()
    now = v["now"]
    if v["auto"] and v["start_at"]:
        if now < v["start_at"]:
            v["state"] = "soon"
        elif v["end_at"] and now > v["end_at"]:
            v["state"] = "closed"
            v["open"] = 0
        else:
            v["state"] = "open"
            v["open"] = 1
    else:
        v["state"] = "open" if v["open"] else "closed"
    v["starts_in"] = max(0, v["start_at"] - now) if v["state"] == "soon" else 0
    return v


def stage_public() -> dict:
    """نسخهٔ عمومی (بدون هیچ داده‌ای که بتواند تقلب را آسان کند)."""
    v = stage_effective()
    from src.puzzles import MODE_NAMES
    return {
        "stage": v["stage"], "title": v["title"] or f"مرحلهٔ {v['stage']}",
        "mode": v["mode"], "mode_name": MODE_NAMES.get(v["mode"], v["mode"]),
        "lang": v["lang"], "level": v["level"], "time": v["time"],
        "shields": v["shields"], "bonus": v["bonus"],
        "open": 1 if v["state"] == "open" else 0,
        "state": v["state"], "starts_in": v["starts_in"],
        "start_at": v["start_at"], "end_at": v["end_at"], "now": v["now"],
    }


# ---------------- ادمین ----------------
def admin_login(h, ok_valid, body=None) -> None:
    if body is None:
        body = _json_body(h)
    pw = str(body.get("password") or "")
    with state.connect() as con:
        if not ok_valid(con, verify_password, pw):
            time.sleep(0.4)
            return h._fail("نام کاربری یا رمز عبور اشتباه است", 401)
    token = auth.sign({"kind": "admin"}, 8 * 3600)
    state.audit("admin", "login", _ip(h))
    return h._json({"ok": True, "role": "admin", "token": token, "ttl": 8 * 3600})


def overview(h) -> None:
    v = stage_effective()
    players = state.list_players()
    stats = {
        "players": len(players),
        "contests": len({p.get("stage") for p in players if p.get("stage")}),
        "attempts": sum(int(p.get("plays") or 0) for p in players),
        "flags": state.flag_count(),
    }
    top = state.top_scores(10)
    return h._json({
        "ok": True,
        "stats": stats,
        "stage": v,
        "audit": state.recent_audit(30),
        "top": top,
        "modes": {k: v2 for k, v2 in _mode_list().items()},
        "now": int(time.time()),
    })


def _mode_list() -> dict:
    from src.puzzles import MODE_NAMES
    return dict(MODE_NAMES)


def stage_save(h) -> None:
    b = _json_body(h)
    if "mode" in b:
        from src.antifraud import MODES
        if b["mode"] not in MODES:
            return h._fail("بازی نامعتبر", 400)
    if "lang" in b and b["lang"] not in ("js", "py", "cpp", "java"):
        return h._fail("زبان نامعتبر", 400)
    try:
        level = int(b.get("level") or 2)
        if level not in (1, 2, 3):
            raise ValueError
        t = int(b.get("time") or 30)
        if not (10 <= t <= 120):
            return h._fail("مدت باید بین ۱۰ تا ۱۲۰ ثانیه باشد", 400)
        sh = int(b.get("shields") if b.get("shields") is not None else 1)
        if not (0 <= sh <= 3):
            return h._fail("شیلد باید بین ۰ تا ۳ باشد", 400)
        bn = int(b.get("bonus") if b.get("bonus") is not None else 2)
        if not (0 <= bn <= 6):
            return h._fail("جایزه باید بین ۰ تا ۶ ثانیه باشد", 400)
        st = max(1, int(b.get("stage") or 1))
    except ValueError:
        return h._fail("عدد نامعتبر", 400)

    auto = 1 if str(b.get("auto") or 0) in ("1", "true", "True") else 0
    start_at = int(b["start_at"]) if str(b.get("start_at") or "").isdigit() else 0
    end_at = 0
    if auto:
        if not start_at:
            return h._fail("برای زمان‌بندی خودکار، تاریخ و ساعت شروع را بده", 400)
        window = int(b.get("window_min") or 60)
        end_at = start_at + max(1, min(600, window)) * 60

    cfg = state.set_active({
        "mode": b.get("mode"), "lang": b.get("lang"), "level": level,
        "time": t, "shields": sh, "bonus": bn, "stage": st,
        "title": _safe_str(b.get("title"), 60) or f"مرحلهٔ {st}",
        "open": 1 if str(b.get("open") or "0") in ("1", "true") else 0,
        "auto": auto, "start_at": start_at, "end_at": end_at,
    })
    state.audit("admin", "stage_save", json.dumps(cfg, ensure_ascii=False))
    return h._json({"ok": True, "stage": stage_effective(), "saved": bool(cfg)})


def stage_action(h, action: str) -> None:
    if action == "open":
        state.set_active({"open": 1, "auto": 0, "start_at": 0, "end_at": 0})
        state.audit("admin", "stage_open", _ip(h))
        return h._json({"ok": True, "stage": stage_effective()})
    if action == "close":
        state.set_active({"open": 0, "auto": 0})
        state.audit("admin", "stage_close", _ip(h))
        return h._json({"ok": True, "stage": stage_effective()})
    return h._fail("عملیات نامعتبر", 404)


def players_list(h, qs: dict) -> None:
    search = (qs.get("search") or [""])[0].strip()
    rows = state.list_players(search)
    return h._json({"ok": True, "players": rows})


def player_action(h) -> None:
    b = _json_body(h)
    try:
        pid = int(b.get("player_id"))
    except Exception:
        return h._fail("شناسهٔ بازیکن نامعتبر", 400)
    row = state.get_player(pid)
    if not row:
        return h._fail("بازیکن پیدا نشد", 404)
    action = str(b.get("action") or "")
    if action == "block":
        state.set_blocked(pid, 1)
    elif action == "unblock":
        state.set_blocked(pid, 0)
    elif action == "release_sid":
        state.release_student_id(pid)
    elif action == "delete":
        state.delete_player(pid)
    elif action == "reset_password":
        pw = str(b.get("new_password") or "")
        err = password_problem(pw)
        if err:
            return h._fail(err, 400)
        state.set_password(pid, hash_password(pw))
    else:
        return h._fail("عملیات نامعتبر", 400)
    state.audit("admin", f"player_{action}", f"pid={pid}")
    return h._json({"ok": True})


def results(h, qs: dict) -> None:
    limit = 200
    return h._json({"ok": True, "rows": state.all_scores(limit)})


def results_csv(h) -> None:
    rows = state.all_scores(5000)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["rank", "name", "username", "student_id", "major",
                "stage", "mode", "lang", "level", "lines", "score", "win", "time_left", "flag", "created_at"])
    for i, r in enumerate(rows, 1):
        w.writerow([i, r.get("name", ""), r.get("username", ""), r.get("student_id", ""),
                    r.get("major", ""), r.get("stage", ""), r.get("mode", ""), r.get("lang", ""),
                    r.get("level", ""), r.get("lines", ""), r.get("score", ""), r.get("win", ""),
                    r.get("time_left", ""), r.get("flag", ""),
                    time.strftime("%Y-%m-%d %H:%M", time.localtime(r.get("created_at") or 0))])
    return h._send(200, buf.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8")


def settings_get(h) -> None:
    s = state.get_settings()
    return h._json({"ok": True, "settings": s})


def settings_save(h) -> None:
    b = _json_body(h)
    allowed = {"site_title", "site_subtitle", "registration_open"}
    for k in allowed:
        if k in b:
            v = b[k]
            if k == "registration_open":
                state.set_setting(k, "1" if str(v) in ("1", "true", "on", "True") else "0")
            else:
                state.set_setting(k, _safe_str(v, 120))
    if "majors" in b:
        vals = [str(x).strip() for x in (b["majors"] or []) if str(x).strip()]
        state.set_setting("majors", json.dumps(vals[:20], ensure_ascii=False))
    state.audit("admin", "settings_save", json.dumps(list(b.keys())))
    return h._json({"ok": True, "settings": state.get_settings()})


def password_change(h) -> None:
    b = _json_body(h)
    old = str(b.get("old_password") or "")
    new = str(b.get("new_password") or "")
    with state.connect() as con:
        if not verify_password(old, _admin_hash(con)):
            return h._fail("رمز فعلی اشتباه است", 401)
    err = password_problem(new)
    if err:
        return h._fail(err, 400)
    with state.connect() as con:
        con.execute(
            "INSERT INTO settings(key,value,updated_at) VALUES ('admin_password_hash',?,strftime('%s','now')) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (hash_password(new),),
        )
    state.audit("admin", "password_change", _ip(h))
    return h._json({"ok": True})


def _admin_hash(con) -> str:
    row = con.execute("SELECT value FROM settings WHERE key='admin_password_hash'").fetchone()
    return row["value"] if row else ""
