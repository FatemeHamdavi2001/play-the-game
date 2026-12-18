# 🎮 PLAY THE GAME

> بازی رقابتی و آموزشی برنامه‌نویسی — ساختهٔ **انجمن علمی علوم کامپیوتر، دانشگاه ملایر**

**PLAY THE GAME** یک وب‌اپلیکیشن آمادهٔ برگزاری مسابقه است: هر شرکت‌کننده ثبت‌نام می‌کند،
در هر مرحله یک چالش کد می‌گیرد، خط‌های به‌هم‌ریخته را به ترتیب درست می‌چیند و در جدول
افتخار با بقیه رقابت می‌کند. برگزارکننده از یک پنل اختصاصی، بازی هر مرحله را تعیین
می‌کند تا همه دقیقاً یک چالش یکسان و شرایط یکسان داشته باشند.

بدون وابستگی بیرونی اجرا می‌شود: فقط **پایتون** و کتابخانهٔ استاندارد آن. نه `pip`، نه
Node، نه CDN و نه اینترنت هنگام اجرا.

---

## ✨ چه چیزی داخلش هست؟

### ۱۳ چالش، ۴ زبان، ۳ سطح
- ۱۳ بازی مستقل در حوزه‌های الگوریتم و ساختمان داده، نظریهٔ زبان‌ها، گراف و سیستم‌عامل؛
  از مرتب‌سازی کد و حدس خروجی تا هافمن، ماشین حالت، پل‌های کونیگزبرگ و زمان‌بندی پردازنده.
- چالش‌ها با چهار زبان **JavaScript، Python، C++ و Java** و سه سطح دشواری ارائه می‌شوند.

### حساب کاربری و پروفایل
- ثبت‌نام یک‌باره با مشخصات دانشجویی و ورود بعدی با نام کاربری و رمز عبور.
- پنل کاربر: آواتار، آمار شخصی (تعداد بازی، برد، بهترین امتیاز و جایگاه)، نشان‌های
  هر موضوع، ویرایش اطلاعات و تغییر رمز عبور.

### پنل برگزارکننده
- انتخاب بازی، زبان، سطح، مدت زمان، تعداد شیلد و پاداش زمانی برای هر مرحله.
- زمان‌بندی دستی یا خودکار با تاریخ و ساعت شروع؛ شمارش معکوس برای شرکت‌کنندگان.
- مدیریت بازیکنان (مسدودسازی، آزادسازی شمارهٔ دانشجویی، حذف) و تنظیمات سایت.
- مشاهدهٔ نتایج، خروجی CSV برای داوری و تغییر رمز ادمین.

### تجربهٔ بازی
- تایمر، شیلد برای بخشودن خطا و پاداش زمانی برای خط‌های درست.
- جدول افتخار زنده، آمار مشارکت به تفکیک رشتهٔ تحصیلی و صفحهٔ پیروزی با کد نهایی.
- طراحی واکنش‌گرا از موبایل تا دسکتاپ، فونت‌های محلی فارسی و کد، و احترام به
  `prefers-reduced-motion`.

### زیرساخت
- امتیاز و ترتیب درست فقط سمت سرور نگهداری و محاسبه می‌شود؛ کلاینت هیچ‌گاه پاسخ را نمی‌بیند.
- رمزها با PBKDF2-SHA256 هش می‌شوند و نشست‌ها با توکن امضاشده مدیریت می‌شوند.
- داده‌ها در یک دیتابیس SQLite با WAL نگه‌داری می‌شوند؛ بکاپ یعنی کپی یک پوشه.

---

## ✅ پیش‌نیازها

| مورد | نسخهٔ پیشنهادی |
|---|---|
| پایتون | ۳٫۱۰ یا بالاتر (تست‌شده روی ۳٫۱۲) |
| مرورگر | نسخهٔ به‌روز کروم، فایرفاکس، سافاری یا اج |
| سیستم | ویندوز، مک یا لینوکس |

هیچ پکیج اضافه‌ای لازم نیست. (برای دیپلوی، Docker هم پشتیبانی می‌شود.)

---

## 🚀 اجرای سریع

