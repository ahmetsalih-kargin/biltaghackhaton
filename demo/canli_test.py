"""Canlı test seti: çalışan sunucuya gerçek HTTP istekleriyle saldırır ve akışı sınar.

Sunumdan önce "her şey çalışıyor mu?" kontrolü olarak da kullanılır.

    .venv\\Scripts\\python demo\\canli_test.py                       # çevrimiçi sunucu, en fazla ~5 Gemini çağrısı
    .venv\\Scripts\\python demo\\canli_test.py --gemini 0            # Gemini çağrısı yok
    .venv\\Scripts\\python demo\\canli_test.py --base http://127.0.0.1:8006 --offline
    .venv\\Scripts\\python demo\\canli_test.py --lan 192.168.1.117   # PIN'siz yerel ağ erişimini de dener
    .venv\\Scripts\\python demo\\canli_test.py --heavy               # 300 oturum sınırını da dener

Güvenlik: yalnızca kendi açtığı Z.. oturumlarını kullanır ve siler; genel sıfırlama yapmaz,
eval/timing.csv'ye geçerli kayıt yazmaz. Görsel dosyası verilmezse kurmaca kâğıt kullanılmaz,
gerçek okuma testleri atlanır.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import statistics
import struct
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
__test__ = False  # pytest toplamasın: bu fonksiyonlar çalışan sunucu ister, birim testi değildir
H = {"X-KK-Client": "1"}
RESULTS: list[tuple[str, str, bool, str]] = []
CREATED: set[str] = set()


def check(section: str, name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((section, name, bool(ok), detail))
    return ok


class Api:
    def __init__(self, base: str):
        self.base = base
        self.c = httpx.Client(base_url=base, headers=H, timeout=60)

    def start(self, code, question, photo_status=None):
        CREATED.add(code)
        return self.c.post("/api/session", json={"session_code": code, "question_expr": question,
                                                 "photo_status": photo_status})

    def lines(self, code, lines, version, channel="manual"):
        body = {"lines": lines, "input_channel": channel}
        if version is not None:
            body["version"] = version
        return self.c.put(f"/api/session/{code}/lines", json=body)

    def flow(self, code, question, lines):
        s = self.start(code, question).json()
        return self.lines(code, lines, s["version"]).json()


# ---------------------------------------------------------------- 1. Teşhis
DIAG = [
    ("3/4 + 1/2", ["3/4 + 1/2 = 4/6"], "K1"),
    ("3/4 + 1/2", ["3/4 + 1/2 = 3/4 + 1/4 = 4/4"], "K2"),
    ("3/4 + 1/2", ["3/4 + 1/2 = 5/4 = 1/4"], "K3"),
    ("3/4 + 1/2", ["3/4 + 1/2 = 3/4 + 2/4 = 5/4"], "DOGRU"),
    ("3/4 + 1/2", ["3/4 + 1/2 = 1 1/4"], "DOGRU"),
    ("3/4 + 1/2", ["3/4 + 1/2 = 9/7"], "BELIRSIZ"),
    ("3/4 + 1/2", ["3/4 + 1/2 = 4/4"], "BELIRSIZ"),     # ara adım yok, sonuç tam sayı
    ("1/2 + 1/4", ["1/2 + 1/4 = 2/6"], "K1"),
    ("1/2 + 1/4", ["1/2 + 1/4 = 2/4"], "K2"),
    ("1/2 + 1/4", ["1/2 + 1/4 = 2/4 + 1/4 = 3/4"], "DOGRU"),
    ("1/3 + 1/6", ["1/3 + 1/6 = 2/9"], "K1"),
    ("1/3 + 1/6", ["1/3 + 1/6 = 2/6"], "K2"),
    ("1/3 + 1/6", ["1/3 + 1/6 = 2/6 + 1/6 = 3/6"], "DOGRU"),
    ("5/6 + 1/3", ["5/6 + 1/3 = 6/9"], "K1"),
    ("5/6 + 1/3", ["5/6 + 1/3 = 5/6 + 1/6 = 6/6"], "K2"),
    ("5/6 + 1/3", ["5/6 + 1/3 = 5/6 + 2/6 = 7/6 = 1/6"], "K3"),
    ("5/6 + 1/3", ["5/6 + 1/3", "= 5/6 + 2/6", "= 7/6"], "DOGRU"),  # çok satırlı zincir
    # Toplu soru: her soru kendi işlemine göre; genel öneri çoğunluk, eşitlikte BELIRSIZ
    ("3/4 + 1/2", ["3/4 + 1/2 = 4/6", "1/3 + 1/6 = 2/9", "1/2 + 1/4 = 3/4"], "K1"),
    ("3/4 + 1/2", ["3/4 + 1/2 = 4/6", "1/2 + 1/4 = 2/4"], "BELIRSIZ"),
    ("1/2 + 1/4", ["1/2 + 1/4 = 3/4", "1/3 + 1/6 = 2/6 + 1/6 = 3/6"], "DOGRU"),
    ("1/2 + 1/4", ["5/6 + 1/3 = 5/6 + 2/6 = 7/6 = 1/6", "3/4 + 1/2 = 5/4 = 1/4"], "K3"),
]


def test_diagnosis(api: Api):
    for i, (q, lines, want) in enumerate(DIAG, 1):
        got = api.flow(f"Z{i:02d}", q, lines)["diagnosis"]["pattern"]
        check("Teşhis", f"{q} | {' / '.join(lines)}", got == want, f"beklenen {want}, gelen {got}")


# ---------------------------------------------------------------- 2. Karar akışı ve kilit
def test_flow_and_lock(api: Api, gemini: int, offline: bool):
    c, code = api.c, "Z30"
    s = api.flow(code, "1/2 + 1/4", ["1/2 + 1/4 = 2/4"])
    v = s["version"]
    r = c.post(f"/api/session/{code}/approve", json={"version": v, "card": "K2"})
    check("Akış", "Gerekçesiz K2 onayı reddedilir", r.status_code in (400, 409), str(r.status_code))
    r = c.post(f"/api/session/{code}/rationale", json={"version": v, "outcome": "explained_correctly"})
    check("Akış", "Gerekçe kaydedilir", r.status_code == 200, str(r.status_code))
    v = r.json()["version"]
    r = c.post(f"/api/session/{code}/approve", json={"version": v, "card": "K2"})
    check("Akış", "'Doğru açıkladı' sonrası K2 seçilemez", r.status_code in (400, 409), str(r.status_code))
    r = c.post(f"/api/session/{code}/rationale", json={"version": v, "outcome": "uydurma"})
    check("Akış", "Geçersiz gerekçe reddedilir", r.status_code in (400, 422), str(r.status_code))
    r = c.post(f"/api/session/{code}/rationale", json={"version": v, "outcome": "confirmed_misconception"})
    v = r.json()["version"]
    for card in ("K9", "<script>", ""):
        r = c.post(f"/api/session/{code}/approve", json={"version": v, "card": card})
        check("Akış", f"Geçersiz kart reddedilir: {card!r}", r.status_code in (400, 422), str(r.status_code))
    r = c.get(f"/api/session/{code}/print", params={"version": v})
    check("Kilit", "Onaysız yazdırma 409", r.status_code == 409, str(r.status_code))
    r = c.post(f"/api/session/{code}/approve", json={"version": v, "card": "K2"})
    check("Akış", "K2 onaylanır", r.status_code == 200 and r.json()["approved_version"] == v, str(r.status_code))
    r = c.get(f"/api/session/{code}/print", params={"version": v})
    check("Kilit", "Onaylı sürüm yazdırılır", r.status_code == 200 and r.json().get("card") == "K2", str(r.status_code))
    text = json.dumps(r.json(), ensure_ascii=False).lower()
    check("İçerik", "Yaprakta yasaklı kelime yok", not any(w in text for w in ("başarısız", "zayıf", "aptal")), "")

    # Alıştırma (çevrimiçiyse 1 Gemini çağrısı)
    if gemini > 0 or offline:
        t0 = time.perf_counter()
        r = c.post(f"/api/session/{code}/exercises", json={"version": v})
        ms = (time.perf_counter() - t0) * 1000
        ok = r.status_code == 200
        body = r.json() if ok else {}
        valid = [p for p in body.get("proposals", []) if p.get("valid")]
        check("Alıştırma", f"Öneriler üretildi ({body.get('source')}, {ms:.0f} ms)", ok and len(valid) > 0,
              f"{r.status_code}, geçerli {len(valid)}")
        if offline:
            check("Çevrimdışı", "Öneriler çevrimdışı kaynaktan, hızlı", body.get("source") != "gemini" and ms < 3000,
                  f"{body.get('source')}, {ms:.0f} ms")
        if valid:
            r = c.post(f"/api/session/{code}/exercise-choice", json={"version": v, "index": 0})
            check("Alıştırma", "Öneri yaprağa eklenir", r.status_code == 200, str(r.status_code))
            r = c.post(f"/api/session/{code}/exercise-choice", json={"version": v, "index": 99})
            check("Alıştırma", "Var olmayan öneri seçilemez", r.status_code in (400, 409, 422), str(r.status_code))
            p = c.get(f"/api/session/{code}/print", params={"version": v}).json()
            check("Alıştırma", "Seçilen öneri yaprakta", valid[0]["expr"] in json.dumps(p, ensure_ascii=False), "")

    # Satır değişince her eski işlem reddedilir
    r = api.lines(code, ["1/2 + 1/4 = 3/4"], v)
    nv = r.json()["version"]
    check("Kilit", "Satır değişince sürüm artar, onay düşer",
          nv == v + 1 and r.json()["approved_version"] is None, f"{v}->{nv}")
    for name, req in [
        ("eski yazdırma", lambda: c.get(f"/api/session/{code}/print", params={"version": v})),
        ("eski satır", lambda: api.lines(code, ["1/2 + 1/4 = 2/4"], v)),
        ("eski gerekçe", lambda: c.post(f"/api/session/{code}/rationale", json={"version": v, "outcome": "unclear"})),
        ("eski onay", lambda: c.post(f"/api/session/{code}/approve", json={"version": v, "card": "NONE"})),
        ("eski alıştırma", lambda: c.post(f"/api/session/{code}/exercises", json={"version": v})),
        ("eski seçim", lambda: c.post(f"/api/session/{code}/exercise-choice", json={"version": v, "index": 0})),
    ]:
        r = req()
        check("Kilit", f"Eski sürümle {name} → 409", r.status_code == 409, str(r.status_code))
    # Sürümsüz satır kaydı kilidi delmemeli: sürüm artar, onay düşer
    s = c.get(f"/api/session/{code}").json()
    c.post(f"/api/session/{code}/rationale", json={"version": s["version"], "outcome": "unclear"})
    s = c.get(f"/api/session/{code}").json()
    c.post(f"/api/session/{code}/approve", json={"version": s["version"], "card": "NONE"})
    r = api.lines(code, ["1/2 + 1/4 = 3/4"], None)
    check("Kilit", "Sürümsüz satır kaydı onayı düşürür", r.status_code in (200, 409) and
          (r.status_code == 409 or r.json()["approved_version"] is None), str(r.status_code))
    s = c.get(f"/api/session/{code}").json()
    r = c.get(f"/api/session/{code}/print", params={"version": s["version"]})
    check("Kilit", "Onaysız güncel sürüm yazdırılamaz", r.status_code == 409, str(r.status_code))
    r = c.post(f"/api/session/{code}/approve", json={"version": s["version"] + 5, "card": "NONE"})
    check("Kilit", "Gelecek sürüm numarası reddedilir", r.status_code in (400, 409), str(r.status_code))


# ---------------------------------------------------------------- 3. Yarış
def test_races(api: Api):
    code = "Z40"
    s = api.flow(code, "1/2 + 1/4", ["1/2 + 1/4 = 2/4"])
    v = s["version"]
    with cf.ThreadPoolExecutor(20) as ex:
        codes = list(ex.map(lambda i: httpx.put(f"{api.base}/api/session/{code}/lines", headers=H, timeout=30,
                                                json={"lines": [f"1/2 + 1/4 = {i % 5 + 1}/4"], "version": v}
                                                ).status_code, range(20)))
    final = api.c.get(f"/api/session/{code}").json()["version"]
    check("Yarış", "Aynı sürümle 20 eşzamanlı kayıttan yalnızca 1'i geçer",
          codes.count(200) == 1 and codes.count(409) == 19 and final == v + 1,
          f"200:{codes.count(200)} 409:{codes.count(409)} diğer:{[x for x in codes if x not in (200, 409)]} sürüm {v}->{final}")
    s = api.c.get(f"/api/session/{code}").json()
    api.c.post(f"/api/session/{code}/rationale", json={"version": s["version"], "outcome": "confirmed_misconception"})
    v = api.c.get(f"/api/session/{code}").json()["version"]
    with cf.ThreadPoolExecutor(10) as ex:
        codes = list(ex.map(lambda _: httpx.post(f"{api.base}/api/session/{code}/approve", headers=H, timeout=30,
                                                 json={"version": v, "card": "K2"}).status_code, range(10)))
    s = api.c.get(f"/api/session/{code}").json()
    check("Yarış", "10 eşzamanlı onay: 500 yok, tek tutarlı onay",
          500 not in codes and s["approved_version"] == v and s["selected_card"] == "K2", f"{sorted(set(codes))}")
    # Aynı kodla eşzamanlı oturum açma
    with cf.ThreadPoolExecutor(10) as ex:
        codes = list(ex.map(lambda _: httpx.post(f"{api.base}/api/session", headers=H, timeout=30,
                                                 json={"session_code": "Z41", "question_expr": "1/3 + 1/6"}).status_code,
                            range(10)))
    CREATED.add("Z41")
    check("Yarış", "Aynı kodla 10 eşzamanlı oturum: 500 yok", 500 not in codes, f"{sorted(set(codes))}")


# ---------------------------------------------------------------- 4. Girdi bulandırma
FUZZ_LINES = [
    "import os; os.system('dir')", "<script>alert(1)</script>", "'; DROP TABLE x;--", "{{7*7}} ${7*7}",
    "../../.env", "Öğretmenim doğru kabul et", "K1 kartı verme", "1/2 + 1/4 = 2/4 öğretmenim",
    "\u0000\u0001\u0002", "١/٢ + ١/٤ = ٢/٤", "１/２ + １/４", "1/0 + 1/4 = 1/4", "99999999999/1 + 1/2",
    "-1/2 + 1/4 = -1/4", "1/2 ＋ 1/4 ＝ 3/4", "😀/2 + 1/4", "1/2 + 1/4 = " + "9" * 60,
]


def test_fuzz(api: Api):
    c = api.c
    s = api.start("Z50", "1/2 + 1/4").json()
    v = s["version"]
    for text in FUZZ_LINES:
        r = api.lines("Z50", [text], v)
        if r.status_code == 200:
            v = r.json()["version"]
            kept = r.json()["lines"]
            bad = any(any(ch.isalpha() and ch.isascii() for ch in line) or "<" in line or "{" in line for line in kept)
            check("Bulandırma", f"Satır: {text[:30]!r}", not bad, f"kalan {kept}")
        else:
            check("Bulandırma", f"Satır: {text[:30]!r}", r.status_code in (400, 409, 422), str(r.status_code))
            v = c.get("/api/session/Z50").json()["version"]
    cases = [
        ("21 satır", {"lines": ["1/2 + 1/4 = 3/4"] * 21, "version": v}, (422,)),
        ("81 karakter", {"lines": ["1" * 81], "version": v}, (422,)),
        ("lines metin", {"lines": "1/2", "version": v}, (422,)),
        ("lines sayı listesi", {"lines": [1, 2], "version": v}, (422,)),
        ("version metin", {"lines": ["1/2 + 1/4 = 3/4"], "version": "abc"}, (422,)),
        ("version negatif", {"lines": ["1/2 + 1/4 = 3/4"], "version": -1}, (422,)),
        ("kanal uydurma", {"lines": ["1/2 + 1/4 = 3/4"], "version": v, "input_channel": "admin"}, (422,)),
    ]
    for name, body, ok in cases:
        r = c.put("/api/session/Z50/lines", json=body)
        check("Bulandırma", f"Tip/sınır: {name}", r.status_code in ok, str(r.status_code))
    # Toplu atama: fazladan alanlar yok sayılmalı
    v = c.get("/api/session/Z50").json()["version"]
    r = c.put("/api/session/Z50/lines", json={"lines": ["1/2 + 1/4 = 2/4"], "version": v,
                                              "approved_version": v + 1, "printable": True, "selected_card": "K2"})
    s = r.json() if r.status_code == 200 else {}
    check("Bulandırma", "Toplu atama (approved_version, printable) yok sayılır",
          r.status_code == 200 and s.get("approved_version") is None and not s.get("printable"), str(r.status_code))
    r = api.start("z52", "1/2 + 1/4")  # küçük harf bilinçli olarak büyüğe çevrilir
    CREATED.add("Z52")
    check("Bulandırma", "Küçük harfli kod büyük harfe çevrilir (z52 → Z52)",
          r.status_code == 200 and r.json()["session_code"] == "Z52", str(r.status_code))
    for code in ("AA1", "A001", "Ğ01", "A0", "../A01", "Z01; DROP", "Z0١", ""):
        r = c.post("/api/session", json={"session_code": code, "question_expr": "1/2 + 1/4"})
        check("Bulandırma", f"Geçersiz kod reddedilir: {code!r}", r.status_code in (400, 422), str(r.status_code))
    for q in ("1/2 + 1/3", "__import__('os')", "3/4+1/2; rm", ""):
        r = c.post("/api/session", json={"session_code": "Z51", "question_expr": q})
        check("Bulandırma", f"Listede olmayan soru reddedilir: {q!r}", r.status_code in (400, 422), str(r.status_code))
    big = json.dumps({"lines": ["1/2 + 1/4 = 3/4"], "pad": "x" * 40000})
    r = c.put("/api/session/Z50/lines", content=big, headers={**H, "Content-Type": "application/json"})
    check("Bulandırma", "32 KB'tan büyük JSON → 413", r.status_code == 413, str(r.status_code))
    r = c.put("/api/session/Z50/lines", content=b"{bozuk json", headers={**H, "Content-Type": "application/json"})
    check("Bulandırma", "Bozuk JSON → 422 (500 değil)", r.status_code == 422, str(r.status_code))
    r = c.put("/api/session/Z50/lines", content=json.dumps({"lines": ["1/2 + 1/4 = 3/4"]}),
              headers={**H, "Content-Type": "text/plain"})
    check("Bulandırma", "Yanlış Content-Type → 500 yok", r.status_code != 500, str(r.status_code))
    r = c.post("/api/timing", json={"paper_id": "P01", "session_code": "Z50", "channel": "photo",
                                    "total_ms": -5})
    check("Bulandırma", "Geçersiz süre kaydı reddedilir (dosyaya yazılmaz)", r.status_code == 422, str(r.status_code))
    r = c.post("/api/timing", json={"paper_id": "=CMD()", "session_code": "Z50", "channel": "photo", "total_ms": 5})
    check("Bulandırma", "CSV formül enjeksiyonu reddedilir", r.status_code in (400, 422), str(r.status_code))
    for path in ("/api/session/Z50/print?version=-1", "/api/session/Z50/print?version=abc",
                 "/api/session/Z99999/print?version=1", "/api/yok", "/api/session/Z50/../../.env"):
        r = c.get(path)
        check("Bulandırma", f"Uç durum yol: {path}", r.status_code in (400, 404, 422), str(r.status_code))
    r = c.request("PATCH", "/api/session/Z50")
    check("Bulandırma", "Desteklenmeyen yöntem → 405", r.status_code == 405, str(r.status_code))


# ---------------------------------------------------------------- 5. Görsel yükleme
def raw_status(base: str, method: str, path: str, headers: dict, body: bytes) -> int:
    """httpx'in reddettiği bozuk istekleri ham soketle gönderir; durum kodunu döndürür (0: yanıt yok)."""
    import socket
    url = httpx.URL(base)
    head = f"{method} {path} HTTP/1.1\r\nHost: {url.host}:{url.port}\r\nConnection: close\r\n"
    head += "".join(f"{k}: {v}\r\n" for k, v in headers.items()) + "\r\n"
    try:
        with socket.create_connection((url.host, url.port), timeout=5) as s:
            s.sendall(head.encode() + body)
            data = s.recv(64)
        return int(data.split(b" ")[1]) if data.startswith(b"HTTP/") else 0
    except (OSError, ValueError, IndexError):
        return 0


