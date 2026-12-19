"""Öğretmen ekranı, oturum ömrü ve yerel API için regresyon testleri."""
import asyncio

import httpx
import pytest

from app import exercise_gen, main, session_store as store, timing, vlm_reader


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    for name in ("_sessions", "_decisions", "_versions"):
        monkeypatch.setattr(store, name, {})
    monkeypatch.setattr(vlm_reader, "is_configured", lambda: False)


def approved():
    store.start("R08", "1/2 + 1/4")
    version = store.set_lines("R08", ["1/4 + 1/4 = 2/4"], "manual")["version"]
    store.set_rationale("R08", version, "confirmed_misconception")
    store.approve("R08", version, "K2")
    return version


def request(method, path, **kwargs):
    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=main.app), base_url="http://localhost",
            headers={"X-KK-Client": "1"},
        ) as client:
            return await client.request(method, path, **kwargs)
    return asyncio.run(run())


def test_same_code_never_revives_old_print_link():
    old = approved()
    store.reset_all()
    new = approved()
    assert new > old
    path = "/api/session/R08/print?version="
    assert request("GET", path + str(old)).status_code == 409
    assert request("GET", path + str(new)).status_code == 200


def test_late_edit_and_close_preserve_current_work():
    v = approved()
    store.set_lines("R08", ["2/4 + 1/4 = 3/4"], "manual", v)
    with pytest.raises(store.Conflict):
        store.set_lines("R08", ["1/4"], "photo", v)
    assert request("DELETE", f"/api/session/R08?version={v}").status_code == 409
    assert store.get("R08")["diagnosis"]["pattern"] == "DOGRU"


def test_idle_cleanup_preserves_counts():
    approved()
    store._sessions["R08"].last_seen -= store.IDLE_SECONDS + 1
    store.start("R09", "1/2 + 1/4")
    store.expire_idle()
    assert list(store._sessions) == ["R09"]
    assert store.stats()["personal_sheets"] == 1


def test_offline_proposals_through_http():
    v = approved()
    response = request("POST", "/api/session/R08/exercises", json={"version": v})
    assert response.status_code == 200
    assert response.json()["valid_count"] == 3
    assert response.json()["source"] == "offline"
    store.set_rationale("R08", v, "explained_correctly")
    assert request("GET", f"/api/session/R08/print?version={v}").status_code == 409


def test_late_proposal_for_previous_card():
    v = approved()
    with pytest.raises(store.Conflict):
        store.store_proposals("R08", v, [], expected_card="K1")


def test_long_line_is_not_silently_truncated():
    v = approved()
    response = request("PUT", "/api/session/R08/lines", json={"lines": ["3" * 81], "version": v})
    assert response.status_code == 422
    assert "3" * 81 not in response.text
    assert store.get("R08")["version"] == v


@pytest.mark.parametrize("value", [True, 1.5, "1"])
def test_no_rounding_or_coercion_of_proposed_exercise(value):
    assert not exercise_gen._check(dict(a=value, b=2, c=1, d=4), "K2")["valid"]


@pytest.mark.parametrize("data,status", [
    (b"not an image", 415), (b"\xff\xd8\xffExif\x00\x00", 400),
    (b"x" * (2 * 1024 * 1024 + 1), 413),
])
def test_invalid_upload_stops_before_cloud(monkeypatch, data, status):
    monkeypatch.setattr(vlm_reader, "read_lines", lambda *_: pytest.fail("Bulut çağrısı"))
    resp = request("POST", "/api/read", headers={"Content-Type": "image/jpeg"}, content=data)
    assert resp.status_code == status


def test_timing_summary_keeps_latest_measurement(tmp_path, monkeypatch):
    monkeypatch.setattr(timing, "CSV_PATH", tmp_path / "timing.csv")
    for channel, ms in [("photo", 6000), ("manual", 3000), ("photo", 4000)]:
        timing.record(dict(paper_id="P01", session_code="R08", channel=channel, total_ms=ms))
    result = timing.summary()
    assert result["rows_total"] == 3
    assert result["paired_papers"] == 1
    assert result["median_photo_minus_manual_s"] == 1
