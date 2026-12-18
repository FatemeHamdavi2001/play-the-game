# ============================================================
# PLAY THE GAME — ایمیج آماده برای Docker / Altare Docker Apps
# ------------------------------------------------------------
# فقط پایتون استاندارد. بدون pip install، بدون Node، بدون CDN.
#
# ساخت:
#   docker build -t ghcr.io/<user>/ptg:9 .
#   docker push ghcr.io/<user>/ptg:9
#
# اجرا (محلی):
#   docker run -p 8000:8000 -v ptgdata:/data \
#     -e SECRET_KEY=$(openssl rand -hex 32) ghcr.io/<user>/ptg:9
# ============================================================
FROM python:3.12-slim

# بدون بایت‌کد اضافه، لاگ بی‌بافر (برای پنل لاگ Altare)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/data \
    PORT=8000 \
    TZ=Asia/Tehran

WORKDIR /app

# کد سرور + بازی + فونت‌ها
COPY src/     ./src/
COPY public/  ./public/
COPY assets/  ./assets/
COPY base/    ./base/
COPY scripts/ ./scripts/
RUN python scripts/build.py
ARG PTG_REVISION=local
ENV PTG_REVISION=$PTG_REVISION

# پوشهٔ داده — Altare این را روی دیسک دائمی mount می‌کند
RUN mkdir -p /data

EXPOSE 8000

# Altare/میزبان‌های ابری خودشان $PORT می‌دهند؛ مقادیر پیش‌فرض بالا فقط برای اجرای محلی است
# Altare ممکن است فقط SERVER_PORT را تزریق کند — هر دو پورت بررسی می‌شوند
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import os,urllib.request as u;p=(os.environ.get('PORT') or os.environ.get('SERVER_PORT') or '8000');p=p if p.isdigit() else '8000';u.urlopen('http://127.0.0.1:'+p+'/healthz',timeout=4)"]

CMD ["python", "-m", "src.server"]
