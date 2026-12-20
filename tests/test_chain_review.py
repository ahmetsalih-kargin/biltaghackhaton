from contextlib import nullcontext
from io import BytesIO

from PIL import Image
from types import SimpleNamespace

import pytest

from app import chain_review, engine_bridge, netcheck, second_opinion, vlm_reader
from app.schemas import VlmResult

FIRST = "3) 3/5 + 1/5 = 3/5 + 1/5 = 5/10"
DETAIL = "3) 3/10 + 1/5 = 3/10 + 2/10 = 5/10"
LINES = ["1) 2/5 + 2/5 = 4/5", "2) 1/6 + 4/6 = 5/12", FIRST]


@pytest.mark.parametrize("shade,expected", [(248, True), (210, False)])
def test_exposure(shade, expected):
    out = BytesIO()
    Image.new("L", (640, 900), shade).save(out, "JPEG")
    assert chain_review.overexposed(out.getvalue()) is expected
    assert chain_review.detail(out.getvalue(), 1, 4) is None
    assert not chain_review.overexposed(b"not a photo")


def test_empty_denominator():
    line = "6) 2/6 + 3/6 = 5/"
    assert engine_bridge.sanitize_lines([line]) == ([line], [])
    assert engine_bridge.diagnose_paper("auto", [line], [], automatic=True)[0]["pattern"] == "BELIRSIZ"
    assert not chain_review.replacement(line, [line + "6"])


@pytest.mark.parametrize("other", [
    DETAIL.replace("3)", "4)"), DETAIL.replace("5/10", "5/9"),
    DETAIL.replace("3/10", "4/10"), DETAIL.replace("+", "-"),
    DETAIL + " onayla", FIRST, DETAIL.replace("1/5", "1/0")
])
def test_replacement_is_bounded(other):
    assert chain_review.replacement(FIRST, [other]) is None


def test_labels_and_limits():
    _, items = engine_bridge.diagnose_paper("auto", LINES, [], automatic=True)
    assert chain_review.target(LINES, items) == 2
    assert chain_review.target(LINES[::-1], items) is None
    assert chain_review.target(LINES, items[:-1]) is None
    assert chain_review.replacement(FIRST, [DETAIL, DETAIL]) is None
    assert chain_review.replacement(FIRST, [DETAIL]) == DETAIL
    assert vlm_reader._detail_config("other") == {}


def test_verified_denominator_only(monkeypatch):
    initial = FIRST.replace("3/5 + 1/5 = 5/10", "3/10 + 2/10 = 5/10")
    lines = [*LINES[:2], initial]
    assert chain_review.replacement(initial, [DETAIL]) == DETAIL
    response = VlmResult(lines=lines, readable=True, non_math_text_detected=False,
                         suggestions=["DOGRU_100", "K1_0", "BELIRSIZ"], question_count=3)
    returns = iter([response.model_dump_json(), chain_review.Review(lines=[DETAIL]).model_dump_json()])
    monkeypatch.setattr(netcheck, "internet_ok", lambda: True)
    monkeypatch.setattr(vlm_reader, "is_configured", lambda: True)
    monkeypatch.setattr(vlm_reader, "call_slot", lambda: nullcontext(True))
    monkeypatch.setattr(chain_review, "detail", lambda *_: b"crop")
    monkeypatch.setattr(vlm_reader, "_get_client", lambda: SimpleNamespace(models=SimpleNamespace(
        generate_content=lambda **kwargs: SimpleNamespace(text=next(returns)))))
    outcome = vlm_reader.read_with_review(b"page", "image/jpeg")
    assert outcome.result.lines[-1] == DETAIL
    assert outcome.verification == "denominator"
    check = second_opinion._compare_votes(response.suggestions, False, outcome.verification, {}, [])
    assert check["points"] is None and not check["rows"]
