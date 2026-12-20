"""Üret → Doğrula alıştırma önerisi (sahibi: Ahmet). Plan §3.2.

1. Gemini kart hedefine uygun kesir toplama alıştırmaları ÖNERİR (cevap istenmez).
2. Her öneri kurallarla doğrulanır (validate_exercise, check_student_text, bağlam-sayı tutarlılığı).
3. Cevabı her zaman Fraction hesaplar.
4. Öğretmen geçenlerden birini seçer.
İnternet/kota yoksa: app/question_bank.json (Rabia) veya kurallardan deterministik olarak üretilen sorular.
"""
import json
import logging
import random
import re
import time
from fractions import Fraction
from pathlib import Path

from pydantic import BaseModel, Field, StrictInt, ValidationError

from app import engine_bridge, vlm_reader

log = logging.getLogger("kagitkopru.exercise")

N_PROPOSALS = 4
N_OFFLINE = 3
BANK_PATH = Path(__file__).with_name("question_bank.json")

TARGETS = {
    "K1": "Toplam 1'i aşmasın. Öğrenci paydanın bütünün kaç eş parçaya bölündüğünü gösterdiğini görsün.",
    "K2": "Toplam 1'i aşmasın. Küçük paydalı kesir (örn. yarım, üçte bir) büyük paydaya genişletilmeden toplanamasın.",
    "K3": "Toplam 1'den BÜYÜK olsun; sonuç tam sayılı kesir olarak da yazılabilsin.",
}


class _RateLimited(Exception):
    pass


class _Proposal(BaseModel):
    a: StrictInt
    b: StrictInt
    c: StrictInt
    d: StrictInt
    context: str = Field(description="En fazla 140 karakterlik günlük hayat bağlamı; iki kesir a/b biçiminde geçer.")


class _Proposals(BaseModel):
    exercises: list[_Proposal]


def _prompt(card: str, avoid: str) -> str:
    return f"""5. sınıf öğrencisi için {N_PROPOSALS} kesir toplama alıştırması öner.
Kurallar:
- Biçim a/b + c/d. İki kesir de 1'den küçük, paydalar farklı ve paydalardan biri diğerinin katı.
- Bütün sayılar 1 ile 12 arasında.
- Hedef: {TARGETS[card]}
- Her alıştırma için en fazla 140 karakterlik, günlük hayattan kısa bir bağlam cümlesi yaz. İki kesir cümlede a/b biçiminde geçsin.
- Kişi adı kullanma; "bir öğrenci", "sınıf" gibi ifadeler kullan.
- Cevabı yazma. "hata", "yanlış", "zayıf" gibi kelimeler kullanma.
- {avoid} işlemini tekrar etme; alıştırmalar birbirinden farklı olsun."""


def _mixed(f: Fraction) -> str:
    if f.denominator == 1:
        return str(f.numerator)
    whole, rest = divmod(f.numerator, f.denominator)
    return f"{whole} tam {rest}/{f.denominator}" if whole else f"{rest}/{f.denominator}"


def _same_pair(a: int, b: int, c: int, d: int, expr: str) -> bool:
    """'1/4 + 1/2' ile '1/2 + 1/4' aynı işlemdir."""
    return sorted([f"{a}/{b}", f"{c}/{d}"]) == sorted(x.strip() for x in expr.split("+"))


def _mentions(context: str, num: int, den: int) -> bool:
    """Bağlamda kesir TAM olarak geçiyor mu? ('1/2', '11/24' içinde eşleşmez)."""
    return re.search(rf"(?<!\d){num}\s*/\s*{den}(?!\d)", context) is not None


def _check(p: dict, card: str, avoid: str = "") -> dict:
    """Bir öneriyi doğrular; cevabı Fraction ile ekler. Bozuk girdi asla istisna fırlatmaz."""
    try:
        a, b, c, d = (p[k] for k in ("a", "b", "c", "d"))
        if any(type(n) is not int for n in (a, b, c, d)):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return {"a": 0, "b": 0, "c": 0, "d": 0, "expr": "?", "context": "", "valid": False,
                "reason": "Öneri eksik veya bozuk."}
    context = str(p.get("context") or "").strip()[:200]
    ok, reason = engine_bridge.validate_exercise(a, b, c, d, card)
    if ok and avoid and _same_pair(a, b, c, d, avoid):
        ok, reason = False, "Öğrencinin çözdüğü soruyla aynı."
    if ok and context:
        text_ok, found = engine_bridge.check_student_text(context)
        if not text_ok:
            ok, reason = False, "Bağlam metni uygun değil: " + ", ".join(found)
        elif not (_mentions(context, a, b) and _mentions(context, c, d)):
            ok, reason = False, "Bağlamdaki kesirler işlemle uyuşmuyor."
    out = {"a": a, "b": b, "c": c, "d": d, "expr": f"{a}/{b} + {c}/{d}", "context": context,
           "valid": ok, "reason": reason}
    if ok:
        total = engine_bridge.correct_sum(a, b, c, d)  # Cevabı model DEĞİL kurallar verir
        out["answer"] = f"{total.numerator}/{total.denominator}" if total.denominator != 1 else str(total.numerator)
        out["answer_mixed"] = _mixed(total)
    return out


