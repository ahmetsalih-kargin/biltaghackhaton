import pytest
from fastapi.testclient import TestClient

from app import main, session_store as store

RIGHT = "1/4 + 2/4 = 3/4"
ERRORS = ["3/4 + 1/2 = 4/6", "1/2 + 1/4 = 2/4", "3/4 + 1/2 = 1/4"]
BLANK = "1/2 + 1/4 ="


@pytest.fixture
def client():
    store.reset_all()
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000),
                    headers={"X-KK-Client": "1"}) as c:
        yield c
    store.reset_all()


def paper(c, code, lines):
    s = c.post("/api/session", json=dict(session_code=code, question_expr="3/4 + 1/2")).json()
    return c.put(f"/api/session/{code}/lines", json=dict(version=s["version"], lines=[
        f"{i}) {text}" for i, text in enumerate(lines, 1)])).json()


def quick(c, s, card="NONE"):
    return c.post("/api/session/"+s["session_code"]+"/approve",
                  json=dict(version=s["version"], card=card, quick=True))


@pytest.mark.parametrize("lines,expected", [
    ([RIGHT],100), (ERRORS,0), ([RIGHT, RIGHT, ERRORS[0]],67),
    ([RIGHT]*8 + ERRORS[:2],80), ([RIGHT]*8 + ERRORS[:2] + [BLANK]*2,None), ([RIGHT]*20,100),
    ([BLANK],None), (["2/4 - 1/4 = 1/4"],None), (["1/3 + 1/4 = 2/7"],None),
    (["1/2 + 1/4 = 1/0"],None),
])
def test_score(client,lines,expected):
    s = paper(client,"R01",lines)
    assert s["score"]["points"] == expected
    assert quick(client,s).status_code == (400 if expected is None else 200)


def test_approved_only_and_edit(client):
    a = paper(client,"R01",[RIGHT,*ERRORS])
    b = paper(client,"R02",[RIGHT])
    def stats():
        return client.get("/api/stats").json()["analysis"]
    assert stats()["average"] is None
    assert quick(client,a,"K1").status_code == 400
    approved = quick(client,a).json()
    assert not approved["printable"] and approved["rationale_outcome"] is None
    assert quick(client,a).status_code == 400
    assert stats()["average"] == 25
    assert quick(client,b).is_success
    assert stats() == dict(average=62.5,graded=2,correct=2,wrong=3,excluded=0,review=0,
                           patterns={"K1":1,"K2":1,"K3":1})
    store.set_lines("R01",[RIGHT],"manual",a["version"])
    assert quick(client,a).status_code == 409
    assert stats()["average"] == 100


def test_reopen_detailed(client):
    a = paper(client,"R01",ERRORS[:1])
    assert quick(client,a).is_success
    b = store.set_rationale("R01",a["version"],"confirmed_misconception")
    assert store.stats()["analysis"]["graded"] == 0
    assert store.approve("R01",b["version"],"K1")["printable"]


def test_mismatch(client):
    store.start("R01","3/4 + 1/2")
    a = store.set_lines("R01",["1/2 + 1/4 = 3/4"],"manual")
    assert a["score"]["mismatch"] and not quick(client,a).is_success
