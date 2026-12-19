"""İnternet yoklaması (sahibi: Ahmet).

Gemini sunucusuna yalnızca TCP bağlantısı denenir: API çağrısı yapılmaz, kota harcanmaz,
hiçbir veri gönderilmez. Sonuç kısa süre önbellekte tutulur.
"""
import os
import socket
import threading
import time

PROBE_HOST = os.getenv("NET_PROBE_HOST", "generativelanguage.googleapis.com")
PROBE_TIMEOUT_S = 1.5
CACHE_S = 10

_lock = threading.Lock()
_cache: dict = {"at": 0.0, "ok": None}


def internet_ok() -> bool:
    with _lock:
        if time.monotonic() - _cache["at"] < CACHE_S and _cache["ok"] is not None:
            return _cache["ok"]
    try:
        with socket.create_connection((PROBE_HOST, 443), timeout=PROBE_TIMEOUT_S):
            ok = True
    except OSError:
        ok = False
    with _lock:
        _cache.update(at=time.monotonic(), ok=ok)
    return ok
