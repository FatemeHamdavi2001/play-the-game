"""
پایگاه‌داده — SQLite با WAL (بدون وابستگی بیرونی)

جدول‌ها:
  players    شرکت‌کننده‌ها (نام + توکن بازیابی)
  rounds     هر نشستِ بازی که سرور صادر کرده (پازل قفل‌شده در آن)
  scores     نتایج نهایی — امتیاز همیشه سمت سرور حساب می‌شود
  flags      فлаг‌های ضدتقلب (نشست‌های مشکوک)
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from pathlib import Path

DATA_DIR = Path(os.environ.get("DATA_DIR") or (Path(__file__).resolve().parent.parent / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "ptg.sqlite3"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS players (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,                    -- نام کامل (نمایش در جدول)
    first_name TEXT NOT NULL DEFAULT '',
    last_name TEXT NOT NULL DEFAULT '',
    username TEXT NOT NULL DEFAULT '',     -- نام کاربری ورود
    password_hash TEXT NOT NULL DEFAULT '',
    student_id TEXT NOT NULL DEFAULT '',
    major TEXT NOT NULL DEFAULT '',        -- رشتهٔ تحصیلی
    bio TEXT NOT NULL DEFAULT '',          -- دربارهٔ من (پروفایل)
    phone TEXT NOT NULL DEFAULT '',
    recover_token TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    ip TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_player_token ON players(recover_token);

CREATE TABLE IF NOT EXISTS rounds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id INTEGER NOT NULL,
    puzzle_key TEXT NOT NULL,        -- hash(code) — مرجع بازسازی در پایان دور
    puzzle_title TEXT NOT NULL DEFAULT '',  -- نام پازل برای بازسازی سمت سرور
    mode TEXT NOT NULL,
    lang TEXT NOT NULL,
    level INTEGER NOT NULL,
    lines INTEGER NOT NULL,
    issued_at INTEGER NOT NULL,
    seen_at INTEGER,                 -- وقتی داوطلب «شروع» را زد
    finished_at INTEGER,
    status TEXT NOT NULL DEFAULT 'issued', -- issued | playing | done
    correct_order TEXT NOT NULL DEFAULT '' -- ترتیب درست، فقط سمت سرور (JSON)
);
CREATE INDEX IF NOT EXISTS idx_rounds_player ON rounds(player_id);

CREATE TABLE IF NOT EXISTS scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id INTEGER,
    name TEXT NOT NULL,
    student_id TEXT NOT NULL DEFAULT '',
    major TEXT NOT NULL DEFAULT '',
    mode TEXT NOT NULL,
    lang TEXT NOT NULL,
    level INTEGER NOT NULL,
    lines TEXT NOT NULL,
    score INTEGER NOT NULL,
    client_score INTEGER,
    win INTEGER NOT NULL,
    time_left INTEGER,
    duration_ms INTEGER,
    created_at INTEGER NOT NULL,
    ip TEXT,
    round_id INTEGER
);
CREATE INDEX IF NOT EXISTS idx_scores_rank ON scores(win DESC, score DESC, created_at ASC);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS flags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    round_id INTEGER,
    player_id INTEGER,
    reason TEXT NOT NULL,
    detail TEXT,
    created_at INTEGER NOT NULL
);
"""


_ready = {"at": 0.0}


def ensure_ready() -> None:
    """اگر دیتابیس تازه/خالی باشد، جدول‌ها را همین‌جا می‌سازد (مقاوم به حذف فایل)."""
    now = time.time()
    if now - _ready["at"] < 2:
        return
    with connect() as con:
        row = con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='players'").fetchone()
        if not row:
            con.executescript(_SCHEMA)
    init()
    _ready["at"] = now


def backup_bytes() -> bytes:
    """کپی سازگار از کل دیتابیس — حتی وقتی WAL فعال است.

    از API رسمی sqlite3.backup استفاده می‌کند تا فایل نیمه‌نوشته تحویل نشود.
    """
    import tempfile

    fd, tmp = tempfile.mkstemp(suffix=".sqlite3")
    os.close(fd)
    try:
        src = sqlite3.connect(DB_PATH)
        dst = sqlite3.connect(tmp)
        try:
            with dst:
                src.backup(dst)
        finally:
            dst.close()
            src.close()
        return Path(tmp).read_bytes()
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA foreign_keys=ON")
    return con


