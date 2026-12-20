"""KâğıtKöprü için kesin kesir aritmetiği."""
import re
from fractions import Fraction

from app import fraction_operations
from app.fraction_operations import Diagnosis


def parse_value(text: str) -> Fraction | None:
    """Doğal sayı, kesir veya tam sayılı kesri oku."""
    if not isinstance(text, str):
        return None
    value = text.strip()
    try:
        if re.fullmatch(r"[0-9]+", value):
            return Fraction(int(value))
        match = re.fullmatch(
            r"(?:([0-9]+) +(?:tam +)?)?([0-9]+) */ *([0-9]+)", value
        )
        if not match:
            return None
        whole, numerator, denominator = match.groups()
        return int(whole or 0) + Fraction(int(numerator), int(denominator))
    except (ValueError, ZeroDivisionError):
        return None


def correct_sum(a: int, b: int, c: int, d: int) -> Fraction:
    """a/b + c/d işlemini yuvarlamadan hesapla."""
    return Fraction(a, b) + Fraction(c, d)


def validate_exercise(a: int, b: int, c: int, d: int, pattern: str) -> tuple[bool, str]:
    """Önerilen iki kesrin kart hedefiyle ve uygulamanın sınırlarıyla uyumunu denetle."""
    if pattern not in ("K1", "K2", "K3"):
        return False, "Kart K1, K2 veya K3 olmalı."
    if any(type(n) is not int or not 1 <= n <= 12 for n in (a, b, c, d)):
        return False, "Pay ve paydalar 1 ile 12 arasında tam sayı olmalı."
    if a >= b or c >= d:
        return False, "Her iki kesir de bir bütünden küçük olmalı."
    if Fraction(a, b).denominator != b or Fraction(c, d).denominator != d:
        return False, "Kesirler en sade biçimde olmalı."
    if b == d or max(b, d) % min(b, d):
        return False, "Paydalar farklı olmalı ve biri diğerinin katı olmalı."
    total = correct_sum(a, b, c, d)
    if pattern == "K3" and total <= 1:
        return False, "K3 için toplam bir bütünü aşmalı."
    if pattern in ("K1", "K2") and total > 1:
        return False, "K1 ve K2 için toplam bir bütünü aşmamalı."
    return True, ""


_SUM = re.compile(r"([0-9]+) */ *([0-9]+) *\+ *([0-9]+) */ *([0-9]+)")


def _operands(text: str) -> tuple[int, int, int, int] | None:
    match = _SUM.fullmatch(text.strip())
    if not match:
        return None
    try:
        a, b, c, d = map(int, match.groups())
    except ValueError:
        return None
    return (a, b, c, d) if b and d else None


def diagnose(question_expr: str, lines: list[str]) -> Diagnosis:
    """Onaylanan adımlardan tek bir kural adayı çıkar. Son kararı öğretmen verir."""
    question = _operands(question_expr) if isinstance(question_expr, str) else None
    if (not question and isinstance(question_expr, str) and lines
            and all(isinstance(line, str) for line in lines)
            and fraction_operations.is_question(question_expr)):
        return fraction_operations.diagnose(question_expr.strip(), lines)
    if not question or not lines or not all(isinstance(line, str) for line in lines):
        return Diagnosis("BELIRSIZ", "Soruyu ve çözüm satırlarını kontrol edin.", None)
    a, b, c, d = question
    if max(b, d) % min(b, d):
        return Diagnosis("BELIRSIZ", "Paydalar desteklenen soru ailesine uymuyor.", None)

    # Gemini eşitlik zincirini tek satırda veya '= ...' biçiminde bölebilir.
    steps = []
    for line in lines:
        parts = line.strip().removeprefix("=").split("=")
        steps.extend(part.strip() for part in parts)
    final = steps[-1]
    result = parse_value(final)
    if result is None:
        return Diagnosis("BELIRSIZ", "Sonuç okunamadı. Son satırı kontrol edin.", None)

    has_work = False
    for step in steps[:-1]:
        operands = _operands(step)
        if operands is None and parse_value(step) is None:
            return Diagnosis("BELIRSIZ", "Ara adımları kontrol edin.", final)
        if operands != question:
            has_work = True

    total = correct_sum(a, b, c, d)
    candidates = [
        ("DOGRU", total, "Sonuç doğru toplama eşit."),
        ("K1", Fraction(a + c, b + d), "Paylar ve paydalar ayrı ayrı toplanmış olabilir."),
    ]
    if b != d:
        candidates.append(("K2", Fraction(a + c, max(b, d)),
                           "Ortak paydaya geçerken pay aynı bırakılmış olabilir."))
    if total > 1:
        candidates.append(("K3", total - 1, "Sonuçta bir bütün eksik kalmış olabilir."))

    matches = [(code, reason) for code, value, reason in candidates if value == result]
    if len(matches) > 1:
        return Diagnosis("BELIRSIZ", "Birden fazla kural eşleşti. İşlem sırasını sorun.", final)
    if not matches:
        return Diagnosis("BELIRSIZ", "Sonuç tanımlı kurallarla eşleşmedi.", final)
    direct_equal_sum = b == d and result == total and len(steps) == 2 and _operands(steps[0]) == question
    if not has_work and (len(steps) == 1 or (result.denominator == 1 and not direct_equal_sum)):
        return Diagnosis("BELIRSIZ", "Ara adım görülmüyor. İşlem sırasını sorun.", final)
    code, reason = matches[0]
    return Diagnosis(code, reason, final)
