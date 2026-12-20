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


def _filter_math(raw_lines: list[str]) -> tuple[list[str], list[str]]:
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
from app import fraction_operations, operation_cards  # noqa: E402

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


# ---------- Toplu soru: bir kâğıtta birden fazla işlem ----------
_ADDITION = re.compile(r"^\s*(\d{1,3})\s*/\s*(\d{1,3})\s*\+\s*(\d{1,3})\s*/\s*(\d{1,3})\s*$")


def _addition(text: str) -> tuple[int, int, int, int] | None:
    m = _ADDITION.match(text or "")
    return (int(m[1]), int(m[2]), int(m[3]), int(m[4])) if m else None


def _same_addition(x: tuple, y: tuple) -> bool:  # 1/4 + 1/2 ile 1/2 + 1/4 aynı soru
    return sorted([(x[0], x[1]), (x[2], x[3])]) == sorted([(y[0], y[1]), (y[2], y[3])])


# Defterde soru numarası: "1)", "2.", "3:", "(4)", "a)" … Gemini numarayı satıra yazar; kural motoru
# "1) 3/4 + 1/2 = 4/6" satırını işlem olarak tanımaz (19 Aralık örnek kâğıt testi: 8/8 BELIRSIZ).
_NUMBERING = re.compile(r"^ *(?:\( *[0-9]{1,2} *\)|[0-9]{1,2} *[).]|[0-9]{1,2}[:-](?= +[0-9(][^=]*[+×÷*xX:−-])|[a-hA-H] *[).]) *(?=[0-9(])")
# Gemini bölmeyi iki noktayla da yazabiliyor. Soru etiketi önce ayrılır.
_OTHER_OP = re.compile(r"(?<=[0-9)]) *[-−×÷*xX:] *(?=[0-9(])")


def sanitize_lines(raw_lines: list[str]) -> tuple[list[str], list[str]]:
    """Etiketi koru, işlem dışı içerik varsa tüm satırı reddet."""
    accepted, rejected = [], []
    for raw in raw_lines:
        if not isinstance(raw, str):
            rejected.append(raw)
            continue
        line = raw.strip(" ")
        if not line:
            continue
        prefix = _NUMBERING.match(line)
        body = line[prefix.end():] if prefix else line
        if body.endswith("?") and body[:-1].rstrip(" ").endswith("="):
            body = body[:-1]
        # Sonuçtaki eksi yalnızca eşittirden hemen sonra ve sayı önünde geçerlidir.
        body = re.sub(r"= *[-−] *(?=[0-9])", "= ", body)
        # Her parça yine iki filtreden geçer.
        parts = _OTHER_OP.split(body)
        clean, bad = _filter_math(parts)
        if bad or len(clean) != len(parts):
            rejected.append(raw)
            continue
        accepted.append(re.sub(" +", " ", line))
    return accepted, rejected


def strip_numbering(line: str) -> tuple[str, bool]:
    """Satır başındaki soru numarasını kaldırır. ("1 1/4" gibi tam sayılı kesre dokunmaz.)"""
    m = _NUMBERING.match(line or "")
    if m and m.end() < len(line):
        return line[m.end():].strip(), True
    return (line or "").strip(), False


def _expr(ops: tuple) -> str:
    return f"{ops[0]}/{ops[1]} + {ops[2]}/{ops[3]}"


def split_problems(lines: list[str], known_questions, automatic=False) -> list[dict]:
    """Satırları sorulara böler. Emin olunamazsa BÖLMEZ ve boş liste döner (eski tek soru davranışı).

    - Numaralı satır ("2) …") her zaman yeni soru başlatır; sorusu satırın kendi iki kesirli toplamasıdır
      (yoksa question_expr=None: desteklenmeyen tip, uydurma teşhis yapılmaz).
    - Numarasız satır yalnızca (1) bilinen sorulardan biriyle başlıyorsa ve (2) önceki soru bir sonuçla
      bittiyse yeni soru sayılır. Böylece "1/2 + 1/4 = 2/4 + 1/4" / "= 3/4" gibi ara adımlar bölünmez.
    """
    known = [(q, _addition(q)) for q in known_questions]
    problems: list[dict] = []
    has_labels = any(_NUMBERING.match(line) for line in lines)
    for line in lines:
        text, numbered = strip_numbering(line)
        continuation = text.startswith("=")
        segments = [s.strip() for s in text.removeprefix("=").split("=")]
        ops = None if continuation else _addition(segments[0])
        match = next((q for q, o in known if ops and o and _same_addition(ops, o)), None)
        if automatic and ops:
            match = _expr(ops)
        elif not ops and not continuation and fraction_operations.is_question(segments[0]):
            match = segments[0]
        if numbered or (not problems and has_labels):
            label = _NUMBERING.match(line)
            problems.append({"question_expr": match or (_expr(ops) if ops else None), "lines": [text],
                             "label": label.group().strip() if label else None, "ended": False})
        elif match and (not problems or problems[-1]["ended"]):
            problems.append({"question_expr": match, "lines": [text], "ended": False})
        elif problems:
            problems[-1]["lines"].append(text)
        else:
            return []  # İlk satır bilinen bir soruyla başlamıyor: bölme yok
        last = segments[-1]
        problems[-1]["ended"] = bool(last) and "+" not in last and not _OTHER_OP.search(last)
    if len(problems) < 2:
        return []
    return [{"question_expr": p["question_expr"], "lines": p["lines"], "label": p.get("label")} for p in problems]