def init() -> None:
    with connect() as con:
        con.executescript(_SCHEMA)
        cols = {r["name"] for r in con.execute("PRAGMA table_info(rounds)")}
        pcols = {r["name"] for r in con.execute("PRAGMA table_info(players)")}
        if "blocked" not in pcols:
            con.execute("ALTER TABLE players ADD COLUMN blocked INTEGER NOT NULL DEFAULT 0")
        for add in [
            ("student_id", "TEXT NOT NULL DEFAULT ''"),
            ("phone", "TEXT NOT NULL DEFAULT ''"),
            ("first_name", "TEXT NOT NULL DEFAULT ''"),
            ("last_name", "TEXT NOT NULL DEFAULT ''"),
            ("username", "TEXT NOT NULL DEFAULT ''"),
            ("password_hash", "TEXT NOT NULL DEFAULT ''"),
            ("major", "TEXT NOT NULL DEFAULT ''"),
        ]:
            if add[0] not in pcols:
                con.execute(f"ALTER TABLE players ADD COLUMN {add[0]} {add[1]}")
        if "avatar" not in pcols:
            con.execute("ALTER TABLE players ADD COLUMN avatar TEXT NOT NULL DEFAULT ''")
        if "bio" not in pcols:
            con.execute("ALTER TABLE players ADD COLUMN bio TEXT NOT NULL DEFAULT ''")
        scols = {r["name"] for r in con.execute("PRAGMA table_info(scores)")}
        if "student_id" not in scols:
            con.execute("ALTER TABLE scores ADD COLUMN student_id TEXT NOT NULL DEFAULT ''")
        if "major" not in scols:
            con.execute("ALTER TABLE scores ADD COLUMN major TEXT NOT NULL DEFAULT ''")
        con.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_players_sid ON players(student_id) WHERE student_id <> ''")
        con.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_players_un  ON players(username)   WHERE username   <> ''")
        fcols = {r["name"] for r in con.execute("PRAGMA table_info(flags)")}
        if "score_id" not in fcols:
            con.execute("ALTER TABLE flags ADD COLUMN score_id INTEGER")
        rcols = {r["name"] for r in con.execute("PRAGMA table_info(rounds)")}
        if "stage" not in rcols:
            con.execute("ALTER TABLE rounds ADD COLUMN stage INTEGER NOT NULL DEFAULT 0")
        if "stage_key" not in rcols:
            con.execute("ALTER TABLE rounds ADD COLUMN stage_key TEXT NOT NULL DEFAULT ''")
        scols2 = {r["name"] for r in con.execute("PRAGMA table_info(scores)")}
        if "stage" not in scols2:
            con.execute("ALTER TABLE scores ADD COLUMN stage INTEGER NOT NULL DEFAULT 0")
        for add in [
            ("puzzle_title", "TEXT NOT NULL DEFAULT ''"),
            ("correct_order", "TEXT NOT NULL DEFAULT ''"),
            ("seconds", "INTEGER NOT NULL DEFAULT 30"),
            ("bonus", "INTEGER NOT NULL DEFAULT 2"),
            ("fixed", "INTEGER NOT NULL DEFAULT 0"),
            ("clicks", "TEXT NOT NULL DEFAULT '[]'"),
            ("mistakes", "INTEGER NOT NULL DEFAULT 0"),
        ]:
            if add[0] not in cols:
                con.execute(f"ALTER TABLE rounds ADD COLUMN {add[0]} {add[1]}")


