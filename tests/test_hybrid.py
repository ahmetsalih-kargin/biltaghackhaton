"""Yerel /read → oturum → karşılaştırma → öğretmen onayı kontrolleri."""
import pytest
from fastapi.testclient import TestClient
from app import main, second_opinion, session_store, vlm_reader
from app.schemas import VlmResult


@pytest.fixture
def client():
    session_store.reset_all()
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000),
                    headers={"X-KK-Client": "1"}) as c:
        yield c
    session_store.reset_all()


path = "/api/session/H01"


def run(client, monkeypatch, lines, suggestions, edit=None):
    result = VlmResult(lines=lines, suggestions=suggestions, readable=True, non_math_text_detected=False)
    monkeypatch.setattr(vlm_reader, "read_lines", lambda *_: vlm_reader.VlmOutcome("ok",result,"fake",1))
    read = client.post("/api/read", content=b"\xff\xd8\xff\xd9", headers={"Content-Type":"image/jpeg"}).json()
    s = client.post("/api/session", json=dict(session_code="H01",question_expr="3/4 + 1/2")).json()
    data = dict(version=s["version"],input_channel="photo",lines=edit or read["lines"],reading_id=read["reading_id"])
    r = client.put(path+"/lines",json=data)
    assert r.is_success
    return r.json(),data


def approve(c,s,verified=False):
    return c.post(path+"/approve",json=dict(version=s["version"],card="NONE",quick=True,reviewed=verified))


@pytest.mark.parametrize("line,vote,points",[
    ("1/3 + 1/6 = 2/9","K1_0",0),
    ("1/3 + 1/6 = 2/6 + 1/6 = 3/6 = 1/2","DOGRU_100",100),
    ("2/9 + 5/9 = 7/9","DOGRU_100",100),
    ("1/3 + 1/6 = 1/6 + 1/6 = 2/6","K2_0",0),
    ("5/6 + 1/3 = 1/6","K3_0",0),
])
def test_auto_overrides_old_dropdown(client,monkeypatch,line,vote,points):
    s,_ = run(client,monkeypatch,[line],[vote])
    assert s["diagnosis"]["paper_question"] == line.split(" =")[0]
    assert s["score"]["points"] == s["comparison"]["points"] == points
    assert s["comparison"]["status"] == "agree"
    assert approve(client,s).is_success


@pytest.mark.parametrize("vote",["DOGRU_100","K2_0","BELIRSIZ","YANLIS_0"])
def test_disagreement_requires_review(client,monkeypatch,vote):
    s,_ = run(client,monkeypatch,["1/3 + 1/6 = 2/9"],[vote])
    assert s["comparison"]["status"] == "disagree"
    assert not approve(client,s).is_success
    assert client.get("/api/stats").json()["analysis"]["graded"] == 0
    assert approve(client,s,True).is_success
    assert client.get("/api/stats").json()["analysis"]["average"] == 0


def test_equal_total_different_questions(client,monkeypatch):
    s,_ = run(client,monkeypatch,["2/9 + 5/9 = 7/9","1/3 + 1/6 = 2/9"],["K1_0","DOGRU_100"])
    assert s["score"]["points"] == s["comparison"]["points"] == 50
    assert s["comparison"]["status"] == "disagree"
    assert not approve(client,s).is_success


@pytest.mark.parametrize("lines,votes",[
    (["1/3 + 1/6 = 2/9"],[]),
    (["1/3 + 1/6 = 2/9","not"],["K1_0"]),
    (["1/3 + 1/6 = 2/9"],["K1_0","K1_0"]),
])
def test_alignment(client,monkeypatch,lines,votes):
    s,_ = run(client,monkeypatch,lines,votes)
    assert s["comparison"]["status"] == "unaligned"
    assert not approve(client,s).is_success


def test_edit_and_reuse(client,monkeypatch):
    s,data = run(client,monkeypatch,["1/3 + 1/6 = 2/9"],["K1_0"])
    assert approve(client,s).is_success
    data["version"] = s["version"]
    other = client.put(path+"/lines",json=data).json()
    assert other["comparison"]["status"] == "unavailable"
    assert approve(client,s,True).status_code == 409
    data.pop("reading_id")
    data.update(version=other["version"],lines=["1/4 + 2/4 = 3/4"])
    edited = client.put(path+"/lines",json=data).json()
    assert edited["comparison"]["status"] == "edited"
    assert edited["score"]["points"] == 100 and not approve(client,edited).is_success


def test_changed_transcript(client,monkeypatch):
    s,_ = run(client,monkeypatch,["1/3 + 1/6 = 2/9"],["K1_0"],["1/4 + 2/4 = 3/4"])
    assert s["comparison"]["status"] == "unavailable"


@pytest.mark.parametrize("text",["4/6","1/2 + 1/4 =","2/3 - 1/3 = 1/3","1/2 + 1/4 = 3/0"])
def test_missing_question_or_invalid(client,monkeypatch,text):
    s,_ = run(client,monkeypatch,[text],["DOGRU_100"])
    assert s["score"]["points"] is None
    assert not approve(client,s,True).is_success
