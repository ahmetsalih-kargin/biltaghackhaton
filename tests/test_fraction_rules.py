import json
from fractions import Fraction
from pathlib import Path

import pytest

from app.fraction_engine import correct_sum, diagnose, parse_value, validate_exercise


@pytest.mark.parametrize("text, expected", [
    ("3/4", Fraction(3, 4)),
    ("1 1/4", Fraction(5, 4)),
    ("1 tam 1/4", Fraction(5, 4)),
    ("10/8", Fraction(5, 4)),
    ("2", Fraction(2)),
    (" 0 / 3 ", Fraction(0)),
])
def test_parse_value(text, expected):
    assert parse_value(text) == expected


@pytest.mark.parametrize("text", ["3/0", "abc", "__import__", "", "1/2+1/4", "1 tam 1/0"])
def test_invalid_value(text):
    assert parse_value(text) is None


@pytest.mark.parametrize("args, expected", [
    ((3, 4, 1, 2), Fraction(5, 4)),
    ((1, 2, 1, 4), Fraction(3, 4)),
    ((1, 3, 1, 6), Fraction(1, 2)),
    ((5, 6, 1, 3), Fraction(7, 6)),
])
def test_correct_sum(args, expected):
    assert correct_sum(*args) == expected


@pytest.mark.parametrize("question, k1, k2, total, remainder", [
    ("3/4 + 1/2", "4/6", "3/4 + 1/4 = 1", "5/4", "1/4"),
    ("1/2 + 1/4", "2/6", "1/4 + 1/4 = 2/4", "3/4", None),
    ("1/3 + 1/6", "2/9", "1/6 + 1/6 = 2/6", "3/6", None),
    ("5/6 + 1/3", "6/9", "5/6 + 1/6 = 1", "7/6", "1/6"),
])
@pytest.mark.parametrize("code", ["K1", "K2", "K3", "DOGRU", "BELIRSIZ"])
def test_question_families(question, k1, k2, total, remainder, code):
    cases = {"K1": k1, "K2": k2, "DOGRU": total, "BELIRSIZ": "11/12",
             "K3": f"{total} = {remainder}" if remainder else "0/1"}
    expected = "BELIRSIZ" if code == "K3" and not remainder else code
    decision = diagnose(question, [question, cases[code]])
    assert decision.pattern == expected
    assert decision.reason


@pytest.mark.parametrize("value", ["5/4", "10/8", "1 1/4", "1 tam 1/4"])
def test_equivalent_answers(value):
    d = diagnose("3/4+1/2", [f"3/4 + 1/2 = {value}"])
    assert (d.pattern, d.final_value) == ("DOGRU", value)


@pytest.mark.parametrize("question, lines", [
    ("1/0 + 1/2", ["1/4", "1/2"]),
    ("1/2 + 1/3", ["3/6 + 2/6", "5/6"]),
    ("1/2 + 1/4", ["1/0", "3/4"]),
    ("1/2 + 1/4", ["1/2 + 1/4", "3/0"]),
    ("1/2 + 1/4", ["?", "3/4"]),
    ("1/2 + 1/4", ["3/4"]),
    ("3/4 + 1/2", ["3/4 + 1/2 = 1"]),
    ("5/6 + 1/3", ["5/6 + 1/3", "6/6"]),
    ("3/4 + 1/2", []),
    ("3/4 + 1/2", ["3/4 + 1/2 = "]),
    ("3/4 + 1/2", ["3/4 + 1/2 = 5/4", "abc"]),
])
def test_uncertain(question, lines):
    assert diagnose(question, lines).pattern == "BELIRSIZ"


def test_collision_only_affects_matching_value():
    # 1/2 + 3/2 = 2, K1 = 4/4 ve K3 = 2 - 1.
    q = "1/2 + 3/2"
    d = diagnose(q, [q, "4/2", "1"])
    assert d.pattern == "BELIRSIZ" and "Birden fazla" in d.reason
    assert diagnose(q, [q, "4/2", "2"]).pattern == "DOGRU"


def test_k2_k3_collision_uses_fraction_equality():
    d = diagnose("4/2 + 1/4", ["4/4 + 1/4", "10/8"])
    assert d.pattern == "BELIRSIZ" and "Birden fazla" in d.reason


