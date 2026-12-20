"""Anonim, soru bazlı puanlama. Örüntüler kesin öğrenci tanısı değildir."""
from collections import Counter
import re

from app import engine_bridge, operation_cards

PATTERNS = ("K1", "K2", "K3")


def is_gradable(diagnosis):
    return diagnosis.get("engine") != "stub" and diagnosis.get("pattern") in ("DOGRU", "YANLIS", *PATTERNS)


def check_count(session):
    found = len(session.items) or int(bool(session.lines))
    expected = session.expected_count if session.expected_count is not None else session.photo_count
    if expected is not None and expected != found:
        return f"Beklenen soru sayısı {expected}, okunan {found}. Fotoğrafı kontrol edin."
    if not session.expected_count:
        if session.photo_vote_count > found or session.photo_filtered or session.rejected_line_count:
            return "Bir soru atlanmış olabilir. Fotoğraftaki soru sayısını doğrulayın."
        labels = [re.sub(r"[^0-9a-h]", "", (it.get("label") or "").lower()) for it in session.items]
        if labels and all(x.isdigit() for x in labels):
            numbers = list(map(int, labels))
        elif labels and all(len(x) == 1 and x.isalpha() for x in labels):
            numbers = [ord(x) - 96 for x in labels]
        else:
            numbers = []
        if numbers and sorted(numbers) != list(range(1, found + 1)):
            return "Soru numaralarında atlama veya tekrar var. Fotoğrafla karşılaştırın."
    return ""


def evaluate(session):
    items = session.items
    single = session.diagnosis
    mismatch = False
    if session.lines and not items and not single.get("paper_question"):
        seen = engine_bridge._addition(session.lines[0].split("=")[0])
        selected = engine_bridge._addition(session.question_expr)
        mismatch = bool(seen and selected and not engine_bridge._same_addition(seen, selected))
    diagnoses = [i["diagnosis"] for i in items] if items else [single] if session.lines else []
    counts = Counter(d["pattern"] for d in diagnoses if not mismatch and is_gradable(d))
    errors = {k: counts[k] for k in PATTERNS}
    correct = counts["DOGRU"]
    wrong = sum(errors.values()) + counts["YANLIS"]
    for d in diagnoses:
        if not mismatch and d.get("candidate") in operation_cards.CARDS and is_gradable(d):
            errors[d["candidate"]] = errors.get(d["candidate"], 0) + 1
    n = correct + wrong
    excluded = len(diagnoses) - n
    # Puan yalnızca kâğıttaki BÜTÜN sorular puanlanabildiğinde verilir. Puan dışı soru
    # paydadan düşülürse 1 doğru + 5 desteklenmeyen soru 100 olurdu; 0 sayılırsa da
    # sistemin okuyamadığı doğru cevap öğrenciden puan götürürdü. İkisi de adil değil.
    return dict(correct=correct, wrong=wrong, excluded=excluded, total=len(diagnoses),
                patterns=errors, mismatch=mismatch, partial=bool(n and excluded),
                points=(200*correct+n)//(2*n) if n and not excluded and not getattr(session, "count_warning", "") else None)


def summarize(scores):
    patterns = dict.fromkeys(PATTERNS)
    for score in scores:
        patterns.update(score["patterns"])
    points = [s["points"] for s in scores if s["points"] is not None]
    return {
        "graded": len(points),
        "average": round(sum(points)/len(points), 1) if points else None,
        "review": sum(s["excluded"] > 0 for s in scores),
        "patterns": {k: sum(s["patterns"].get(k, 0) for s in scores)
                     for k in patterns},
        **{k: sum(s[k] for s in scores) for k in ("correct", "wrong", "excluded")},
    }