### ویندوز
روی **`run.bat`** دابل‌کلیک کنید. اگر پایتون نصب نیست، از
[python.org](https://www.python.org/downloads/) نصب کنید و تیک
**Add Python to PATH** را بزنید.

### مک / لینوکس
```bash
bash run.sh
```

اسکریپت، خروجی بازی را در صورت نیاز می‌سازد، سرور را روی پورت `8000` بالا می‌آورد و
مرورگر را باز می‌کند:

- بازی: <http://localhost:8000>
- پنل برگزارکننده: <http://localhost:8000/admin>

آدرس شبکهٔ محلی هم در ترمینال چاپ می‌شود؛ با همان آدرس می‌توانید از گوشی‌های متصل به
همان وای‌فای بازی کنید.

### اجرای دستی
```bash
# فقط پس از تغییر در src/ لازم است
python3 scripts/build.py

SECRET_KEY=یک-کلید-تصادفی-بلند \
ADMIN_PASSWORD=رمز-دلخواه-پنل \
PORT=8000 \
python3 -m src.server
```

> ⚠️ اگر `ADMIN_PASSWORD` را تعیین نکنید، سرور یک رمز تصادفی می‌سازد و **یک‌بار** در
> لاگ چاپ می‌کند؛ همان را برای ورود به `/admin` بردارید و از پنل عوضش کنید.

اگر رمز پنل را فراموش کردید، سرور را ببندید و `reset-admin-password.py` (یا
`reset-admin-password.bat` در ویندوز) را اجرا کنید.

---

## ⚙️ تنظیمات

| متغیر محیطی | پیش‌فرض | توضیح |
|---|---|---|
| `SECRET_KEY` | خودکار در `DATA_DIR` | کلید امضای نشست‌ها. اگر ست نشود، یک‌بار ساخته و در `DATA_DIR/.session_key` نگه داشته می‌شود تا نشست‌ها با ری‌استارت باطل نشوند. |
| `ADMIN_PASSWORD` | رمز تصادفی | اگر ست شود، در هر بوت روی پنل اعمال می‌شود. اگر نباشد، یک رمز تصادفی ساخته و یک‌بار در لاگ چاپ می‌شود. |
| `DATA_DIR` | `./data` | محل نگه‌داری دیتابیس. در داکر روی `/data` تنظیم شده است. |
| `PORT` | `8000` | پورت شنود سرور. |

---

## 🛠 ساخت خروجی بازی

سورس در `src/` و خروجی نهایی در `public/` قرار دارد. پس از هر تغییر در `src/`، خروجی را
دوباره بسازید:

```bash
python3 scripts/build.py
```

---

## 🐳 استقرار

### Docker
```bash
docker build -t play-the-game .
docker run -d -p 8000:8000 \
  -v ptgdata:/data \
  -e SECRET_KEY=$(openssl rand -hex 32) \
  -e ADMIN_PASSWORD=رمز-دلخواه \
  play-the-game
```

- پورت پیش‌فرض: `8000`
- بررسی سلامت: `GET /healthz`
- دادهٔ پایدار: یک دیسک یا والیوم به `/data` وصل کنید؛ همهٔ داده‌ها همان‌جا می‌مانند.

ورک‌فلوی `.github/workflows/docker.yml` با هر push روی `main` ایمیج را می‌سازد و در
GitHub Container Registry منتشر می‌کند.

### روی سرور لینوکسی
راهنمای گام‌به‌گام برای systemd، Nginx، HTTPS و بکاپ در فایل
[`راهنمای-استقرار-روی-سرور.md`](راهنمای-استقرار-روی-سرور.md) آمده است.

---

## 🧭 راهنماهای پروژه

| فایل | برای چه کسی |
|---|---|
| [`شروع-از-اینجا.txt`](شروع-از-اینجا.txt) | مرور سریع برای اجرای محلی |
| [`راهنمای-اجرا-روی-سیستم.md`](راهنمای-اجرا-روی-سیستم.md) | اجرا روی سیستم شخصی، قدم به قدم |
| [`راهنمای-استقرار-روی-سرور.md`](راهنمای-استقرار-روی-سرور.md) | دیپلوی، دامنه، HTTPS، بکاپ |
| [`راهنمای-Altare-قدم-به-قدم.md`](راهنمای-Altare-قدم-به-قدم.md) | انتشار روی پلتفرم Altare |
| [`راهنمای-GitHub.md`](راهنمای-GitHub.md) | گذاشتن پروژه روی GitHub |

---

## 📄 مجوز

این پروژه برای استفادهٔ انجمن علمی علوم کامپیوتر دانشگاه ملایر توسعه یافته است.
برای استفادهٔ مجدد، با نگه‌دارندگان پروژه تماس بگیرید.

---

<br>

## English

**PLAY THE GAME** is a self-hosted, competitive coding-puzzle game built for university
computer-science events. Players register, receive one challenge per stage, reorder
scrambled code lines and compete on a live leaderboard, while organizers configure each
stage from a dedicated admin panel.

**Highlights**
- 13 independent challenge types across algorithms, data structures, formal languages,
  graphs and operating systems, offered in JavaScript, Python, C++ and Java at 3 levels.
- Player accounts with profiles, badges per topic, editable details and password change.
- Organizer panel: stage settings, manual or scheduled start, player management,
  results with CSV export and site configuration.
- Server-side scoring and answer validation; PBKDF2-hashed passwords; signed sessions.
- Zero runtime dependencies beyond Python 3.10+ and the standard library, with SQLite storage.

**Quick start**
```bash
bash run.sh                   # or double-click run.bat on Windows
# game:  http://localhost:8000
# admin: http://localhost:8000/admin
```

**Manual run**
```bash
python3 scripts/build.py
SECRET_KEY=change-me ADMIN_PASSWORD=choose-a-strong-one PORT=8000 python3 -m src.server
```

**Configuration**

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | auto in `DATA_DIR` | Session signing key; generated once and stored if unset |
| `ADMIN_PASSWORD` | random, logged once | Applied on every boot when set; otherwise a random password is generated and printed once |
| `DATA_DIR` | `./data` | SQLite data directory (mounted at `/data` in Docker) |
| `PORT` | `8000` | Listening port |

**Deploy**
```bash
docker build -t play-the-game .
docker run -d -p 8000:8000 -v ptgdata:/data \
  -e SECRET_KEY=$(openssl rand -hex 32) -e ADMIN_PASSWORD=choose-a-strong-one \
  play-the-game
```
Health check: `GET /healthz`.

---

<sub>ساخته‌شده با ❤️ توسط انجمن علمی علوم کامپیوتر · دانشگاه ملایر</sub>
