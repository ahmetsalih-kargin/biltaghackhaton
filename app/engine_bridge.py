"""Rabia'nın modüllerine köprü (sahibi: Ahmet).

Plan §8.2: Rabia'nın fonksiyonları hazır olana kadar aynı imzalı GEÇİCİ (stub) sürümler
kullanılır. Rabia app/security_guard.py veya app/fraction_engine.py içine gerçek
fonksiyonu yazdığı anda bu köprü otomatik olarak onu kullanır; burada değişiklik gerekmez.
"""
import logging
import re

log = logging.getLogger("kagitkopru.bridge")


def _safe(name: str, fn, fallback, *args):
    """Rabia'nın fonksiyonu hata fırlatırsa demo çökmesin: logla, güvenli geçici sürüme düş."""
    try:
        return fn(*args)
    except Exception as exc:  # noqa: BLE001 — entegrasyon sınırı bilerek geniş
        log.error("%s hata verdi (%s); geçici sürüm kullanıldı", name, type(exc).__name__)
        return fallback(*args)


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
    if fn is None:
        return _stub_sanitize_lines(raw_lines)
    result = _safe("sanitize_lines", fn, _stub_sanitize_lines, raw_lines)
    try:
        accepted, rejected = result
        if all(isinstance(x, str) for x in accepted) and isinstance(rejected, (list, tuple)):
            # Rabia'nın filtresi geçirse bile geçici izinli-karakter kuralı da uygulanır (iki kat güvence)
            acc2, rej2 = _stub_sanitize_lines(list(accepted))
            return acc2, list(rejected) + rej2
    except (TypeError, ValueError):
        pass
    log.error("sanitize_lines beklenmeyen biçim döndürdü; geçici sürüm kullanıldı")
    return _stub_sanitize_lines(raw_lines)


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
    # Rabia'nın doğrulayıcısı ne derse desin, geçici kural her zaman da uygulanır (iki kat güvence):
    # sıfır payda veya 12'den büyük sayı hiçbir durumda öğrenciye gitmez.
    ok, reason = _stub_validate_exercise(a, b, c, d, pattern)
    fn = getattr(_fe, "validate_exercise", None)
    if not ok or fn is None:
        return ok, reason
    return _safe("validate_exercise", fn, lambda *_: (False, "Doğrulayıcı hata verdi."), a, b, c, d, pattern)


def check_student_text(text: str) -> tuple[bool, list[str]]:
    ok, found = _stub_check_student_text(text)
    fn = getattr(_sg, "check_student_text", None)
    if not ok or fn is None:
        return ok, found
    return _safe("check_student_text", fn, lambda *_: (False, ["metin denetimi hata verdi"]), text)


def correct_sum(a: int, b: int, c: int, d: int) -> Fraction:
    """Cevabı HER ZAMAN kural tarafı hesaplar; modelin cevabı kullanılmaz."""
    expected = Fraction(a, b) + Fraction(c, d)
    fn = getattr(_fe, "correct_sum", None)
    if fn is None:
        return expected
    got = _safe("correct_sum", fn, lambda *_: expected, a, b, c, d)
    if got != expected:  # Öğrenciye yanlış cevap anahtarı gitmesin
        log.error("correct_sum beklenenden farklı sonuç verdi; Fraction sonucu kullanıldı")
        return expected
    return got


def diagnose(question_expr: str, lines: list[str]) -> dict:
    """Rabia'nın fraction_engine.diagnose fonksiyonunu çağırır; yoksa dürüst bir GEÇİCİ sonuç döner.

    Geçici sürüm teşhis UYDURMAZ: her zaman BELIRSIZ döner, kartı öğretmen elle seçer.
    """
    fn = getattr(_fe, "diagnose", None)
    if fn is None or not lines:
        reason = ("Satır yok." if not lines
                  else "Kural motoru henüz bağlanmadı; kartı öğretmen seçer.")
        return {"pattern": "BELIRSIZ", "reason": reason, "final_value": None, "engine": "stub"}
    try:
        d = fn(question_expr, lines)
    except Exception as exc:  # noqa: BLE001
        log.error("diagnose hata verdi (%s); BELIRSIZ döndü", type(exc).__name__)
        return {"pattern": "BELIRSIZ", "reason": "Kural motoru bu satırları işleyemedi; kartı öğretmen seçer.",
                "final_value": None, "engine": "fraction_engine_error"}
    pattern = getattr(d, "pattern", "BELIRSIZ")
    if pattern not in ("K1", "K2", "K3", "DOGRU", "BELIRSIZ"):
        pattern = "BELIRSIZ"
    final_value = getattr(d, "final_value", None)
    return {
        "pattern": pattern,
        "reason": str(getattr(d, "reason", ""))[:200],
        "final_value": None if final_value is None else str(final_value)[:32],
        "engine": "fraction_engine",
    }