# ---------------- players ----------------
def create_player(name: str, recover_token: str, ip: str, *, student_id: str = "", phone: str = "",
                  first_name: str = "", last_name: str = "", username: str = "",
                  password_hash: str = "", major: str = "") -> int:
    with connect() as con:
        cur = con.execute(
            """INSERT INTO players (name, first_name, last_name, username, password_hash,
                                    student_id, major, phone, recover_token, created_at, ip)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (name, first_name, last_name, username, password_hash,
             student_id, major, phone, recover_token, int(time.time()), ip),
        )
        return int(cur.lastrowid)


def find_player_by_username(username: str):
    with connect() as con:
        row = con.execute("SELECT * FROM players WHERE lower(username)=lower(?) LIMIT 1",
                          (username,)).fetchone()
    return dict(row) if row else None


def major_stats():
    """چند نفر از هر رشته شرکت کرده‌اند + چند بازی."""
    with connect() as con:
        rows = con.execute("""
            SELECT COALESCE(NULLIF(major,''),'نامشخص') AS major,
                   COUNT(*) AS players,
                   (SELECT COUNT(*) FROM scores s JOIN players p2 ON p2.id=s.player_id
                     WHERE COALESCE(NULLIF(p2.major,''),'نامشخص') = COALESCE(NULLIF(p.major,''),'نامشخص')) AS plays
            FROM players p GROUP BY major ORDER BY players DESC
        """).fetchall()
    return [dict(r) for r in rows]


def find_player_by_sid(student_id: str):
    with connect() as con:
        row = con.execute("SELECT * FROM players WHERE student_id=? ORDER BY id DESC LIMIT 1",
                          (student_id,)).fetchone()
    return dict(row) if row else None


def update_player(player_id: int, name: str, phone: str, recover_token: str,
                  major: str | None = None) -> None:
    with connect() as con:
        if major is None:
            con.execute("UPDATE players SET name=?, phone=?, recover_token=? WHERE id=?",
                        (name, phone, recover_token, player_id))
        else:
            con.execute("UPDATE players SET name=?, phone=?, major=?, recover_token=? WHERE id=?",
                        (name, phone, major, recover_token, player_id))


def set_password(player_id: int, password_hash: str) -> None:
    with connect() as con:
        con.execute("UPDATE players SET password_hash=? WHERE id=?", (password_hash, player_id))


def get_player_by_token(recover_token: str):
    with connect() as con:
        row = con.execute("SELECT * FROM players WHERE recover_token=?", (recover_token,)).fetchone()
    return dict(row) if row else None


def get_player(player_id: int):
    with connect() as con:
        row = con.execute("SELECT * FROM players WHERE id=?", (player_id,)).fetchone()
    return dict(row) if row else None


# ---------------- rounds ----------------
def create_round(player_id: int, puzzle_key: str, puzzle_title: str, mode: str, lang: str,
                 level: int, lines: int, correct_order: str, seconds: int = 30, bonus: int = 2) -> int:
    with connect() as con:
        cur = con.execute(
            "INSERT INTO rounds (player_id, puzzle_key, puzzle_title, mode, lang, level, lines, correct_order, seconds, bonus, issued_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (player_id, puzzle_key, puzzle_title, mode, lang, level, lines, correct_order, seconds, bonus, int(time.time())),
        )
        return int(cur.lastrowid)


def get_round(round_id: int):
    with connect() as con:
        row = con.execute("SELECT * FROM rounds WHERE id=?", (round_id,)).fetchone()
    return dict(row) if row else None


def bump_round_state(round_id: int, add_fixed: int = 0, add_mistake: int = 0, click=None, status=None) -> dict:
    """به‌روزرسانی اتمیک وضعیت دور (برای تأیید کلیک‌ها)."""
    with connect() as con:
        row = con.execute("SELECT fixed, clicks, mistakes FROM rounds WHERE id=?", (round_id,)).fetchone()
        fixed = int(row["fixed"]) + add_fixed
        mistakes = int(row["mistakes"]) + add_mistake
        clicks = json.loads(row["clicks"] or "[]")
        if click is not None:
            clicks.append(click)
        sets = "fixed=?, clicks=?, mistakes=?"
        vals = [fixed, json.dumps(clicks), mistakes]
        if status:
            sets += ", status=?"
            vals.append(status)
        con.execute(f"UPDATE rounds SET {sets} WHERE id=?", (*vals, round_id))
        return {"fixed": fixed, "mistakes": mistakes, "clicks": len(clicks)}


def mark_round(round_id: int, **fields) -> None:
    if not fields:
        return
    cols = ", ".join(f"{k}=?" for k in fields)
    with connect() as con:
        con.execute(f"UPDATE rounds SET {cols} WHERE id=?", (*fields.values(), round_id))


# ---------------- scores ----------------
def add_score(**row) -> int:
    keys = ",".join(row.keys())
    qs = ",".join("?" for _ in row)
    with connect() as con:
        claimed = con.execute(
            "UPDATE rounds SET status='done', finished_at=? WHERE id=? AND status IN ('issued','playing')",
            (int(time.time()), row["round_id"]),
        )
        if not claimed.rowcount:
            return 0
        cur = con.execute(f"INSERT INTO scores ({keys}) VALUES ({qs})", tuple(row.values()))
        return int(cur.lastrowid)


def stage_scores():
    """Only the first recorded result per account for the current stage."""
    cfg = get_active()
    key = f"{int(cfg['stage'])}:{int(cfg['start_at'])}"
    with connect() as con:
        rows = con.execute("""
            SELECT name, score, win, lines, time_left AS timeLeft
            FROM scores WHERE id IN (
                SELECT MIN(s.id) FROM scores s JOIN rounds r ON r.id=s.round_id
                WHERE r.stage_key=? GROUP BY s.player_id
            ) ORDER BY win DESC, score DESC, id LIMIT 20
        """, (key,)).fetchall()
    return [dict(r) for r in rows]


def top_scores(limit: int = 20):
    with connect() as con:
        rows = con.execute(
            "SELECT name, mode, lang, level, lines, score, win, time_left AS timeLeft, created_at AS at "
            "FROM scores ORDER BY win DESC, score DESC, created_at ASC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------- settings (مسابقهٔ فعال) ----------------
ACTIVE_DEFAULT = {
    "mode": "sort", "lang": "js", "level": 2,
    "time": 30, "shields": 1, "bonus": 2, "stage": 1, "open": 1,
    "title": "مرحلهٔ ۱",
    "auto": 0, "start_at": 0, "end_at": 0,
}


def get_setting(key: str) -> str | None:
    with connect() as con:
        row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else None


def set_setting(key: str, value: str) -> None:
    with connect() as con:
        con.execute(
            "INSERT INTO settings (key, value, updated_at) VALUES (?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (key, value, int(time.time())),
        )


def get_active() -> dict:
    import json as _json
    raw = get_setting("active")
    if not raw:
        return dict(ACTIVE_DEFAULT)
    try:
        cfg = dict(ACTIVE_DEFAULT)
        cfg.update(_json.loads(raw))
        return cfg
    except Exception:
        return dict(ACTIVE_DEFAULT)


def set_active(cfg: dict) -> dict:
    import json as _json
    cur = get_active()
    cur.update({k: v for k, v in cfg.items() if v is not None})
    set_setting("active", _json.dumps(cur, ensure_ascii=False))
    return cur


# ---------------- ادمین (نسخهٔ ۶ — روی همان دیتابیس) ----------------
def audit(actor: str, action: str, detail: str = "") -> None:
    with connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL,
            actor TEXT NOT NULL DEFAULT 'system', action TEXT NOT NULL,
            detail TEXT NOT NULL DEFAULT '')""")
        con.execute("INSERT INTO audit(at,actor,action,detail) VALUES (?,?,?,?)",
                    (int(time.time()), actor, action, detail[:500]))