def _offline(card: str, seed: str, avoid: str) -> list[dict]:
    """Önce Rabia'nın soru bankası; yoksa kurallardan deterministik üretim."""
    pool: list[dict] = []
    if BANK_PATH.exists():
        try:
            bank = json.loads(BANK_PATH.read_text(encoding="utf-8"))
            pool = [dict(q, context=q.get("context", "")) for q in bank.get(card, []) if isinstance(q, dict)]
        except (ValueError, OSError, AttributeError, TypeError):
            log.warning("question_bank.json okunamadı; kurallardan üretiliyor")
    if not pool:
        dens = range(2, 13)
        pool = [{"a": a, "b": b, "c": c, "d": d, "context": ""}
                for b in dens for d in dens for a in range(1, b) for c in range(1, d)
                if engine_bridge.validate_exercise(a, b, c, d, card)[0]]
    random.Random(seed).shuffle(pool)  # Kod başına farklı ama tekrarlanabilir seçim
    out, seen = [], set()
    for p in pool:
        checked = _check(p, card, avoid)
        key = frozenset([(checked["a"], checked["b"]), (checked["c"], checked["d"])])
        if checked["valid"] and key not in seen:
            seen.add(key)
            out.append(checked)
        if len(out) == N_OFFLINE:
            break
    return out


def propose(card: str, session_code: str, avoid_expr: str) -> dict:
    from app import operation_cards
    if card in operation_cards.CARDS:
        return operation_cards.propose(card, avoid_expr)
    started = time.perf_counter()
    source, message, proposals = "offline", "", []
    from app import netcheck
    if vlm_reader.is_configured() and not netcheck.internet_ok():
        message = "İnternet yok; çevrimdışı sorular kullanıldı."
    elif vlm_reader.is_configured():
        from google.genai import errors

        try:
            with vlm_reader.call_slot() as slot:
                if slot is None:
                    raise _RateLimited()
                response = vlm_reader._get_client().models.generate_content(
                    model=vlm_reader._model(),
                    contents=[_prompt(card, avoid_expr)],
                    config={
                        "response_mime_type": "application/json",
                        "response_json_schema": _Proposals.model_json_schema(),
                    },
                )
            parsed = _Proposals.model_validate_json(response.text or "")
            proposals = [dict(_check(p.model_dump(), card, avoid_expr), source="gemini")
                         for p in parsed.exercises[:N_PROPOSALS]]
            source = "gemini"
        except _RateLimited:
            message = "Çok sık istek; çevrimdışı sorular kullanıldı."
        except errors.APIError as exc:
            message = "Kota doldu; çevrimdışı sorular kullanıldı." if exc.code == 429 else f"Model hatası ({exc.code}); çevrimdışı sorular kullanıldı."
        except ValidationError:
            message = "Model yanıtı beklenen biçimde değil; çevrimdışı sorular kullanıldı."
        except Exception as exc:  # zaman aşımı, bağlantı
            log.warning("Alıştırma önerisi başarısız: %s", type(exc).__name__)
            message = "Modele ulaşılamadı; çevrimdışı sorular kullanıldı."
    else:
        message = "Gemini anahtarı yok; çevrimdışı sorular kullanıldı."

    if not any(p["valid"] for p in proposals):
        if source == "gemini":
            message = "Modelin önerilerinin hiçbiri doğrulamadan geçmedi; çevrimdışı sorular eklendi."
        proposals = proposals + [dict(p, source="offline") for p in _offline(card, f"{session_code}|{card}", avoid_expr)]
        if source != "gemini":
            source = "offline"

    elapsed = int((time.perf_counter() - started) * 1000)
    valid = sum(1 for p in proposals if p["valid"])
    log.info("exercises card=%s source=%s proposed=%d valid=%d ms=%d", card, source, len(proposals), valid, elapsed)
    return {"source": source, "message": message, "elapsed_ms": elapsed,
            "proposals": proposals, "valid_count": valid, "rejected_count": len(proposals) - valid}