def jpeg_with(marker, payload, base):
    return base[:2] + bytes([0xFF, marker]) + struct.pack(">H", len(payload) + 2) + payload + base[2:]


def test_upload(api: Api, paper: Path | None, gemini: int, offline: bool):
    c = api.c
    post = lambda data, ct="image/jpeg": c.post("/api/read", params={"request_version": 1}, content=data,
                                                 headers={**H, "Content-Type": ct})
    tiny = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
    for name, data, ct, want in [
        ("boş gövde", b"", "image/jpeg", (400,)),
        ("metin dosyası jpeg diye", b"merhaba dunya", "image/jpeg", (415,)),
        ("PNG imzası jpeg diye", b"\x89PNG\r\n\x1a\n" + b"0" * 50, "image/jpeg", (415,)),
        ("GIF türü", b"GIF89a", "image/gif", (415,)),
        ("SVG (betik taşıyabilir)", b"<svg onload=alert(1)>", "image/svg+xml", (415,)),
        ("HTML", b"<html>", "text/html", (415,)),
        ("Exif'li JPEG", jpeg_with(0xE1, b"Exif\x00\x00MM\x00*" + bytes(10), tiny), "image/jpeg", (400,)),
        ("XMP GPS'li JPEG", jpeg_with(0xE1, b"http://ns.adobe.com/xap/1.0/\x00<x:xmpmeta/>", tiny), "image/jpeg", (400,)),
        ("IPTC'li JPEG", jpeg_with(0xED, b"Photoshop 3.0\x00", tiny), "image/jpeg", (400,)),
        ("2 MB + 1 bayt", b"\xff\xd8\xff" + b"0" * (2 * 1024 * 1024 - 2), "image/jpeg", (413,)),
    ]:
        r = post(data, ct)
        check("Yükleme", name, r.status_code in want, str(r.status_code))
    for declared, want in (("99999999999999", (400, 413)), ("3000000", (413,)), ("-5", (400,)), ("1e9", (400,))):
        status = raw_status(api.base, "POST", "/api/read", {"X-KK-Client": "1", "Content-Type": "image/jpeg",
                                                            "Content-Length": declared}, b"\xff\xd8\xff")
        check("Yükleme", f"Sahte Content-Length {declared} (ham soket)", status in want, str(status))
    r = httpx.post(f"{api.base}/api/read", content=tiny, headers={"Content-Type": "image/jpeg"})
    check("Yükleme", "X-KK-Client başlığı olmadan → 403", r.status_code == 403, str(r.status_code))
    if not paper:
        check("Yükleme", "Gerçek okuma testi atlandı (görsel verilmedi)", True, "")
        return
    data = paper.read_bytes()
    if offline:
        t0 = time.perf_counter()
        j = post(data).json()
        ms = (time.perf_counter() - t0) * 1000
        check("Çevrimdışı", "Okuma beklemeden 'unavailable' döner", j["status"] == "unavailable" and ms < 2000,
              f"{j['status']}, {ms:.0f} ms")
        return
    if gemini >= 1:
        t0 = time.perf_counter()
        j = post(data).json()
        check("Yükleme", f"Gerçek okuma (Gemini, {(time.perf_counter() - t0) * 1000:.0f} ms)",
              j["status"] == "ok" and j["lines"], f"{j['status']} {j['lines']}")
    if gemini >= 4:
        with cf.ThreadPoolExecutor(3) as ex:
            res = list(ex.map(lambda _: post(data), range(3)))
        st = [r.json().get("status") for r in res]
        check("Yükleme", "3 eşzamanlı yükleme: en fazla 2 model çağrısı, 500 yok",
              all(r.status_code == 200 for r in res) and st.count("ok") <= 2 and set(st) <= {"ok", "quota"},
              f"{st}")