def recent_audit(limit: int = 50) -> list[dict]:
    with connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL,
            actor TEXT NOT NULL DEFAULT 'system', action TEXT NOT NULL,
            detail TEXT NOT NULL DEFAULT '')""")
        rows = con.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_settings() -> dict:
    with connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at INTEGER NOT NULL)""")
        rows = con.execute("SELECT key,value FROM settings").fetchall()
    s = {r["key"]: r["value"] for r in rows}
    s.pop("admin_password_hash", None)
    s.setdefault("site_title", "PLAY THE GAME")
    s.setdefault("site_subtitle", "انجمن علمی علوم کامپیوتر — دانشگاه ملایر")
    s.setdefault("registration_open", "1")
    s.setdefault("majors", json.dumps(MAJORS_DEFAULT, ensure_ascii=False))
    return s


MAJORS_DEFAULT = [
    "علوم کامپیوتر", "مهندسی کامپیوتر", "مهندسی نرم‌افزار",
    "مهندسی فناوری اطلاعات (IT)", "مهندسی برق", "مهندسی پزشکی",
    "ریاضیات و کاربردها", "آمار", "مهندسی مکانیک", "مهندسی عمران", "سایر رشته‌ها",
]


def set_blocked(pid: int, blocked: int) -> None:
    with connect() as con:
        cols = {r["name"] for r in con.execute("PRAGMA table_info(players)")}
        if "blocked" not in cols:
            con.execute("ALTER TABLE players ADD COLUMN blocked INTEGER NOT NULL DEFAULT 0")
        con.execute("UPDATE players SET blocked=? WHERE id=?", (1 if blocked else 0, pid))


def release_student_id(pid: int) -> None:
    with connect() as con:
        con.execute("UPDATE players SET student_id='' WHERE id=?", (pid,))


def delete_player(pid: int) -> None:
    with connect() as con:
        con.execute("DELETE FROM scores WHERE player_id=?", (pid,))
        con.execute("DELETE FROM rounds WHERE player_id=?", (pid,))
        con.execute("DELETE FROM players WHERE id=?", (pid,))


