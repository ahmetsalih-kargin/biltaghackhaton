"""Toplu soru (bir kâğıtta birden fazla işlem) testleri (yazan: Ahmet; Rabia'nın dosyalarına dokunulmadı).

İlke: tek soruda davranış birebir aynı kalır; birden fazla soruda her soru kendi işlemine göre
ayrı teşhis edilir; bölmeden emin olunamazsa bölünmez; eşitlikte karar uydurulmaz.
"""
import pytest
from fastapi.testclient import TestClient

from app import cards_data, engine_bridge as eb, main, session_store

Q = cards_data.QUESTIONS
H = {"X-KK-Client": "1"}


def paper(question, lines):
    return eb.diagnose_paper(question, lines, Q)


# ---------- Bölme kuralı ----------

@pytest.mark.parametrize("question,lines", [
    ("3/4 + 1/2", ["3/4 + 1/2 = 4/6"]),
    ("5/6 + 1/3", ["5/6 + 1/3", "= 5/6 + 2/6", "= 7/6"]),
    ("1/2 + 1/4", ["1/2 + 1/4 = 2/4 + 1/4", "= 3/4"]),
    ("3/4 + 1/2", ["3/4 + 1/2 = 3/4 + 2/4", "3/4 + 2/4 = 5/4"]),   # ara adım toplama ile yeni satırda
    ("1/2 + 1/4", ["1/2 + 1/4 =", "2/4 + 1/4 = 3/4"]),             # ilk satır sonuçsuz bitiyor
    ("3/4 + 1/2", ["2/5 + 1/5 = 3/5", "1/2 + 1/4 = 2/4"]),         # ilk satır bilinen soru değil
    ("3/4 + 1/2", ["3/4 + 1/2 =", "1/2 + 1/4 = 2/4"]),             # önceki soru bitmedi: bölme yok
])
def test_single_or_unsure_is_not_split(question, lines):
    diagnosis, items = paper(question, lines)
    assert items == []
    assert diagnosis == eb.diagnose(question, lines)  # eski tek soru yolu birebir


def test_two_problems_each_diagnosed_on_its_own():
    diagnosis, items = paper("3/4 + 1/2", ["3/4 + 1/2 = 4/6", "1/2 + 1/4 = 3/4"])
    assert [(i["question_expr"], i["diagnosis"]["pattern"]) for i in items] == [("3/4 + 1/2", "K1"), ("1/2 + 1/4", "DOGRU")]
    assert diagnosis["pattern"] == "K1"


def test_selected_question_does_not_matter_for_multi():
    a, _ = paper("3/4 + 1/2", ["1/3 + 1/6 = 2/9", "5/6 + 1/3 = 6/9"])
    b, _ = paper("1/2 + 1/4", ["1/3 + 1/6 = 2/9", "5/6 + 1/3 = 6/9"])
    assert a == b and a["pattern"] == "K1"


def test_reversed_order_and_multiline_chains():
    lines = ["1/4 + 1/2 = 2/6", "5/6 + 1/3", "= 5/6 + 2/6", "= 7/6 = 1/6", "1/3 + 1/6 = 2/6 + 1/6 = 3/6"]
    diagnosis, items = paper("3/4 + 1/2", lines)
    assert [i["diagnosis"]["pattern"] for i in items] == ["K1", "K3", "DOGRU"]
    assert items[1]["lines"] == ["5/6 + 1/3", "= 5/6 + 2/6", "= 7/6 = 1/6"]
    assert diagnosis["pattern"] == "BELIRSIZ"  # K1 ve K3 eşit: karar uydurulmaz


# ---------- Genel öneri ----------

def test_majority_pattern_suggested():
    d, items = paper("3/4 + 1/2", ["3/4 + 1/2 = 4/6", "1/3 + 1/6 = 2/9", "1/2 + 1/4 = 2/4 + 1/4 = 3/4"])
    assert len(items) == 3 and d["pattern"] == "K1" and "3 sorudan 2" in d["reason"]


def test_tie_is_belirsiz():
    d, _ = paper("3/4 + 1/2", ["3/4 + 1/2 = 4/6", "1/2 + 1/4 = 2/4"])
    assert d["pattern"] == "BELIRSIZ" and "eşit" in d["reason"]


def test_all_correct():
    d, _ = paper("3/4 + 1/2", ["1/2 + 1/4 = 3/4", "1/3 + 1/6 = 2/6 + 1/6 = 3/6"])
    assert d["pattern"] == "DOGRU"


def test_some_unclear_without_errors_is_belirsiz():
    d, _ = paper("3/4 + 1/2", ["1/2 + 1/4 = 3/4", "3/4 + 1/2 = 9/7"])
    assert d["pattern"] == "BELIRSIZ"


# ---------- API: oturum, kilit, yaprak ----------

@pytest.fixture
def client():
    session_store.reset_all()
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as c:
        yield c
    session_store.reset_all()


def test_api_multi_flow_lock_and_sheet(client):
    s = client.post("/api/session", json={"session_code": "M01", "question_expr": "3/4 + 1/2"}, headers=H).json()
    lines = ["3/4 + 1/2 = 4/6", "1/3 + 1/6 = 2/9", "1/2 + 1/4 = 3/4"]
    s = client.put("/api/session/M01/lines", json={"lines": lines, "version": s["version"]}, headers=H).json()
    assert len(s["items"]) == 3 and s["diagnosis"]["pattern"] == "K1"
    assert s["teacher_question"]  # genel örüntüye göre öğretmen sorusu
    v = s["version"]
    v = client.post("/api/session/M01/rationale", json={"version": v, "outcome": "confirmed_misconception"},
                    headers=H).json()["version"]
    assert client.post("/api/session/M01/approve", json={"version": v, "card": "K1"}, headers=H).status_code == 200
    p = client.get("/api/session/M01/print", params={"version": v}).json()
    assert [i["pattern"] for i in p["teacher"]["items"]] == ["K1", "K1", "DOGRU"]
    assert p["teacher"]["approved_lines"] == lines
    # Satır değişince kilit aynen çalışır
    s = client.put("/api/session/M01/lines", json={"lines": lines[:2], "version": v}, headers=H).json()
    assert s["approved_version"] is None and len(s["items"]) == 2
    assert client.get("/api/session/M01/print", params={"version": v}).status_code == 409


def test_api_single_question_unchanged(client):
    s = client.post("/api/session", json={"session_code": "M02", "question_expr": "1/2 + 1/4"}, headers=H).json()
    s = client.put("/api/session/M02/lines", json={"lines": ["1/2 + 1/4 = 2/4"], "version": s["version"]},
                   headers=H).json()
    assert s["items"] == [] and s["diagnosis"]["pattern"] == "K2"
    v = s["version"]
    v = client.post("/api/session/M02/rationale", json={"version": v, "outcome": "confirmed_misconception"},
                    headers=H).json()["version"]
    client.post("/api/session/M02/approve", json={"version": v, "card": "K2"}, headers=H)
    p = client.get("/api/session/M02/print", params={"version": v}).json()
    assert p["teacher"]["items"] == [] and p["teacher"]["question_expr"] == "1/2 + 1/4"