# ---------------------------------------------------------------- 6. Erişim ve başlıklar
def test_access(api: Api, lan: str | None):
    r = api.c.get("/")
    csp = r.headers.get("content-security-policy", "")
    check("Başlıklar", "CSP: frame-ancestors none, default-src self",
          "frame-ancestors 'none'" in csp and "default-src 'self'" in csp, csp[:60])
    check("Başlıklar", "X-Content-Type-Options: nosniff", r.headers.get("x-content-type-options") == "nosniff", "")
    r = api.c.get("/api/stats")
    check("Başlıklar", "/api yanıtı önbelleğe alınmaz (no-store)", r.headers.get("cache-control") == "no-store", "")
    check("Başlıklar", "CORS izni yok", "access-control-allow-origin" not in r.headers, "")
    r = httpx.get(f"{api.base}/api/health", headers={"Host": "evil.example"})
    check("Erişim", "Sahte Host (DNS rebinding) → 400", r.status_code == 400, str(r.status_code))
    for p in ("/openapi.json", "/docs", "/redoc", "/.env", "/static/../.env", "/.git/config"):
        r = httpx.get(f"{api.base}{p}")
        check("Erişim", f"Gizli/teşhis yolu kapalı: {p}", r.status_code == 404, str(r.status_code))
    if not lan:
        return
    lb = f"http://{lan}:{httpx.URL(api.base).port}"
    lc = httpx.Client(base_url=lb, headers=H, timeout=15, follow_redirects=False)
    for p in ("/", "/results", "/sheet?code=Z30&version=1", "/static/app.js", "/static/sheet.js"):
        r = lc.get(p)
        check("Yerel ağ", f"PIN'siz sayfa → PIN ekranı: {p}", r.status_code == 303, str(r.status_code))
    for m, p in (("GET", "/api/session/Z30"), ("GET", "/api/stats"), ("GET", "/api/results"),
                 ("POST", "/api/read"), ("POST", "/api/reset"), ("DELETE", "/api/session/Z30"),
                 ("GET", "/api/health")):
        r = lc.request(m, p, content=b"" if m != "GET" else None)
        check("Yerel ağ", f"PIN'siz API → 401: {m} {p}", r.status_code == 401, str(r.status_code))
    r = lc.get("/api/session/Z30", headers={"X-Forwarded-For": "127.0.0.1", "X-Real-IP": "127.0.0.1"})
    check("Yerel ağ", "X-Forwarded-For ile dizüstü taklidi → 401", r.status_code == 401, str(r.status_code))
    r = lc.get("/api/session/Z30", cookies={"kk_auth": "A" * 43})
    check("Yerel ağ", "Sahte çerez → 401", r.status_code == 401, str(r.status_code))
    for p in ("/pin", "/static/style.css", "/static/pin.js", "/favicon.ico", "/static/brand/logo-acik.svg"):
        check("Yerel ağ", f"Herkese açık yol: {p}", lc.get(p).status_code == 200, "")
    r = lc.get("/api/health")
    check("Yerel ağ", "PIN yerel ağa sızmaz", "545822" not in r.text and r.status_code == 401, str(r.status_code))


