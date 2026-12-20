"""Adil puan kuralı (Ahmet): puan dışı soru varsa 100 üzerinden puan verilmez."""
import pytest
from fastapi.testclient import TestClient

from app import main, second_opinion, session_store as store

RIGHT = "1/4 + 2/4 = 3/4"
WRONG = "3/4 + 1/2 = 4/6"
# Dört işlem artık destekleniyor. Eksik, tanımsız ve dört terimli örneklerle aynı puan kilidini sına.
UNSUPPORTED = ["3/4 - 1/4 =", "2/3 × 1/2 = 2/0", "1/2 ÷ 0/4 = 2",
               "1/5 + 1/5 + 1/5 + 1/5 = 4/5", "5/6 - 1/6 = ?"]


@pytest.fixture
def client():
    store.reset_all()
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000),
                    headers={"X-KK-Client": "1"}) as c:
        yield c
    store.reset_all()


def paper(c, code, lines):
    s = c.post("/api/session", json=dict(session_code=code, question_expr="auto")).json()
    return c.put(f"/api/session/{code}/lines", json=dict(version=s["version"], lines=[
        f"{i}) {text}" for i, text in enumerate(lines, 1)])).json()


def quick(c, s):
    return c.post(f"/api/session/{s['session_code']}/approve",
                  json=dict(version=s["version"], card="NONE", quick=True))


def analysis(c):
    return c.get("/api/stats").json()["analysis"]


def test_one_right_five_unsupported_gets_no_100(client):
    s = paper(client, "P01", [RIGHT, *UNSUPPORTED])
    score = s["score"]
    assert score["points"] is None and score["partial"]
    assert (score["total"], score["correct"], score["excluded"]) == (6, 1, 5)
    r = quick(client, s)
    assert r.status_code == 400 and "6 sorudan 5" in r.json()["detail"]


def test_partial_paper_stays_out_of_class_average(client):
    full = paper(client, "P01", [RIGHT, WRONG])
    assert full["score"]["points"] == 50 and not full["score"]["partial"]
    assert quick(client, full).is_success
    part = paper(client, "P02", [RIGHT, *UNSUPPORTED])
    # Ayrıntılı yol açık kalır, ama puan ortalamaya girmez.
    s = store.set_rationale("P02", part["version"], "explained_correctly")
    assert store.approve("P02", s["version"], "NONE")["approved_version"] == s["version"]
    a = analysis(client)
    assert (a["average"], a["graded"], a["review"]) == (50, 1, 1)


def test_teacher_fix_restores_score(client):
    s = paper(client, "P01", [RIGHT, RIGHT, "1/2 + 1/4 ="])
    assert s["score"]["points"] is None and s["score"]["partial"]
    fixed = client.put("/api/session/P01/lines", json=dict(version=s["version"], lines=[
        f"1) {RIGHT}", f"2) {RIGHT}", "3) 1/2 + 1/4 = 3/4"])).json()
    assert fixed["score"]["points"] == 100 and not fixed["score"]["partial"]
    assert quick(client, fixed).is_success


def test_all_unsupported_is_not_partial(client):
    s = paper(client, "P01", UNSUPPORTED[:2])
    assert s["score"]["points"] is None and not s["score"]["partial"]
    assert quick(client, s).json()["detail"].startswith("Puanlanabilir soru yok")


def test_ai_points_follow_same_rule():
    lines = [f"1) {RIGHT}", f"2) {UNSUPPORTED[0]}"]
    key = second_opinion.remember(lines, ["DOGRU_100", "BELIRSIZ"], [])
    items = [{"diagnosis": {"pattern": "DOGRU"}}, {"diagnosis": {"pattern": "BELIRSIZ"}}]
    assert second_opinion.compare(key, lines, {}, items)["points"] is None
    key = second_opinion.remember(lines, ["DOGRU_100", "K1_0"], [])
    items[1] = {"diagnosis": {"pattern": "K1"}}
    assert second_opinion.compare(key, lines, {}, items)["points"] == 50
