"""Yerel ağ erişim koruması (sahibi: Ahmet).

Aynı hotspot/Wi-Fi'deki herhangi bir cihaz sunucuya ulaşabildiği için:
1. Host başlığı yalnızca 'localhost' veya IP adresi olabilir (DNS rebinding koruması).
2. Durum değiştiren API istekleri özel başlık ister (X-KK-Client) → başka sitelerden CSRF engellenir.
3. Dizüstünün kendisi (loopback) dışındaki cihazlar 6 haneli PIN girer; PIN çerezi HttpOnly + SameSite=Strict.
   Başarısız denemeler IP başına ve toplamda sınırlanır.
4. /api yanıtları tarayıcı önbelleğine yazılmaz (no-store): öğrenci satırları telefonun diskinde kalmaz.
"""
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
PUBLIC_PATHS = {"/pin", "/api/pin", "/static/style.css", "/static/pin.js",
                # PIN sayfasındaki marka görselleri (öğrenci verisi içermez)
                "/static/brand/logo-acik.svg", "/static/brand/simge-acik.svg", "/static/brand/favicon.svg",
                "/static/brand/favicon-32.png", "/static/brand/app-180.png", "/favicon.ico"}

FAIL_WINDOW_S = 300
FAIL_PER_IP = 5
FAIL_GLOBAL = 30

_pin = os.getenv("ACCESS_PIN", "").strip()
if not (len(_pin) == 6 and _pin.isascii() and _pin.isdigit()):
    _pin = f"{secrets.randbelow(10**6):06d}"
    log.warning("ACCESS_PIN tanımlı değil; bu çalıştırma için rastgele PIN üretildi (yeniden başlatınca değişir).")
# Çerezi PIN'den bağımsız üret. Sunucu yeniden başlayınca tekrar eşleşilir.
_token = secrets.token_urlsafe(32)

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
    return bool(cookie) and cookie.isascii() and hmac.compare_digest(cookie, _token)


def _too_many_failures(ip: str) -> bool:
    """IP başına 5 hatalı deneme / 5 dk. Genel sınır (30) aşıldığında yalnızca daha önce
    hata yapmış IP'ler durdurulur: saldırgan birçok IP'den yanlış PIN gönderse bile hiç hata
    yapmamış öğretmen telefonu doğru PIN'le girebilir (kilitlenerek hizmet engelleme yok).
    Saldırı altında her yeni IP en fazla bir deneme hakkı kazanır."""
    now = time.monotonic()
    with _lock:
        _failures[:] = [(t, a) for t, a in _failures if now - t < FAIL_WINDOW_S]
        per_ip = sum(1 for _, a in _failures if a == ip)
        return per_ip >= FAIL_PER_IP or (len(_failures) >= FAIL_GLOBAL and per_ip > 0)


def check_pin(request: Request, pin: str) -> tuple[bool, str]:
    ip = request.client.host if request.client else "?"
    if _too_many_failures(ip):
        return False, "Çok fazla hatalı deneme. 5 dakika sonra tekrar deneyin."
    if pin.isascii() and hmac.compare_digest(pin.strip(), _pin):
        return True, ""
    with _lock:
        _failures.append((time.monotonic(), ip))
    log.warning("Hatalı PIN denemesi")
    return False, "PIN hatalı."


def set_auth_cookie(response, request: Request) -> None:
    response.set_cookie(COOKIE, _token, secure=request.url.scheme == "https", httponly=True, samesite="strict", path="/", max_age=24 * 3600)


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

    if path == "/api/reset" and not is_loopback(request):
        return JSONResponse({"detail": "Sıfırlama yalnızca öğretmen bilgisayarında yapılabilir."}, 403)
    # JSON istekleri yalnızca kısa form alanları taşır. Fotoğraf ayrı sınırla işlenir.
    if path.startswith("/api/") and path.rstrip("/") != "/api/read" and request.method in ("POST", "PUT"):
        size = request.headers.get("content-length", "")
        if not size.isascii() or not size.isdigit() or len(size) > 8 or int(size) > 32768:
            return JSONResponse({"detail": "Form boyutu geçersiz."}, 413)
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
        "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    )
    response.headers["Cache-Control"] = "no-store" if path.startswith("/api/") else "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response
