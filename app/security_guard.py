"""KâğıtKöprü giriş ve öğrenci metni filtreleri. Ham içerik loglanmaz."""
import re
import unicodedata


_MATH = re.compile(r"(?:[0-9/+=() ]|(?<!\w)tam(?!\w))+")
_TEXT = re.compile(r"""[0-9A-Za-zÇĞİÖŞÜçğıöşüâîû /+=.,;:!?'"()\-]+""")
_BANNED = (
    "hata", "yanlış", "yanılgı", "zayıf", "başarısız",
    "eksik", "aptal", "kötü", "puan", "yetersiz", "beceriksiz",
)
_IDENTITY = re.compile(r"\b(?:ogrenci (?:adi|soyadi|numarasi)|ad soyad|(?:adi?|isim|soyadi?) *:)")


def sanitize_lines(raw_lines: list[str]) -> tuple[list[str], list[str]]:
    """Şüpheli satırı parçalamadan reddet. Aritmetik kararı kesir motoruna aittir."""
    accepted, rejected = [], []
    for line in raw_lines:
        if not isinstance(line, str):
            rejected.append("")
            continue
        clean = line.strip(" ")
        if not clean:
            continue
        if _MATH.fullmatch(clean) and any(c.isdigit() for c in clean):
            accepted.append(" ".join(clean.split()))
        else:
            rejected.append(line)
    return accepted, rejected


def _fold(text: str) -> str:
    """Türkçe büyük harfleri ve aksansız yazımları aynı biçimde karşılaştır."""
    decomposed = unicodedata.normalize("NFD", text.casefold().replace("ı", "i"))
    return "".join(c for c in decomposed if not unicodedata.combining(c))


_WORDS = {
    word: re.compile(r"(?<![a-z])" + r"[^a-z]*".join(_fold(word)))
    for word in _BANNED
}


def check_student_text(text: str) -> tuple[bool, list[str]]:
    """Kısa öğrenci metninde nötr dil ve karakter denetimi yap."""
    if not isinstance(text, str) or not text.strip():
        return False, ["boş metin"]
    if len(text) > 160:
        return False, ["çok uzun"]
    found = []
    if not _TEXT.fullmatch(text):
        found.append("izinsiz karakter")
    folded = _fold(text)
    if _IDENTITY.search(folded):
        found.append("kimlik alanı")
    # Ek almış ve harfleri aralıklı yazılmış ifadeleri de denetle.
    found.extend(word for word, pattern in _WORDS.items() if pattern.search(folded))
    return not found, found