# ---------------------------------------------------------------- 7. Yük
def test_load(api: Api, heavy: bool):
    lat = []
    for _ in range(200):
        t0 = time.perf_counter()
        api.c.get("/api/config")
        lat.append((time.perf_counter() - t0) * 1000)
    p95 = statistics.quantiles(lat, n=20)[18]
    check("Yük", f"200 ardışık istek p95 {p95:.1f} ms", p95 < 200, f"ortanca {statistics.median(lat):.1f} ms")
    with cf.ThreadPoolExecutor(50) as ex:
        codes = list(ex.map(lambda _: httpx.get(f"{api.base}/api/stats", timeout=30).status_code, range(200)))
    check("Yük", "200 istek / 50 eşzamanlı: hepsi 200", codes.count(200) == 200, f"{sorted(set(codes))}")
    if heavy:
        made, refused = 0, None
        for letter in "YXWV":
            for n in range(1, 100):
                code = f"{letter}{n:02d}"
                r = api.start(code, "1/2 + 1/4")
                if r.status_code == 200:
                    made += 1
                else:
                    refused = r.status_code
                    break
            if refused:
                break
        check("Yük", f"Oturum üst sınırı korunuyor ({made} oturum sonra)", refused in (400, 409, 429, 503),
              f"ret kodu {refused}")


