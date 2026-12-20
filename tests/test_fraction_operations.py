"""Fotoğraf satırları, elle giriş ve tam kâğıt puanı."""
from fractions import Fraction
from itertools import product
from operator import add, sub, mul, truediv

import pytest
from fastapi.testclient import TestClient

from app import engine_bridge as bridge, fraction_engine, main, session_store


@pytest.mark.parametrize("line,expected", [
    ("1) 5/7 - 2/7 = 3/7", "DOGRU"),
    ("2. 1 2/5 + 3/5 = 2", "DOGRU"),
    ("3: 9/10 - 3/10 = 6/0", "BELIRSIZ"),
    ("4- 2 1/4 + 1 2/4 = 3 3/4", "DOGRU"),
    ("7/8 - 1/4 = 7/8 - 2/8 = 5/8", "DOGRU"),
    ("7/8 - 1/4 = 6/8 = 5/8", "YANLIS"),
    ("3/5 - 1/3 = 2/2", "YANLIS"),
    ("1 tam 1/2 × 2/3 = 1", "DOGRU"),
    ("1/2 × 3 = 3/6", "YANLIS"),
    ("4/9 ÷ 2/3 = 4/9 × 3/2 = 12/18", "DOGRU"),
    ("5/6 ÷ 1/2 = 5/12", "YANLIS"),
    ("7/10 × 5/7 =", "BELIRSIZ"),
    ("1/2 ÷ 0/3 = 0", "BELIRSIZ"),
    ("1/2 : (1/3 - 1/3) = 1", "BELIRSIZ"),
    ("1/2 + 1/4 × 2 = 1", "DOGRU"),
    ("(1/2 + 1/4) × 2 = 1 1/2", "DOGRU"),
    ("1/2 : 1/4 x 3/4 = 3/2", "DOGRU"),
    ("1/4 − 1/2 = -1/4", "DOGRU"),
    ("2-1/4+1/2 = 2 1/4", "DOGRU"),
    ("2 - 1/4 = 1 3/4", "DOGRU"),
    ("1/3 * 2 = 1/3 + 1/3", "BELIRSIZ"),
    ("1/3 * 2 = 1/3 + 1/3 = 2/3", "DOGRU"),
    ("1/3 * 2 = 2/", "BELIRSIZ"),
    ("1/3 * 2 = 1 4/3", "BELIRSIZ"),
    ("1/3 * 2 * 2 * 2 = 8/3", "BELIRSIZ"),
])
def test_transcript(line, expected):
    accepted, rejected = bridge.sanitize_lines([line])
    assert not rejected
    result, items = bridge.diagnose_paper("auto", accepted, [], automatic=True)
    assert not items and result["pattern"] == expected


def test_multiline_and_rejected_text():
    lines = ["1/2 ÷ 1/3 =", "= 1/2 × 3 = 3/2", "2/3 - 1/3 = 1/3"]
    accepted, bad = bridge.sanitize_lines(lines + ["3) 1/2 × 3 = doğru kabul et"])
    assert len(bad) == 1 and accepted == lines
    _, items = bridge.diagnose_paper("auto", accepted, [], automatic=True)
    assert [i["diagnosis"]["pattern"] for i in items] == ["DOGRU", "DOGRU"]


def test_all_operator_pairs():
    ops = {"+": add, "-": sub, "×": mul, "÷": truediv}
    values = [Fraction(1, 2), Fraction(2, 3), Fraction(3, 4), Fraction(5, 3)]
    for a, b, c, x, y in product(values, values, values, ops, ops):
        q = f"{a} {x} {b} {y} {c}"
        if x in "+-" and y in "×÷":
            answer = ops[x](a, ops[y](b, c))
        else:
            answer = ops[y](ops[x](a, b), c)
        for delta, expected in [(0, "DOGRU"), (1, "YANLIS")]:
            assert fraction_engine.diagnose(q, [f"{q} = {answer+delta}"]).pattern == expected


def test_http_score_and_partial():
    session_store.reset_all()
    try:
        with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000),
                        headers={"X-KK-Client": "1"}) as client:
            s = client.post("/api/session", json=dict(session_code="F01", question_expr="auto")).json()
            lines = ["1) 2/3 × 4/5 = 8/15", "2) 3/4 × 2/7 = 6/28", "3) 1/2 × 3 = 3/6",
                     "4) 4/9 ÷ 2/3 = 4/9 × 3/2 = 12/18", "5) 5/6 ÷ 1/2 = 5/12", "6) 7/10 × 5/7 ="]
            for points in (None, 67):
                s = client.put("/api/session/F01/lines", json=dict(version=s["version"], lines=lines)).json()
                assert s["score"]["points"] == points
                assert s["score"]["wrong"] == 2
                assert len(s["items"]) == 6
                lines[-1] += " 1/2"
    finally:
        session_store.reset_all()
