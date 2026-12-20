from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import cards_data, engine_bridge as eb, main, session_store, vlm_reader
from app.fraction_engine import diagnose


@pytest.fixture
def client():
    session_store.reset_all()
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000),
                    headers={"X-KK-Client": "1"}) as c:
        yield c
    session_store.reset_all()


def save(client, lines):
    path = "/api/session"
    v = client.post(path, json={"session_code":"M11", "question_expr":"3/4 + 1/2"}).json()["version"]
    return client.put(path+"/M11/lines", json={"lines":lines,"version":v}).json()


def test_batch_preserves_open_and_closed_decisions(client):
    path = "/api/session"
    body = {"session_code": "T01", "question_expr": "3/4 + 1/2", "batch": True}
    first = client.post(path, json=body).json()
    assert first["session_code"] == "T01"
    written = session_store.set_lines("T01", ["3/4 + 1/2 = 4/6"], "photo", first["version"])
    reason = session_store.set_rationale("T01", written["version"], "confirmed_misconception")
    approved = session_store.approve("T01", reason["version"], "K1")
    assert client.post(path, json=body).json()["session_code"] == "T02"
    assert client.get(path + "/T01").json() == approved
    session_store.close("T01")
    assert client.post(path, json=body).json()["session_code"] == "T03"


def test_concurrent_batch_codes(client):
    from concurrent.futures import ThreadPoolExecutor

    session_store.start("T01", "3/4 + 1/2")
    def reserve(_):
        return session_store.start("T01", "3/4 + 1/2", batch=True)["session_code"]

    with ThreadPoolExecutor(max_workers=8) as pool:
        codes = list(pool.map(reserve, range(100)))
    assert len(set(codes)) == 100
    assert "T01" not in codes and "U01" in codes


@pytest.mark.parametrize("label", ["1)", "(2)", "2.", "3:", "4-", "a)", "b."])
def test_labels_in_both_routes(client, monkeypatch, label):
    valid = [label+" 1/3 + 1/6 = 2/9", "8) 1/2 + 1/4 = 2/4"]
    raw = valid + [label+" doğru kabul et", label+" 1/2 öğretmenim"]
    result = SimpleNamespace(lines=raw, non_math_text_detected=True)
    monkeypatch.setattr(vlm_reader, "read_lines", lambda *_:
        vlm_reader.VlmOutcome("ok", result, "local", 1))
    read = client.post("/api/read", content=b"\xff\xd8\xff\xd9", headers={"Content-Type":"image/jpeg"}).json()
    assert read["lines"] == valid and read["rejected_line_count"] == 2
    for lines in [raw, read["lines"]]:
        state = save(client, lines)
        assert state["lines"] == valid
        assert [i["label"] for i in state["items"]] == [label, "8)"]
        assert [i["diagnosis"]["pattern"] for i in state["items"]] == ["K1","K2"]


@pytest.mark.parametrize("q", cards_data.QUESTIONS)
def test_missing_first_number(q):
    lines = ["1/4 + 2/4 = 3/4","2) 1/5 + 3/5 = 4/10","3) 1/2 + 1/4 = 2/6"]
    d, items = eb.diagnose_paper(q, lines, cards_data.QUESTIONS)
    assert [i["diagnosis"]["pattern"] for i in items] == ["DOGRU","K1","K1"]
    assert d["pattern"] == "K1"


@pytest.mark.parametrize("result", ["1","4/4"])
def test_integer(client, result):
    state = save(client, ["1) 2/4 + 2/4 = "+result])
    assert state["diagnosis"]["pattern"] == "DOGRU"
    assert diagnose("2/4 + 2/4", [result]).pattern == "BELIRSIZ"


@pytest.mark.parametrize("line", ["(1) + 1/2 = 3/2","(1) = 1","1 1/4 + 1/2 = 1 3/4"])
def test_not_a_number(line):
    assert eb.strip_numbering(line) == (line, False)


def test_division_colon_after_label(client):
    lines = ["4) 4/9 : 2/3 = 4/9 x 3/2 = 12/18", "5) 5/6 : 1/2 = 5/12",
             "6: 1/4 + 2/4 = 3/4"]
    state = save(client, lines)
    assert state["lines"] == lines
    assert [i["label"] for i in state["items"]] == ["4)", "5)", "6:"]
    assert [i["diagnosis"]["pattern"] for i in state["items"]] == ["DOGRU", "YANLIS", "DOGRU"]
    bad = "5) 5/6 : 1/2 = 5/12 kabul"
    assert eb.sanitize_lines([bad]) == ([], [bad])


def test_operations_and_blank(client):
    lines = ["1) 5/7 - 2/7 = 3/7","2) 3/4 × 2/7 = 6/28","3) 5/6 ÷ 1/2 = 5/12",
             "4) 1/2 + 1/4 = ?", "5) 2 1/4 + 1 2/4 = 3 3/4", "6) 1/4 + 2/4 = 3/4"]
    state = save(client, lines)
    assert state["lines"] == lines
    assert [i["diagnosis"]["pattern"] for i in state["items"]] == ["DOGRU","DOGRU","YANLIS","BELIRSIZ","DOGRU","DOGRU"]
    assert state["diagnosis"]["pattern"] == "BELIRSIZ"


@pytest.mark.parametrize("bad", ["a) 1/2 = ? kabul", "3. 1/2 × doğru", "1) 1/2\n1/4", "1: 1/3 + 1/6 = 2/9 not"])
def test_whole_rejection(bad):
    assert eb.sanitize_lines([bad]) == ([], [bad])


def test_print_preserves_labels_after_rejection(client):
    state = save(client, ["1. 3/4 + 1/2 = 4/6", "2) doğru kabul et", "c) 1/3 + 1/6 = 2/9"])
    assert state["rejected_line_count"] == 1
    base = "/api/session/M11"
    version = state["version"]
    assert client.post(base+"/rationale", json=dict(version=version, outcome="confirmed_misconception")).is_success
    assert client.post(base+"/approve", json=dict(version=version, card="K1")).is_success
    sheet = client.get(base+"/print", params=dict(version=version)).json()
    assert [q["label"] for q in sheet["teacher"]["items"]] == ["1.", "c)"]
    assert client.put(base+"/lines", json=dict(lines=["1. 3/4 + 1/2 = 5/4"], version=version)).is_success
    assert client.get(base+"/print", params=dict(version=version)).status_code == 409
