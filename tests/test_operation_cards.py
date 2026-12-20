"""Öneri, doğrulama ve kişisel yaprakların sürüm kilidi."""
import pytest
from fastapi.testclient import TestClient
from app import engine_bridge, main, session_store, operation_cards

CASES = {
    "K4": ("3/5 - 1/3 = 2/2", "4/15"),
    "K5": ("2 1/4 + 1 2/4 = 3/4", "3 3/4"),
    "K6": ("1/2 × 3 = 3/6", "3/2"),
    "K7": ("5/6 ÷ 1/2 = 5/12", "5/3"),
    "K8": ("1/6 + 2/6 + 2/6 = 3/6", "5/6"),
}


def decision(line):
    clean, bad = engine_bridge.sanitize_lines([line])
    assert not bad
    return engine_bridge.diagnose_paper("auto", clean, [], automatic=True)[0]


@pytest.mark.parametrize("code", CASES)
def test_only_evidence(code):
    line, right = CASES[code]
    expr = line.split("=")[0]
    assert decision(line)["candidate"] == code
    correct = decision(expr + "= " + right)
    assert code in correct["topics"] and correct["pattern"] == "DOGRU"
    assert "candidate" not in correct
    for end in ("", "99/97", "1/0", "0 = 0"):
        assert "candidate" not in decision(expr + "= " + end)


@pytest.mark.parametrize("code", CASES)
def test_card_flow(code):
    session_store.reset_all()
    path = "/api/session/T01"
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000),
                    headers={"X-KK-Client":"1"}) as c:
        s = c.post("/api/session", json=dict(session_code="T01",question_expr="auto")).json()
        s = c.put(path+"/lines", json=dict(version=s["version"],lines=[CASES[code][0]])).json()
        assert s["score"]["wrong"] == 1 and s["score"]["patterns"][code] == 1
        assert s["teacher_question"] == operation_cards.CARDS[code]["teacher_question"]
        v = s["version"]
        def post(route, **params):
            return c.post(path+"/"+route, json=dict(version=v, **params))
        def sheet():
            return c.get(path+"/print", params=dict(version=v))
        assert not post("approve",card=code).is_success
        assert not sheet().is_success
        assert post("rationale", outcome="confirmed_misconception").is_success
        assert post("approve",card=code).json()["printable"]
        initial = sheet().json()
        assert len(initial["sections"]) == len(initial["teacher"]["key"]) == 4
        assert initial["teacher"]["followup"] == operation_cards.SHEETS[code]["followup"]
        assert engine_bridge.check_student_text(initial["student_title"])[0]
        stats = c.get("/api/stats").json()
        assert stats["personal_sheets"] == stats["analysis"]["patterns"][code] == 1
        ex = post("exercises").json()["proposals"]
        assert len({p["expr"] for p in ex}) == 3
        for i,p in enumerate(ex):
            assert decision(p["expr"]+" = "+p["answer"])["pattern"] == "DOGRU"
            assert post("exercise-choice",index=i).is_success
            doc = sheet().json()
            assert p["expr"] in doc["sections"][2]["text"]
            assert p["expr"]+" = "+p["answer"] in doc["teacher"]["key"][2]
            assert "teacher_key" not in doc["sections"][2]
        assert post("exercise-choice",index=None).is_success
        assert sheet().json()["sections"] == initial["sections"]
        assert post("rationale",outcome="unclear").is_success
        assert sheet().status_code == 409
    session_store.reset_all()


def test_mixed_sheet_does_not_double_count_or_force_a_card():
    lines = [f"{i}) {pair[0]}" for i,pair in enumerate(CASES.values(),1)]
    d, items = engine_bridge.diagnose_paper("auto",lines,[],automatic=True)
    assert d["pattern"] == "BELIRSIZ" and not d.get("candidate")
    s = session_store.Session("T01","auto",lines=lines,items=items,diagnosis=d)
    score = s.public()["score"]
    assert score["total"] == score["wrong"] == sum(score["patterns"].values()) == 5
    assert score["points"] == 0
