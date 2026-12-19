"""A9: Fotoğraf ve elle giriş süre ölçümü (sahibi: Ahmet). Plan §12, ölçüm 6.

- Her kâğıt iki kez işlenir: tek numaralı kâğıtta önce fotoğraf, çift numaralıda önce elle (dönüşümlü sıra).
- Süre: öğretmenin "Ölçümü başlat" demesinden kararın onaylanmasına kadar (istemci kronometresi).
- eval/timing.csv yalnızca sayılar ve kodlar içerir: görsel, satır içeriği veya isim YOK.
"""
import csv
import re
import statistics
import threading
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "eval" / "timing.csv"
FIELDS = ["timestamp", "paper_id", "session_code", "channel", "order_scheme", "order_position",
          "total_ms", "read_ms", "edit_count", "photo_status", "card", "version"]
PAPER_RE = re.compile(r"^P(?!00)[0-9]{2}$")
# Diske yazılan tek dosya: PIN'li bir cihazın istek yağdırarak diski doldurmasını önler.
# ~120 bayt/satır -> yaklaşık 4000 ölçüm; ölçüm protokolü için fazlasıyla yeter.
MAX_CSV_BYTES = 512 * 1024
_lock = threading.Lock()


def order_for(paper_id: str) -> str:
    """Dönüşümlü sıra: tek numara → önce fotoğraf, çift numara → önce elle."""
    return "photo_first" if int(paper_id[1:]) % 2 == 1 else "manual_first"


def record(row: dict) -> dict:
    paper = row["paper_id"].upper()
    if not PAPER_RE.fullmatch(paper):
        raise ValueError("Kâğıt numarası P01–P99 biçiminde olmalı.")
    scheme = order_for(paper)
    first = "photo" if scheme == "photo_first" else "manual"
    out = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "paper_id": paper,
        "session_code": row["session_code"],
        "channel": row["channel"],
        "order_scheme": scheme,
        "order_position": 1 if row["channel"] == first else 2,
        "total_ms": int(row["total_ms"]),
        "read_ms": int(row["read_ms"]) if row.get("read_ms") is not None else "",
        "edit_count": int(row.get("edit_count") or 0),
        "photo_status": row.get("photo_status") or "",
        "card": row.get("card") or "",
        "version": int(row.get("version") or 0),
    }
    with _lock:
        CSV_PATH.parent.mkdir(exist_ok=True)
        new = not CSV_PATH.exists()
        if not new and CSV_PATH.stat().st_size >= MAX_CSV_BYTES:
            raise ValueError("Ölçüm dosyası dolu; yeni kayıt alınmadı.")
        with CSV_PATH.open("a", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDS)
            if new:
                w.writeheader()
            w.writerow(out)
    return out


def _rows():
    if not CSV_PATH.exists():
        return
    with CSV_PATH.open(encoding="utf-8") as fh:
        yield from csv.DictReader(fh)


def summary() -> dict:
    # Tüm CSV'yi bellekte tutmadan her kâğıt ve yolun son kaydını al.
    last: dict[tuple[str, str], dict] = {}
    count = 0
    with _lock:
        for r in _rows():
            count += 1
            last[(r["paper_id"], r["channel"])] = r

    def med(channel: str) -> dict:
        vals = [int(r["total_ms"]) for (p, ch), r in last.items() if ch == channel]
        return {"n": len(vals), "median_s": round(statistics.median(vals) / 1000, 1) if vals else None}

    papers = {p for p, _ in last}
    diffs = [int(last[(p, "photo")]["total_ms"]) - int(last[(p, "manual")]["total_ms"])
             for p in papers if (p, "photo") in last and (p, "manual") in last]
    reads = [int(r["read_ms"]) for (p, ch), r in last.items() if ch == "photo" and r["read_ms"]]
    edits = [int(r["edit_count"]) for (p, ch), r in last.items() if ch == "photo"]
    return {
        "photo": med("photo"),
        "manual": med("manual"),
        "paired_papers": len(diffs),
        # Pozitif: fotoğraf daha YAVAŞ; negatif: fotoğraf daha hızlı
        "median_photo_minus_manual_s": round(statistics.median(diffs) / 1000, 1) if diffs else None,
        "median_read_s": round(statistics.median(reads) / 1000, 1) if reads else None,
        "photo_runs_with_edits": sum(1 for e in edits if e > 0),
        "rows_total": count,
    }