def tidy_for_diagnosis(lines: list[str]) -> list[str]:
    """Teşhis öncesi düzen (ekrandaki satırlar değişmez): soru numarası atılır; devamı olan satırın
    sonundaki '=' kaldırılır ("1/2 + 1/4 =" / "= 2/4 + 1/4 = 3/4" boş ara adım sayılmasın).
    Son satırdaki '=' kalır: "3/10 + 4/10 =" gerçekten cevapsızdır."""
    out = [strip_numbering(line)[0] for line in lines]
    return [line.rstrip().removesuffix("=").rstrip() if i < len(out) - 1 and line.rstrip().endswith("=") else line
            for i, line in enumerate(out)]


def _diagnose_item(question_expr: str | None, lines: list[str]) -> dict:
    if question_expr is None:
        return {"pattern": "BELIRSIZ", "final_value": None, "engine": "fraction_engine",
                "reason": "İşlem eksik, tanımsız veya desteklenmiyor. Sayıları ve işlem işaretlerini kontrol edin."}
    if not _addition(question_expr):
        # Toplu akışta etiket zaten ayrıldı. Tam sayıyla başlayan çıkarmayı koru.
        result = fraction_operations.diagnose(question_expr, lines)
        return {**vars(result), "engine": "fraction_engine", "arithmetic": True,
                **operation_cards.evidence(question_expr, lines, result)}
    return diagnose(question_expr, tidy_for_diagnosis(lines))


def aggregate(items: list[dict]) -> dict:
    """Soru başına teşhislerden öğrenci için tek öneri. Eşitlikte karar uydurulmaz: BELIRSIZ."""
    n = len(items)
    counts: dict[str, int] = {}
    for item in items:
        p = item["diagnosis"].get("candidate") or item["diagnosis"]["pattern"]
        counts[p] = counts.get(p, 0) + 1
    engine = "fraction_engine" if all(i["diagnosis"].get("engine") == "fraction_engine" for i in items) else "stub"
    errors = {p: c for p, c in counts.items() if p in ("K1", "K2", "K3") or p in operation_cards.CARDS}
    if errors:
        best = max(errors.values())
        top = sorted(p for p, c in errors.items() if c == best)
        if len(top) == 1:
            candidate = top[0] in operation_cards.CARDS
            pattern = ("BELIRSIZ" if counts.get("BELIRSIZ") else "YANLIS") if candidate else top[0]
            return {"pattern": pattern, **({"candidate": top[0]} if candidate else {}), "engine": engine, "final_value": None,
                    "reason": f"{n} sorudan {best} tanesinde {top[0]} örüntüsü olabilir. Soruları tek tek kontrol edin."}
        return {"pattern": "BELIRSIZ", "engine": engine, "final_value": None,
                "reason": f"{n} soruda farklı örüntüler eşit sayıda ({', '.join(top)}). Kararı öğretmen verir."}
    if counts.get("YANLIS") and not counts.get("BELIRSIZ"):
        return {"pattern": "YANLIS", "engine": engine, "final_value": None,
                "reason": f"{n} sorudan {counts['YANLIS']} tanesinde işlem veya sonuç hatalı."}
    if counts.get("DOGRU") == n:
        return {"pattern": "DOGRU", "engine": engine, "final_value": None,
                "reason": f"{n} sorunun hepsinde sonuç doğru."}
    return {"pattern": "BELIRSIZ", "engine": engine, "final_value": None,
            "reason": f"{n} sorudan bazılarında sonuç belirsiz. Satırları kontrol edin."}


def diagnose_paper(question_expr: str, lines: list[str], known_questions, automatic=False) -> tuple[dict, list[dict]]:
    """Otomatik modda numarasız soruda da işlem kâğıttan alınır.
    Birden fazla soru varsa her soru kendi işlemine göre ayrı teşhis edilir; genel öneri aggregate()."""
    problems = split_problems(lines, known_questions, automatic)
    if not problems:
        if lines:
            first, numbered = strip_numbering(lines[0])
            expr = first.split("=")[0].strip()
            if not _addition(expr) and fraction_operations.is_question(expr):
                decision = _diagnose_item(expr, [first, *lines[1:]])
                decision["paper_question"] = expr
                return decision, []
        if lines and (automatic or numbered):
            ops = _addition(strip_numbering(lines[0])[0].split("=")[0])
            expr = _expr(ops) if ops else None
            decision = _diagnose_item(expr, lines)
            if not expr and automatic:
                decision["reason"] = "İşlem okunamadı veya tanımsız. Paydaları ve işlem işaretlerini kontrol edin."
            decision["paper_question"] = expr or "desteklenmeyen tip"
            return decision, []
        if lines and (_OTHER_OP.search(lines[0]) or lines[0].split("=")[0].count("+") > 1):
            return _diagnose_item(None, lines), []
        return diagnose(question_expr, tidy_for_diagnosis(lines)), []
    items = [{**p, "question_expr": p["question_expr"] or "desteklenmeyen tip",
              "diagnosis": _diagnose_item(p["question_expr"], p["lines"])} for p in problems]
    return aggregate(items), items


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
    if pattern not in ("K1", "K2", "K3", "DOGRU", "YANLIS", "BELIRSIZ"):
        pattern = "BELIRSIZ"
    final_value = getattr(d, "final_value", None)
    return {
        "pattern": pattern,
        "reason": str(getattr(d, "reason", ""))[:200],
        "final_value": None if final_value is None else str(final_value)[:32],
        "engine": "fraction_engine",
    }
