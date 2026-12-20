"""İki ve üç terimli işlemleri yalnızca kesin kesir aritmetiğiyle değerlendir."""
import re
from fractions import Fraction

from dataclasses import dataclass


@dataclass(frozen=True)
class Diagnosis:
    pattern: str
    reason: str
    final_value: str | None

# / yalnızca kesir çizgisidir. Bölme için ÷ ve : kullanılır.
_NUMBER = re.compile(r"(?:(?:([0-9]{1,3}) +(?:tam +)?)?([0-9]{1,3}) */ *([0-9]{1,3})|([0-9]{1,3}))")
_SYMBOLS = str.maketrans({"−": "-", "×": "*", "x": "*", "X": "*", "÷": ":"})
_PRECEDENCE = {"+": 1, "-": 1, "*": 2, ":": 2}


class Invalid(ValueError):
    """İşlem güvenilir biçimde puanlanamıyor."""


def evaluate(text):
    """İşlem önceliğini ve soldan birleşmeyi koru. En çok üç sayı kabul et."""
    src = text.translate(_SYMBOLS).strip()
    pos = terms = 0

    def peek():
        nonlocal pos
        while pos < len(src) and src[pos] == " ":
            pos += 1
        return src[pos:pos + 1]

    def atom(depth):
        nonlocal pos, terms
        if depth > 3 or terms >= 3:
            raise Invalid("En fazla üç terimli işlemler destekleniyor.")
        if peek() == "(":
            pos += 1
            value = expression(1, depth + 1)
            if peek() != ")":
                raise Invalid("Parantezleri kontrol edin.")
            pos += 1
            return value
        m = _NUMBER.match(src, pos)
        if not m:
            raise Invalid("Sayıları ve kesir çizgilerini kontrol edin.")
        pos = m.end()
        terms += 1
        whole, num, den, integer = m.groups()
        if integer is not None:
            return Fraction(int(integer))
        if not int(den):
            raise Invalid("Payda sıfır olamaz. Fotoğrafı ve işlemi kontrol edin.")
        if whole is not None and int(num) >= int(den):
            raise Invalid("Tam sayılı kesrin kesir kısmını kontrol edin.")
        return int(whole or 0) + Fraction(int(num), int(den))

    def expression(minimum, depth):
        nonlocal pos
        value = atom(depth)
        while _PRECEDENCE.get(peek(), 0) >= minimum:
            op = peek()
            pos += 1
            right = expression(_PRECEDENCE[op] + 1, depth)
            if op == "+":
                value += right
            elif op == "-":
                value -= right
            elif op == "*":
                value *= right
            elif not right:
                raise Invalid("Sıfıra bölme tanımsızdır. İşlemi kontrol edin.")
            else:
                value /= right
        return value

    negative = peek() == "-"
    if negative:
        pos += 1
    result = expression(1, 0)
    if peek() or (negative and terms != 1):
        raise Invalid("İşlem biçimini ve eksik değerleri kontrol edin.")
    return (-result if negative else result), terms


def is_question(text):
    if "/" not in text:
        return False
    try:
        return evaluate(text)[1] in (2, 3)
    except Invalid:
        return False


def diagnose(question, lines):
    """Öğrencinin sonucunu ve yazdığı bütün ara eşitlikleri ayrı ayrı doğrula."""
    if not lines:
        return Diagnosis("BELIRSIZ", "İşlem bulunamadı.", None)
    steps = []
    for i, line in enumerate(lines):
        line = line.strip()
        if i < len(lines) - 1:
            line = line.removesuffix("=").rstrip()
        if i:
            line = line.removeprefix("=").strip()
        steps.extend(x.strip() for x in line.split("="))
    if len(steps) < 2 or not all(steps) or steps[-1] == "?":
        return Diagnosis("BELIRSIZ", "Eksik adım veya sonuç var.", None)
    if steps[0] != question:
        return Diagnosis("BELIRSIZ", "İşlemi kontrol edin.", None)
    try:
        values = [evaluate(step) for step in steps]
    except Invalid as err:
        return Diagnosis("BELIRSIZ", str(err), None)
    if values[-1][1] != 1:
        return Diagnosis("BELIRSIZ", "Son işlem tamamlanmamış.", None)
    final = steps[-1]
    expected = values[0][0]
    for i, (value, _) in enumerate(values[1:], 1):
        if value != expected:
            reason = "Sonuç işlemle uyuşmuyor." if i == len(values)-1 else f"{i}. ara eşitlik işlemle uyuşmuyor."
            return Diagnosis("YANLIS", reason, final)
    return Diagnosis("DOGRU", "Sonuç ve yazılan eşitlikler doğru.", final)
