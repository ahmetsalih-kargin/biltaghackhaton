"""Red team incelemesi (19 Aralık) bulgularının regresyon testleri (yazan: Ahmet).

Rabia'nın test dosyalarına dokunulmadı; bu dosya yalnızca şu düzeltmeleri korur:
1. PIN kilidiyle hizmet engelleme: genel sınır doğru PIN'li öğretmeni dışarıda bırakmamalı.
2. Konum üstverisi: XMP / IPTC / PNG metin blokları da sunucuda reddedilmeli.
3. /openapi.json kapalı olmalı.
4. Süre kaydı dosyası sınırsız büyümemeli.
"""
import struct
import zlib
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app import access, main, timing, vlm_reader

ROOT = Path(__file__).resolve().parents[1]
PNG = (ROOT / "static/brand/app-180.png").read_bytes()
JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
HEADERS = {"X-KK-Client": "1"}


@pytest.fixture(autouse=True)
def _clean_failures():
    access._failures.clear()
    yield
    access._failures.clear()


def _client(ip: str) -> TestClient:
    return TestClient(main.app, base_url="http://127.0.0.1", client=(ip, 50000))


def _pin(ip: str, value: str) -> int:
    with _client(ip) as c:
        return c.post("/api/pin", json={"pin": value}, headers=HEADERS).status_code


# ---------- 1. PIN kilidi ----------

def test_global_failures_do_not_lock_out_teacher():
    for i in range(1, 7):  # 6 saldırgan IP x 5 yanlış deneme = genel sınır (30)
        for _ in range(5):
            assert _pin(f"10.9.0.{i}", "000000") == 401
    assert len(access._failures) >= access.FAIL_GLOBAL
    # Hiç hata yapmamış öğretmen telefonu doğru PIN'le girebilir
    assert _pin("10.9.0.200", access.current_pin()) == 200
    # Saldırgan IP'leri durur; saldırı altında yeni IP yalnızca bir deneme alır
    assert _pin("10.9.0.1", access.current_pin()) == 429
    assert _pin("10.9.0.77", "111111") == 401
    assert _pin("10.9.0.77", "222222") == 429


def test_per_ip_limit_still_applies():
    for _ in range(access.FAIL_PER_IP):
        assert _pin("10.8.0.5", "000000") == 401
    assert _pin("10.8.0.5", access.current_pin()) == 429


# ---------- 2. Konum üstverisi ----------

def _jpeg_with(marker: int, payload: bytes) -> bytes:
    return JPEG[:2] + bytes([0xFF, marker]) + struct.pack(">H", len(payload) + 2) + payload + JPEG[2:]


def _png_with(ctype: bytes, data: bytes) -> bytes:
    chunk = struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
    ihdr_end = 8 + 4 + 4 + 13 + 4  # imza + IHDR bloğu
    return PNG[:ihdr_end] + chunk + PNG[ihdr_end:]


def _post_image(monkeypatch, content: bytes, mime: str):
    reader = Mock(return_value=vlm_reader.VlmOutcome("unreadable", None, "offline", 0))
    monkeypatch.setattr(vlm_reader, "read_lines", reader)
    with _client("127.0.0.1") as c:
        r = c.post("/api/read", content=content, headers={**HEADERS, "Content-Type": mime})
    return r, reader


@pytest.mark.parametrize("content,mime", [
    (_jpeg_with(0xE1, b"http://ns.adobe.com/xap/1.0/\x00<x:xmpmeta exif:GPSLatitude='38,40N'/>"), "image/jpeg"),
    (_jpeg_with(0xED, b"Photoshop 3.0\x008BIM\x04\x04konum"), "image/jpeg"),
    (_png_with(b"iTXt", b"XML:com.adobe.xmp\x00\x00\x00\x00\x00<x:xmpmeta/>"), "image/png"),
    (_png_with(b"zTXt", b"Raw profile type exif\x00\x00" + zlib.compress(b"exif")), "image/png"),
], ids=["jpeg-xmp", "jpeg-iptc", "png-xmp", "png-raw-exif"])
def test_location_metadata_rejected_before_reader(monkeypatch, content, mime):
    r, reader = _post_image(monkeypatch, content, mime)
    assert r.status_code == 400 and "Konum" in r.json()["detail"]
    reader.assert_not_called()


@pytest.mark.parametrize("content,mime", [
    (JPEG, "image/jpeg"),
    (_png_with(b"tEXt", b"Software\x00Inkscape"), "image/png"),  # zararsız metin bloğu geçer
], ids=["clean-jpeg", "png-software-text"])
def test_harmless_images_reach_reader(monkeypatch, content, mime):
    r, reader = _post_image(monkeypatch, content, mime)
    assert r.status_code == 200
    reader.assert_called_once()


# ---------- 3. Belgeleme uçları ----------

@pytest.mark.parametrize("path", ["/openapi.json", "/docs", "/redoc"])
def test_api_docs_closed(path):
    with _client("127.0.0.1") as c:
        assert c.get(path).status_code == 404


# ---------- 4. Süre kaydı sınırı ----------

def test_timing_csv_size_capped(tmp_path, monkeypatch):
    csv_path = tmp_path / "timing.csv"
    csv_path.write_bytes(b"x" * timing.MAX_CSV_BYTES)
    monkeypatch.setattr(timing, "CSV_PATH", csv_path)
    row = {"paper_id": "P01", "session_code": "A01", "channel": "photo", "total_ms": 1000}
    with pytest.raises(ValueError):
        timing.record(row)
    assert csv_path.stat().st_size == timing.MAX_CSV_BYTES