@pytest.mark.parametrize("q, lines, expected", [
    ("1/3 + 1/6", ["1/3 + 1/6 = 2/6 + 1/6 = 3/6", "= 1/2"], "DOGRU"),
    ("3/4 + 1/2", ["3/4 + 1/2 = 4/6"], "K1"),
    ("1/2 + 1/4", ["1/4 + 1/4 = 2/4"], "K2"),
    ("5/6 + 1/3", ["5/6 + 1/3 = 5/6 + 2/6", "= 7/6 = 1/6"], "K3"),
    ("3/4 + 1/2", ["1"], "BELIRSIZ"),
])
def test_session_integration(monkeypatch, q, lines, expected):
    from app import session_store

    monkeypatch.setattr(session_store, "_sessions", {})
    monkeypatch.setattr(session_store, "_decisions", {})
    session_store.start("R05", q)
    state = session_store.set_lines("R05", lines, "photo")
    assert state["diagnosis"]["engine"] == "fraction_engine"
    assert state["diagnosis"]["pattern"] == expected
    assert state["teacher_question"]
    assert not state["printable"]


def test_edit_after_approval_recomputes_and_locks_print(monkeypatch):
    from app import session_store as store

    monkeypatch.setattr(store, "_sessions", {})
    monkeypatch.setattr(store, "_decisions", {})
    store.start("R05", "1/2 + 1/4")
    photo = store.set_lines("R05", ["1/4 + 1/4 = 2/4"], "photo")
    version = photo["version"]
    store.set_rationale("R05", version, "confirmed_misconception")
    assert store.approve("R05", version, "K2")["printable"]
    updated = store.set_lines("R05", ["2/4 + 1/4 = 3/4"], "manual")
    assert updated["diagnosis"]["pattern"] == "DOGRU"
    assert not updated["printable"] and updated["selected_card"] is None
    with pytest.raises(store.Conflict):
        store.approve("R05", version, "K2")


BANK = json.loads((Path(__file__).resolve().parents[1] / "app" / "question_bank.json")
                  .read_text(encoding="utf-8"))


@pytest.mark.parametrize("args", [
    (1, 0, 1, 4, "K1"), (1, 2, 1, 0, "K2"), (0, 2, 1, 4, "K1"),
    (1, 2, -1, 4, "K2"), (1, 2, 1, 14, "K1"), (13, 2, 1, 4, "K2"),
    (1, 2, 1, 3, "K1"), (1, 2, 1, 2, "K2"), (2, 4, 1, 8, "K2"),
    (1, 2, 5, 4, "K3"), (1, 2, 1, 4, "K3"), (1, 2, 3, 4, "K1"),
    (1, 2, 3, 4, "K2"), (1, 2, 1, 4, "K4"), (True, 2, 1, 4, "K1"),
    (1, 2, 1.0, 4, "K2"), ("1", 2, 1, 4, "K2"),
])
def test_invalid_exercise(args):
    valid, reason = validate_exercise(*args)
    assert not valid and reason


def test_bank_size_and_distinct_pairs():
    assert set(BANK) == {"K1", "K2", "K3"}
    assert all(len(pool) == 5 for pool in BANK.values())
    pairs = {frozenset(((p["a"], p["b"]), (p["c"], p["d"])))
             for pool in BANK.values() for p in pool}
    assert len(pairs) == 15


@pytest.mark.parametrize("card, item", [
    (card, item) for card, pool in BANK.items() for item in pool
])
def test_bank_item(card, item):
    from app import exercise_gen, security_guard

    a, b, c, d = (item[key] for key in "abcd")
    assert validate_exercise(a, b, c, d, card) == (True, "")
    assert validate_exercise(c, d, a, b, card) == (True, "")
    total = correct_sum(a, b, c, d)
    assert total == Fraction(a*d + b*c, b*d)
    assert str(total) == item["answer"]
    assert (total > 1) == (card == "K3")
    assert 0 < len(item["context"]) <= 140
    assert security_guard.check_student_text(item["context"]) == (True, [])
    # Uygulama bankadan gelen cevaba güvenmeden yeniden hesaplamalı.
    checked = exercise_gen._check(dict(item, answer="0"), card)
    assert checked["valid"] and checked["answer"] == item["answer"]


@pytest.mark.parametrize("card", ["K1", "K2", "K3"])
def test_offline_exercises(monkeypatch, card):
    from app import exercise_gen, netcheck, vlm_reader

    monkeypatch.setattr(vlm_reader, "is_configured", lambda: True)
    monkeypatch.setattr(netcheck, "internet_ok", lambda: False)
    monkeypatch.setattr(vlm_reader, "_get_client", lambda: pytest.fail("Gemini çağrıldı"))
    for item in BANK[card]:
        avoid = "{c}/{d} + {a}/{b}".format(**item)
        result = exercise_gen.propose(card, "R08", avoid)
        assert result["source"] == "offline"
        assert result["valid_count"] == 3 and result["rejected_count"] == 0
        allowed = {p["context"]: p["answer"] for p in BANK[card] if p != item}
        contexts = set()
        for p in result["proposals"]:
            assert p["source"] == "offline"
            assert allowed[p["context"]] == p["answer"]
            contexts.add(p["context"])
        assert len(contexts) == 3
