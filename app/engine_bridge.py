"""Rabia'nın modüllerine köprü (sahibi: Ahmet).

Plan §8.2: Rabia'nın fonksiyonları hazır olana kadar aynı imzalı GEÇİCİ (stub) sürümler
kullanılır. Rabia app/security_guard.py veya app/fraction_engine.py içine gerçek
fonksiyonu yazdığı anda bu köprü otomatik olarak onu kullanır; burada değişiklik gerekmez.
"""
import re

try:  # Rabia'nın dosyaları henüz yoksa sorun değil
    from app import security_guard as _sg
except ImportError:
    _sg = None
try:
    from app import fraction_engine as _fe
except ImportError:
    _fe = None

# GEÇİCİ: Yalnızca rakam, / + = ( ) boşluk ve 'tam' sözcüğü.
_STUB_ALLOWED = re.compile(r"^(?:[0-9/+=() ]|tam)+$")


def _stub_sanitize_lines(raw_lines: list[str]) -> tuple[list[str], list[str]]:
    accepted, rejected = [], []
    for line in raw_lines:
        clean = " ".join(str(line).split())
        if not clean:
            continue  # Boş satır ne kabul ne ret sayılır
        if _STUB_ALLOWED.fullmatch(clean) and any(ch.isdigit() for ch in clean):
            accepted.append(clean)
        else:
            rejected.append(clean)
    return accepted, rejected


def sanitize_lines(raw_lines: list[str]) -> tuple[list[str], list[str]]:
    fn = getattr(_sg, "sanitize_lines", None)
    return fn(raw_lines) if fn else _stub_sanitize_lines(raw_lines)


def using_stub() -> bool:
    return getattr(_sg, "sanitize_lines", None) is None


def diagnose(question_expr: str, lines: list[str]) -> dict:
    """Rabia'nın fraction_engine.diagnose fonksiyonunu çağırır; yoksa dürüst bir GEÇİCİ sonuç döner.

    Geçici sürüm teşhis UYDURMAZ: her zaman BELIRSIZ döner, kartı öğretmen elle seçer.
    """
    fn = getattr(_fe, "diagnose", None)
    if fn is None or not lines:
        reason = ("Satır yok." if not lines
                  else "Kural motoru henüz bağlanmadı; kartı öğretmen seçer.")
        return {"pattern": "BELIRSIZ", "reason": reason, "final_value": None, "engine": "stub"}
    d = fn(question_expr, lines)
    return {
        "pattern": getattr(d, "pattern", "BELIRSIZ"),
        "reason": getattr(d, "reason", ""),
        "final_value": getattr(d, "final_value", None),
        "engine": "fraction_engine",
    }
