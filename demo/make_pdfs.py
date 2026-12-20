"""Örnek çalışma yaprağı PDF'lerini üretir.

Kullanım (proje kökünden):
    .venv\\Scripts\\python demo\\make_pdfs.py

- Ayrı bir portta (8765) geçici sunucu açar; Gemini çağrısı YAPMAZ (anahtar boş verilir).
- K1–K8 için kurmaca onaylı oturum oluşturur, öğrenci sayfası + öğretmen anahtarını
  Microsoft Edge (headless) ile A4 PDF'e basar: demo/pdf/
- Sayfa sayısını kontrol eder (her PDF tek sayfa olmalı).
"""
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "demo" / "pdf"
PORT = 8765
BASE = f"http://127.0.0.1:{PORT}"
H = {"X-KK-Client": "1"}

# Kurmaca örnekler: soru, öğrencinin satırı, kart
CASES = [
    ("D01", "3/4 + 1/2", "3/4 + 1/2 = 4/6", "K1"),
    ("D02", "1/2 + 1/4", "1/2 + 1/4 = 1/4 + 1/4 = 2/4", "K2"),
    ("D03", "3/4 + 1/2", "3/4 + 1/2 = 5/4 = 1/4", "K3"),
    ("D04", "auto", "3/4 - 1/2 = 2/2", "K4"),
    ("D05", "auto", "1 1/4 + 2 1/2 = 3/4", "K5"),
    ("D06", "auto", "3 x 2/5 = 6/15", "K6"),
    ("D07", "auto", "2/3 : 4/5 = 8/15", "K7"),
    ("D08", "auto", "1/5 + 2/5 + 1/5 = 3/5", "K8"),
]


def find_edge() -> str:
    for p in (
        Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("ProgramFiles", "")) / "Microsoft/Edge/Application/msedge.exe",
    ):
        if p.exists():
            return str(p)
    found = shutil.which("msedge")
    if not found:
        sys.exit("Microsoft Edge bulunamadı.")
    return found


def pdf_pages(path: Path) -> int:
    return len(re.findall(rb"/Type\s*/Page[^s]", path.read_bytes()))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, GEMINI_API_KEY="", NET_PROBE_HOST="unreachable.invalid")
    server = subprocess.Popen(
        [str(ROOT / ".venv" / "Scripts" / "uvicorn.exe"), "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        c = httpx.Client(base_url=BASE, timeout=10, headers=H)
        for _ in range(50):
            try:
                c.get("/api/health"); break
            except httpx.TransportError:
                time.sleep(0.3)
        edge = find_edge()
        profile = OUT / ".edge-profile"
        ok = True
        for code, question, line, card in CASES:
            c.post("/api/session", json={"session_code": code, "question_expr": question})
            v = c.put(f"/api/session/{code}/lines", json={"lines": [line], "input_channel": "manual"}).json()["version"]
            c.post(f"/api/session/{code}/rationale", json={"version": v, "outcome": "confirmed_misconception"})
            c.post(f"/api/session/{code}/approve", json={"version": v, "card": card})
            for view, suffix in (("student", "ogrenci"), ("teacher", "ogretmen_anahtari")):
                target = OUT / f"{card}_{suffix}.pdf"
                target.unlink(missing_ok=True)
                subprocess.run([edge, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                                "--virtual-time-budget=5000", f"--user-data-dir={profile}",
                                f"--print-to-pdf={target}", f"{BASE}/sheet?code={code}&version={v}&view={view}"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
                pages = pdf_pages(target) if target.exists() else 0
                ok &= pages == 1
                print(f"{target.name}: {pages} sayfa")
        c.post("/api/reset")
        shutil.rmtree(profile, ignore_errors=True)
        print("Tamam: tüm PDF'ler tek sayfa." if ok else "UYARI: tek sayfa olmayan veya üretilemeyen PDF var.")
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    main()
