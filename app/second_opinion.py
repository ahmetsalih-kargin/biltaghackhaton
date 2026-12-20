"""Tek kullanımlık okuma eşleştirmesi. Fotoğraf veya isim saklanmaz."""
import hashlib
import json
import threading
import time
import uuid

from app.scoring import is_gradable

_pending = {}
_lock = threading.Lock()


def fingerprint(lines):
    return hashlib.sha256(json.dumps(lines).encode()).digest()


def remember(lines, suggestions, rejected, verification=None, question_count=None):
    key = uuid.uuid4().hex
    with _lock:
        now = time.monotonic()
        while _pending and (len(_pending) >= 256 or next(iter(_pending.values()))[0] < now):
            del _pending[next(iter(_pending))]
        _pending[key] = (now + 300, fingerprint(lines), tuple(suggestions), bool(rejected), verification, question_count)
    return key


def clear():
    with _lock:
        _pending.clear()


def compare(key, lines, diagnosis, items):
    with _lock:
        record = _pending.pop(key, None)
    if not record or record[0] < time.monotonic() or record[1] != fingerprint(lines):
        return {"status": "unavailable", "points": None, "rows": []}
    votes, rejected, verification, count = record[2:]
    result = _compare_votes(votes, rejected, verification, diagnosis, items)
    result["question_count"] = count
    result["vote_count"] = len(votes)
    result["filtered"] = rejected
    return result


def _compare_votes(votes, rejected, verification, diagnosis, items):
    decisions = [it["diagnosis"] for it in items] or [diagnosis]
    if verification == "denominator":
        return {"status": "denominator_review", "points": None, "rows": [], "verification": verification}
    if verification in ("whole_added", "whole_uncertain"):
        return {"status": "whole_review", "points": None, "rows": [], "verification": verification}
    if rejected or len(votes) != len(decisions):
        return {"status": "unaligned", "points": None, "rows": [], "verification": verification}
    rows = []
    for vote, decision in zip(votes, decisions):
        pattern, _, value = vote.partition("_")
        rows.append({"ai": pattern, "points": int(value) if value else None,
                     "engine": decision["pattern"], "agree": pattern == decision["pattern"]})
    n = sum(row["points"] is not None for row in rows)
    total = sum(row["points"] or 0 for row in rows)
    status = "agree" if all(row["agree"] for row in rows) else "disagree"
    if verification == "symbol":
        status = "symbol_review"
    # Her iki taraf da tüm soruları puanlayabilmeli. Yalnızca etiketleri koru.
    full = n == len(rows) and all(is_gradable(d) for d in decisions)
    if not full:
        for row in rows:
            row["points"] = None
    return {"status": status,
            "points": (2*total+n)//(2*n) if n and full else None, "rows": rows, "verification": verification}
