"""Anonim, soru bazlı puanlama. Örüntüler kesin öğrenci tanısı değildir."""
from collections import Counter

from app import engine_bridge

PATTERNS = ("K1", "K2", "K3")


def evaluate(session):
    items = session.items
    single = session.diagnosis
    mismatch = False
    if session.lines and not items and not single.get("paper_question"):
        seen = engine_bridge._addition(session.lines[0].split("=")[0])
        selected = engine_bridge._addition(session.question_expr)
        mismatch = bool(seen and selected and not engine_bridge._same_addition(seen, selected))
    diagnoses = [i["diagnosis"] for i in items] if items else [single] if session.lines else []
    counts = Counter(d["pattern"] for d in diagnoses if not mismatch and d.get("engine") != "stub")
    errors = {k: counts[k] for k in PATTERNS}
    correct = counts["DOGRU"]
    wrong = sum(errors.values())
    n = correct + wrong
    excluded = len(diagnoses) - n
    # Puan yalnızca kâğıttaki BÜTÜN sorular puanlanabildiğinde verilir. Puan dışı soru
    # paydadan düşülürse 1 doğru + 5 desteklenmeyen soru 100 olurdu; 0 sayılırsa da
    # sistemin okuyamadığı doğru cevap öğrenciden puan götürürdü. İkisi de adil değil.
    return dict(correct=correct, wrong=wrong, excluded=excluded, total=len(diagnoses),
                patterns=errors, mismatch=mismatch, partial=bool(n and excluded),
                points=(200*correct+n)//(2*n) if n and not excluded else None)


def summarize(scores):
    points = [s["points"] for s in scores if s["points"] is not None]
    return {
        "graded": len(points),
        "average": round(sum(points)/len(points), 1) if points else None,
        "review": sum(s["excluded"] > 0 for s in scores),
        "patterns": {k: sum(s["patterns"][k] for s in scores) for k in PATTERNS},
        **{k: sum(s[k] for s in scores) for k in ("correct", "wrong", "excluded")},
    }