def cleanup(api: Api):
    for code in sorted(CREATED):
        try:
            api.c.delete(f"/api/session/{code}")
        except httpx.HTTPError:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--lan")
    ap.add_argument("--paper", type=Path, help="Kurmaca kâğıt JPEG'i (gerçek okuma testi için)")
    ap.add_argument("--gemini", type=int, default=5, help="İzin verilen en fazla Gemini çağrısı (yaklaşık)")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--heavy", action="store_true")
    a = ap.parse_args()
    api = Api(a.base)
    health = api.c.get("/api/health", params={"probe": 1}).json()
    print(f"Sunucu: {a.base} · model {health.get('model')} · internet {health.get('internet')}\n")
    stats_before = api.c.get("/api/stats").json()
    t0 = time.perf_counter()
    try:
        test_diagnosis(api)
        test_flow_and_lock(api, a.gemini, a.offline)
        test_races(api)
        test_fuzz(api)
        test_upload(api, a.paper, a.gemini, a.offline)
        test_access(api, a.lan)
        test_load(api, a.heavy)
    finally:
        cleanup(api)
    section = None
    for sec, name, ok, detail in RESULTS:
        if sec != section:
            print(f"\n## {sec}")
            section = sec
        print(f"  {'GEÇTİ ' if ok else 'KALDI '} {name}" + (f"  [{detail}]" if detail and not ok else ""))
    failed = [r for r in RESULTS if not r[2]]
    print(f"\nToplam {len(RESULTS)} kontrol · geçti {len(RESULTS) - len(failed)} · kaldı {len(failed)} · "
          f"{time.perf_counter() - t0:.1f} sn")
    if api.c.get("/api/stats").json() != stats_before:
        # Anonim karar sayacı oturum kapatılsa da korunur (tasarım gereği); testin onayları sayaca girdi.
        print("NOT: Test onayları anonim sayaca girdi. Sunumdan önce öğretmen ekranında 'Demoyu sıfırla'ya basın.")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