def all_scores(limit: int = 200) -> list[dict]:
    with connect() as con:
        rows = con.execute("""
            SELECT s.id, s.name, COALESCE(p.username,'') AS username,
                   COALESCE(p.student_id,'') AS student_id, COALESCE(p.major,'') AS major,
                   COALESCE(s.stage,0) AS stage, s.mode, s.lang, s.level, s.lines,
                   s.score, s.win, s.time_left, COALESCE(fl.flag,'') AS flag, s.created_at
            FROM scores s
            LEFT JOIN players p ON p.id = s.player_id
            LEFT JOIN (SELECT score_id, GROUP_CONCAT(reason) AS flag FROM flags GROUP BY score_id) fl
                   ON fl.score_id = s.id
            ORDER BY s.score DESC, s.time_left DESC, s.created_at ASC
            LIMIT ?
        """, (limit,)).fetchall()
    return [dict(r) for r in rows]


def list_players(search: str = ""):
    """برای ادمین: هر شرکت‌کننده + بهترین امتیازش."""
    q = """SELECT p.id, p.name, p.username, p.student_id, p.major, p.phone, p.created_at,
                  COALESCE(p.blocked,0) AS blocked,
                  COALESCE(MAX(s.score), 0) AS best,
                  COUNT(s.id) AS plays
           FROM players p LEFT JOIN scores s ON s.player_id = p.id"""
    args: tuple = ()
    if search:
        q += " WHERE p.name LIKE ? OR p.username LIKE ? OR p.student_id LIKE ? OR p.major LIKE ?"
        args = (f"%{search}%",) * 4
    q += " GROUP BY p.id ORDER BY p.id DESC LIMIT 500"
    with connect() as con:
        rows = con.execute(q, args).fetchall()
    return [dict(r) for r in rows]


def list_players_all():
    """برای ادمین: هر شرکت‌کننده + بهترین امتیازش."""
    with connect() as con:
        rows = con.execute("""
            SELECT p.id, p.name, p.username, p.student_id, p.major, p.phone, p.created_at,
                   COALESCE(MAX(s.score), 0) AS best,
                   COUNT(s.id) AS plays
            FROM players p LEFT JOIN scores s ON s.player_id = p.id
            GROUP BY p.id ORDER BY p.id DESC
        """).fetchall()
    return [dict(r) for r in rows]


def export_csv() -> str:
    import csv, io
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["name", "username", "student_id", "major", "phone", "mode", "lang", "level", "lines", "score", "win", "created_at"])
    with connect() as con:
        rows = con.execute("""
            SELECT p.name, p.username, p.student_id, p.major, p.phone, s.mode, s.lang, s.level, s.lines, s.score, s.win, s.created_at
            FROM scores s LEFT JOIN players p ON p.id = s.player_id
            ORDER BY s.win DESC, s.score DESC
        """).fetchall()
    for r in rows:
        w.writerow([r["name"], r["username"], r["student_id"], r["major"], r["phone"], r["mode"], r["lang"], r["level"],
                    r["lines"], r["score"], r["win"], time.strftime("%Y-%m-%d %H:%M", time.localtime(r["created_at"] or 0))])
    return buf.getvalue()


def delete_all_scores() -> int:
    with connect() as con:
        n = con.execute("SELECT COUNT(*) FROM scores").fetchone()[0]
        con.execute("DELETE FROM scores")
    return int(n)


# ---------------- flags ----------------
def add_flag(reason: str, detail: str, round_id: int | None = None, player_id: int | None = None) -> None:
    with connect() as con:
        con.execute(
            "INSERT INTO flags (round_id, player_id, reason, detail, created_at) VALUES (?,?,?,?,?)",
            (round_id, player_id, reason, detail, int(time.time())),
        )


def flag_count() -> int:
    with connect() as con:
        return int(con.execute("SELECT COUNT(*) FROM flags").fetchone()[0])


# ---------------- پروفایل و افتخارات ----------------
def update_profile(pid: int, *, first_name=None, last_name=None, phone=None,
                   major=None, avatar=None, bio=None) -> None:
    """تکمیل/ویرایش پروفایل. فقط فیلدهای داده‌شده تغییر می‌کنند."""
    fields, vals = [], []
    if first_name is not None or last_name is not None:
        row = get_player(pid) or {}
        fn = first_name if first_name is not None else row.get("first_name", "")
        ln = last_name if last_name is not None else row.get("last_name", "")
        fields += ["first_name=?", "last_name=?", "name=?"]
        vals += [fn, ln, (f"{fn} {ln}".strip() or row.get("name", ""))]
    for col, val in (("phone", phone), ("major", major), ("avatar", avatar), ("bio", bio)):
        if val is not None:
            fields.append(f"{col}=?")
            vals.append(val)
    if not fields:
        return
    vals.append(pid)
    with connect() as con:
        con.execute(f"UPDATE players SET {', '.join(fields)} WHERE id=?", tuple(vals))


