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


# ---------- Üret → Doğrula (plan §3.2, §8.2) ----------
from fractions import Fraction  # noqa: E402

# GEÇİCİ yasaklı kelimeler (Rabia'nın check_student_text'i gelene kadar)
_STUB_BANNED = ["hata", "yanlış", "yanlis", "yanılgı", "zayıf", "başarısız", "eksik", "aptal", "kötü", "puan"]
_STUB_TEXT_OK = re.compile(r"^[0-9A-Za-zÇĞİÖŞÜçğıöşüâîû /+=.,;:!?'\"()\-]+$")


def _stub_validate_exercise(a: int, b: int, c: int, d: int, pattern: str) -> tuple[bool, str]:
    if min(a, b, c, d) <= 0:
        return False, "Sayılar pozitif olmalı."
    if max(a, b, c, d) > 12:
        return False, "Sayılar 12'den büyük olamaz."
    if a >= b or c >= d:
        return False, "İki kesir de 1'den küçük olmalı."
    if Fraction(a, b).numerator != a or Fraction(c, d).numerator != c:
        return False, "Kesirler en sade biçimde yazılmalı."
    if b == d:
        return False, "Paydalar farklı olmalı."
    if max(b, d) % min(b, d) != 0:
        return False, "Paydalardan biri diğerinin katı olmalı."
    total = Fraction(a, b) + Fraction(c, d)
    if pattern == "K3" and total <= 1:
        return False, "Bu kart için toplam 1'den büyük olmalı."
    if pattern in ("K1", "K2") and total > 1:
        return False, "Bu kart için toplam 1'i aşmamalı."
    return True, ""


def _stub_check_student_text(text: str) -> tuple[bool, list[str]]:
    low = text.lower()
    found = [w for w in _STUB_BANNED if w in low]
    if len(text) > 160:
        found.append("çok uzun")
    if text and not _STUB_TEXT_OK.fullmatch(text):
        found.append("izinsiz karakter")
    return not found, found


def validate_exercise(a: int, b: int, c: int, d: int, pattern: str) -> tuple[bool, str]:
    fn = getattr(_fe, "validate_exercise", None)
    return fn(a, b, c, d, pattern) if fn else _stub_validate_exercise(a, b, c, d, pattern)


def check_student_text(text: str) -> tuple[bool, list[str]]:
    fn = getattr(_sg, "check_student_text", None)
    return fn(text) if fn else _stub_check_student_text(text)


def correct_sum(a: int, b: int, c: int, d: int) -> Fraction:
    """Cevabı HER ZAMAN kural tarafı hesaplar; modelin cevabı kullanılmaz."""
    fn = getattr(_fe, "correct_sum", None)
    return fn(a, b, c, d) if fn else Fraction(a, b) + Fraction(c, d)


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
