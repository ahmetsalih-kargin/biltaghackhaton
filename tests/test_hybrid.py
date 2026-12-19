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
    if points == 100:
        assert s["score"]["points"] is s["comparison"]["points"] is None
        assert s["score"]["pending_review"] and approve(client,s).status_code == 400
        assert approve(client,s,True).json()["score"]["points"] == 100
        return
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
    assert edited["score"]["pending_review"] and not approve(client,edited).is_success


def test_changed_transcript(client,monkeypatch):
    s,_ = run(client,monkeypatch,["1/3 + 1/6 = 2/9"],["K1_0"],["1/4 + 2/4 = 3/4"])
    assert s["comparison"]["status"] == "unavailable"


@pytest.mark.parametrize("text",["4/6","1/2 + 1/4 =","2/3 - 1/3 = 1/3","1/2 + 1/4 = 3/0"])
def test_missing_question_or_invalid(client,monkeypatch,text):
    s,_ = run(client,monkeypatch,[text],["DOGRU_100"])
    assert s["score"]["points"] is None
    assert not approve(client,s,True).is_success


@pytest.mark.parametrize("lines", [
    ["5/6 + 1/3 =", "5/6 + 2/6 = 7/6"],
    ["3/4 + 1/2 = 5/4 = 1 1/4"],
])
@pytest.mark.parametrize("status", ["match", "different", "uncertain", "unavailable"])
def test_misread_full_score(client, monkeypatch, lines, status):
    from contextlib import nullcontext
    from types import SimpleNamespace
    from app import netcheck
    from app.schemas import Transcript

    calls = []

    def generate(**kw):
        calls.append(kw["contents"][1])
        if len(calls) == 1:
            result = VlmResult(lines=lines, readable=True, non_math_text_detected=False,
                               suggestions=["DOGRU_100"])
        elif status == "unavailable":
            raise TimeoutError()
        else:
            result = Transcript(lines=lines if status == "match" else ["3/4 + 1/2 = 5/4 = 1/4"],
                                readable=status != "uncertain", non_math_text_detected=False)
        return SimpleNamespace(text=result.model_dump_json())

    monkeypatch.setattr(netcheck, "internet_ok", lambda: True)
    monkeypatch.setattr(vlm_reader, "is_configured", lambda: True)
    monkeypatch.setattr(vlm_reader, "call_slot", lambda: nullcontext(True))
    monkeypatch.setattr(vlm_reader, "_get_client", lambda: SimpleNamespace(
        models=SimpleNamespace(generate_content=generate)))
    read = client.post("/api/read", content=bytes.fromhex("ffd8ffd9"),
                       headers={"Content-Type": "image/jpeg"}).json()
    assert calls == [vlm_reader.PROMPT, vlm_reader.VERIFY_PROMPT]
    s = client.post("/api/session", json=dict(session_code="H01", question_expr="auto")).json()
    s = client.put(path+"/lines", json=dict(version=s["version"], input_channel="photo",
                   lines=read["lines"], reading_id=read["reading_id"])).json()
    assert s["comparison"]["verification"] == status
    assert s["score"]["pending_review"] and s["score"]["points"] is None
    assert s["comparison"]["rows"][0]["points"] is None
    for quick in (True, False):
        assert client.post(path+"/approve", json=dict(
            version=s["version"], card="NONE", quick=quick)).status_code == 400
    assert not s["printable"]
    assert client.get("/api/stats").json()["analysis"]["graded"] == 0


@pytest.mark.parametrize("votes", [["K3_0"], ["YANLIS_0"], []])
def test_sign_recheck_requires_confirmation_even_if_scores_agree(client, monkeypatch, votes):
    result = VlmResult(lines=["5/6 + 1/3 = 7/6 = 1/6"], suggestions=votes,
                       readable=True, non_math_text_detected=False)
    monkeypatch.setattr(vlm_reader, "read_lines", lambda *_: vlm_reader.VlmOutcome("ok", result, "fake", 1))
    read = client.post("/api/read?sign_check=true", content=bytes.fromhex("ffd8ffd9"),
                       headers={"Content-Type": "image/jpeg"}).json()
    s = client.post("/api/session", json=dict(session_code="H01", question_expr="auto")).json()
    s = client.put(path+"/lines", json=dict(version=s["version"], input_channel="photo",
                   lines=read["lines"], reading_id=read["reading_id"])).json()
    assert s["comparison"]["verification"] == "symbol"
    assert s["diagnosis"]["pattern"] == "K3" and s["score"]["points"] == 0
    assert approve(client, s).status_code == 400
    assert client.get("/api/stats").json()["analysis"]["graded"] == 0
    assert approve(client, s, True).is_success


@pytest.mark.parametrize("second,expected", [
    ("5/6 + 1/3 = 7/6 = 1 1/6", "whole_added"),
    ("5/6 + 1/3 = 7/6 = 1/6", "whole_match"),
    ("5/6 + 1/3 = 7/6 = 11/6", "whole_uncertain"),
    ("5/6 + 1/3 = 7/6 = 1 2/6", "whole_uncertain"),
    ("5/6 + 1/3 = 7/6 = 1 + 1/6", "whole_uncertain"),
    ("4/6 + 1/3 = 7/6 = 1 1/6", "whole_uncertain"),
    ("", "whole_uncertain"),
    (None, "whole_uncertain"),
])
def test_whole_number_review(client, monkeypatch, second, expected):
    from contextlib import nullcontext
    from types import SimpleNamespace
    first = "5/6 + 1/3 = 7/6 = 1/6"
    result = VlmResult(lines=[first], suggestions=["K3_0"], readable=True, non_math_text_detected=False)
    monkeypatch.setattr(vlm_reader, "read_lines", lambda *_: vlm_reader.VlmOutcome("ok", result, "fake", 1))
    monkeypatch.setattr(vlm_reader, "call_slot", lambda: nullcontext(True))

    def generate(**kwargs):
        assert kwargs["contents"][1] == vlm_reader.WHOLE_PROMPT
        if second is None:
            raise TimeoutError()
        check = VlmResult(lines=[second], readable=bool(second), non_math_text_detected=False)
        return SimpleNamespace(text=check.model_dump_json())

    monkeypatch.setattr(vlm_reader, "_get_client", lambda: SimpleNamespace(
        models=SimpleNamespace(generate_content=generate)))
    read = client.post("/api/read", content=bytes.fromhex("ffd8ffd9"),
                       headers={"Content-Type": "image/jpeg"}).json()
    assert read["lines"] == [second if expected == "whole_added" else first]
    s = client.post("/api/session", json=dict(session_code="H01", question_expr="auto")).json()
    s = client.put(path+"/lines", json=dict(version=s["version"], input_channel="photo",
                   lines=read["lines"], reading_id=read["reading_id"])).json()
    assert s["comparison"]["verification"] == expected
    if expected == "whole_added":
        assert s["score"]["points"] is None and s["score"]["pending_review"]
    if expected != "whole_match":
        assert s["comparison"]["rows"] == []
        assert approve(client, s).status_code == 400
    assert approve(client, s, True).json()["score"]["points"] == (100 if expected == "whole_added" else 0)
