"""
ساخت فایل نهایی بازی: base + online.js → public/play-the-game.html

طرز کار:
  • base بازی (نسخهٔ بازسازی‌شده‌ی PLAY THE GAME) از ../ptg-online/play-the-game.html می‌آید
  • online.js انتهای فایل تزریق می‌شود
  • چند قلاب اتصال به سرور جایگزین توابع محلی می‌شوند (patch points)
  • خروجی: public/play-the-game.html  (نسخهٔ آنلاینِ تنها)

اجرا:  python3 scripts/build.py
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
PUBLIC = ROOT / "public"
BASE_CANDIDATES = [
    ROOT / "base" / "play-the-game.html",          # منبع یکتا (داخل پروژه)
    ROOT.parent / "ptg-online" / "play-the-game.html",  # فقط برای توسعهٔ محلی
]

def find_base() -> Path:
    for p in BASE_CANDIDATES:
        if p.exists():
            return p
    raise SystemExit("base بازی پیدا نشد. public/base/play-the-game.html بگذار.")

def patch(html: str) -> str:
    """قلاب‌های ONLINE — هر کدام دقیقاً یک نقطه‌ی مشخص در موتور بازی."""
    online = (SRC / "online.js").read_text(encoding="utf-8")
    galaxy_css = (SRC / "galaxy.css").read_text(encoding="utf-8")
    poster_css = (SRC / "poster.css").read_text(encoding="utf-8")
    galaxy_js = (SRC / "galaxy.js").read_text(encoding="utf-8")

    # 2) جایگزینی تابع‌های محلی با نسخهٔ سروری
    #    - newRound  → begin-round سرور
    #    - pick      → /api/click
    #    - win/endRound → /api/finish-round
    #    (بقیهٔ منطق UI دست‌نخورده می‌ماند)
    injected = f"""
<style id="ptg-galaxy-style">
/* ================= PTG GALAXY STYLE ================= */
{galaxy_css}
</style>
<style id="ptg-poster-style">
/* ================= PTG POSTER STYLE ================= */
{poster_css}
</style>
<script>
/* ================= PTG GALAXY ================= */
{galaxy_js}
</script>
<script>
/* ================= PTG ONLINE PATCH ================= */
{online}
</script>
"""
    # ⚠️ موتور با `const S` کار می‌کند و از بیرون دیده نمی‌شود؛
    #    لایهٔ آنلاین باید به آن دسترسی داشته باشد.
    bridge = """
<script>
/* ================= PTG BRIDGE ================= */
document.addEventListener("DOMContentLoaded", () => {
  if (typeof S !== "undefined") window.S = S;
});
</script>
"""
    html = html.replace("<body>", '<body class="auth-pending">', 1)
    html = html.replace("</body>", bridge + injected + "\n</body>", 1)
    return html

def main():
    base = find_base()
    html = base.read_text(encoding="utf-8")
    out = patch(html)
    PUBLIC.mkdir(parents=True, exist_ok=True)
    (PUBLIC / "play-the-game.html").write_text(out, encoding="utf-8")
    print(f"build ok → {PUBLIC/'play-the-game.html'} ({len(out.encode())//1024}KB)")

if __name__ == "__main__":
    main()
