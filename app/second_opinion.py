"""Tek kullanımlık okuma eşleştirmesi. Fotoğraf veya isim saklanmaz."""
import hashlib
import json
import threading
import time
import uuid

_pending = {}
_lock = threading.Lock()


def fingerprint(lines):
    return hashlib.sha256(json.dumps(lines).encode()).digest()


def remember(lines, suggestions, rejected, verification=None):
    key = uuid.uuid4().hex
    with _lock:
        now = time.monotonic()
        while _pending and (len(_pending) >= 256 or next(iter(_pending.values()))[0] < now):
            del _pending[next(iter(_pending))]
        _pending[key] = (now + 300, fingerprint(lines), tuple(suggestions), bool(rejected), verification)
    return key


def clear():
    with _lock:
        _pending.clear()


def compare(key, lines, diagnosis, items):
    with _lock:
        record = _pending.pop(key, None)
    if not record or record[0] < time.monotonic() or record[1] != fingerprint(lines):
        return {"status": "unavailable", "points": None, "rows": []}
    votes, rejected, verification = record[2:]
    decisions = [it["diagnosis"] for it in items] or [diagnosis]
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
    # Motorla aynı kural: puansız (BELIRSIZ) öneri varsa 100 üzerinden puan yok.
    full = n == len(rows)
    return {"status": status,
            "points": (2*total+n)//(2*n) if n and full else None, "rows": rows, "verification": verification}