def stage_attempt_done(pid: int, stage_key: str) -> bool:
    """آیا این بازیکن دورِ تمام‌شده‌ای در همین مرحله دارد؟ (هر مرحله یک‌بار)"""
    if not stage_key:
        return False
    with connect() as con:
        row = con.execute(
            "SELECT 1 FROM rounds WHERE player_id=? AND stage_key=? AND status='done' LIMIT 1",
            (pid, stage_key),
        ).fetchone()
    return bool(row)


def release_open_rounds(pid: int, stage_key: str) -> None:
    """دورهای نیمه‌کارهٔ همین مرحله را «منقضی» کن تا دور تازه جایگزین شود.

    فقط دورهای تمام‌شده باعث قفل‌شدن مرحله می‌شوند؛ دور نیمه‌کاره امتیازی ندارد.
    """
    if not stage_key:
        return
    with connect() as con:
        con.execute(
            "UPDATE rounds SET status='expired', finished_at=? "
            "WHERE player_id=? AND stage_key=? AND status IN ('issued','playing')",
            (int(time.time()), pid, stage_key),
        )


def stage_result(pid: int, stage_key: str) -> dict | None:
    """بهترین نتیجهٔ این بازیکن در همین مرحله (برای نمایش «قبلاً بازی کردی»)."""
    if not stage_key:
        return None
    with connect() as con:
        row = con.execute(
            "SELECT r.id, s.score, s.win FROM rounds r "
            "LEFT JOIN scores s ON s.round_id = r.id "
            "WHERE r.player_id=? AND r.stage_key=? AND r.status='done' "
            "ORDER BY COALESCE(s.score,0) DESC LIMIT 1",
            (pid, stage_key),
        ).fetchone()
    return dict(row) if row else None


def player_badges(pid: int) -> dict:
    """افتخارات یک بازیکن به تفکیک موضوع بازی.
    برای هر بازی (mode): بهترین امتیاز، تعداد برد، تعداد بازی — و نشان به‌دست‌آمده."""
    with connect() as con:
        rows = con.execute(
            """SELECT mode,
                      COUNT(*)                                   AS plays,
                      SUM(CASE WHEN win=1 THEN 1 ELSE 0 END)     AS wins,
                      MAX(CASE WHEN win=1 THEN score END)        AS best_win,
                      MAX(score)                                 AS best_score
               FROM scores WHERE player_id=? GROUP BY mode""",
            (pid,),
        ).fetchall()
    out = {}
    for r in rows:
        out[r["mode"]] = {
            "plays": int(r["plays"] or 0),
            "wins": int(r["wins"] or 0),
            "best_win": int(r["best_win"] or 0),
            "best_score": int(r["best_score"] or 0),
        }
    return out


def player_profile(pid: int) -> dict | None:
    """همهٔ چیزی که پنل کاربر لازم دارد — بدون هیچ فیلد حساس."""
    row = get_player(pid)
    if not row:
        return None
    badges = player_badges(pid)
    with connect() as con:
        agg = con.execute(
            "SELECT COUNT(*) AS plays, COALESCE(MAX(score),0) AS best, "
            "COALESCE(SUM(CASE WHEN win=1 THEN 1 ELSE 0 END),0) AS wins "
            "FROM scores WHERE player_id=?",
            (pid,),
        ).fetchone()
        rank = con.execute(
            "SELECT COUNT(DISTINCT player_id) AS better FROM scores "
            "WHERE score > (SELECT COALESCE(MAX(score),0) FROM scores WHERE player_id=?)",
            (pid,),
        ).fetchone()
    return {
        "id": row["id"],
        "name": row.get("name", ""),
        "first_name": row.get("first_name", ""),
        "last_name": row.get("last_name", ""),
        "username": row.get("username", ""),
        "student_id": row.get("student_id", ""),
        "major": row.get("major", ""),
        "phone": row.get("phone", ""),
        "avatar": row.get("avatar", ""),
        "bio": row.get("bio", ""),
        "created_at": row.get("created_at", 0),
        "plays": int(agg["plays"] or 0),
        "wins": int(agg["wins"] or 0),
        "best": int(agg["best"] or 0),
        "better_than": int(rank["better"] or 0),
        "badges": badges,
    }
