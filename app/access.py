"""Yerel ağ erişim koruması (sahibi: Ahmet).

Aynı hotspot/Wi-Fi'deki herhangi bir cihaz sunucuya ulaşabildiği için:
1. Host başlığı yalnızca 'localhost' veya IP adresi olabilir (DNS rebinding koruması).
2. Durum değiştiren API istekleri özel başlık ister (X-KK-Client) → başka sitelerden CSRF engellenir.
3. Dizüstünün kendisi (loopback) dışındaki cihazlar 6 haneli PIN girer; PIN çerezi HttpOnly + SameSite=Strict.
   Başarısız denemeler IP başına ve toplamda sınırlanır.
4. /api yanıtları tarayıcı önbelleğine yazılmaz (no-store): öğrenci satırları telefonun diskinde kalmaz.
"""
import hashlib
import hmac
import ipaddress
import logging
import os
import secrets
import threading
import time

from fastapi import Request
from fastapi.responses import JSONResponse, RedirectResponse

log = logging.getLogger("kagitkopru.access")

CLIENT_HEADER = "x-kk-client"
COOKIE = "kk_auth"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# PIN olmadan açılabilen yollar (PIN sayfası ve onun stili)
PUBLIC_PATHS = {"/pin", "/api/pin", "/static/style.css", "/static/pin.js"}

FAIL_WINDOW_S = 300
FAIL_PER_IP = 5
FAIL_GLOBAL = 30

_pin = os.getenv("ACCESS_PIN", "").strip()
if not (len(_pin) == 6 and _pin.isdigit()):
    _pin = f"{secrets.randbelow(10**6):06d}"
    log.warning("ACCESS_PIN tanımlı değil; bu çalıştırma için rastgele PIN üretildi (yeniden başlatınca değişir).")
# Çerez değeri PIN'den türetilir: aynı PIN ile yeniden başlatmada telefon tekrar PIN istemez.
_token = hmac.new(_pin.encode(), b"kagitkopru-access-v1", hashlib.sha256).hexdigest()

_lock = threading.Lock()
_failures: list[tuple[float, str]] = []


def current_pin() -> str:
    return _pin


def is_loopback(request: Request) -> bool:
    host = request.client.host if request.client else ""
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _host_ok(request: Request) -> bool:
    raw = (request.headers.get("host") or "").strip()
    if raw.startswith("["):  # [::1]:8000
        name = raw[1:raw.find("]")] if "]" in raw else raw
    else:
        name = raw.rsplit(":", 1)[0] if raw.count(":") == 1 else raw
    if name == "localhost":
        return True
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return False


def _authed(request: Request) -> bool:
    if is_loopback(request):
        return True
    cookie = request.cookies.get(COOKIE, "")
    return bool(cookie) and hmac.compare_digest(cookie, _token)


def _too_many_failures(ip: str) -> bool:
    now = time.monotonic()
    with _lock:
        _failures[:] = [(t, a) for t, a in _failures if now - t < FAIL_WINDOW_S]
        per_ip = sum(1 for _, a in _failures if a == ip)
        return per_ip >= FAIL_PER_IP or len(_failures) >= FAIL_GLOBAL


def check_pin(request: Request, pin: str) -> tuple[bool, str]:
    ip = request.client.host if request.client else "?"
    if _too_many_failures(ip):
        return False, "Çok fazla hatalı deneme. 5 dakika sonra tekrar deneyin."
    if hmac.compare_digest((pin or "").strip(), _pin):
        return True, ""
    with _lock:
        _failures.append((time.monotonic(), ip))
    log.warning("Hatalı PIN denemesi (%s)", ip)
    return False, "PIN hatalı."


def set_auth_cookie(response) -> None:
    response.set_cookie(COOKIE, _token, httponly=True, samesite="strict", path="/", max_age=24 * 3600)


async def guard(request: Request, call_next):
    path = request.url.path

    if not _host_ok(request):
        return JSONResponse(status_code=400, content={"detail": "Geçersiz Host başlığı."})

    if path.startswith("/api/") and request.method not in SAFE_METHODS \
            and request.headers.get(CLIENT_HEADER) != "1":
        return JSONResponse(status_code=403, content={"detail": "İstek uygulama arayüzünden gelmiyor."})

    if path not in PUBLIC_PATHS and not _authed(request):
        if path.startswith("/api/"):
            return JSONResponse(status_code=401, content={"detail": "PIN gerekli. Sayfayı yenileyip PIN girin."})
        return RedirectResponse(url="/pin", status_code=303)

    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store" if path.startswith("/api/") else "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response
