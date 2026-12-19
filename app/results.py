"""Sonuç özeti ekranı için veri (sahibi: Ahmet).

Benchmark sonuçlarını Rabia eval/summary.json dosyasına yazar (biçim: plan §12.1).
Dosya yoksa veya bir alan eksikse ekranda "henüz ölçülmedi" görünür; hiçbir değer uydurulmaz.
"""
import json
from pathlib import Path

from app import session_store, timing

SUMMARY_PATH = Path(__file__).resolve().parent.parent / "eval" / "summary.json"


def _benchmark() -> dict:
    if not SUMMARY_PATH.exists():
        return {"available": False, "message": "eval/summary.json henüz yok (benchmark yapılmadı)."}
    try:
        data = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        return {"available": False, "message": f"eval/summary.json okunamadı: {type(exc).__name__}"}
    if not isinstance(data, dict):
        return {"available": False, "message": "eval/summary.json beklenen biçimde değil."}
    return {"available": True, "data": data}


def collect() -> dict:
    return {
        "benchmark": _benchmark(),
        "timing": timing.summary(),
        "session_stats": session_store.stats(),
    }
