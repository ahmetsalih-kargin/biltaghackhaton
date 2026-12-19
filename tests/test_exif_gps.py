"""R13 server checks without private images, browser or Gemini credentials."""
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app import main, vlm_reader
from eval.exif_audit import tag


# Minimal TIFF with an empty IFD. Full GPS/EXIF control runs in eval.exif_audit.
EXIF = b"Exif\0\0MM\0*\0\0\0\x08" + bytes(6)
PNG = (Path(__file__).resolve().parents[1] / "static/brand/app-180.png").read_bytes()
JPEG_HEADER = b"\xff\xd8\xff\xd9"


@pytest.mark.parametrize("mime,source", [("image/jpeg", JPEG_HEADER), ("image/png", PNG)])
def test_metadata_rejected_before_reader(monkeypatch, mime, source):
    reader = Mock(side_effect=AssertionError("Unexpected reader call"))
    monkeypatch.setattr(vlm_reader, "read_lines", reader)
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as client:
        result = client.post("/api/read", content=tag(source, EXIF),
                             headers={"X-KK-Client": "1", "Content-Type": mime})
    assert result.status_code == 400
    assert "Konum" in result.json()["detail"]
    reader.assert_not_called()


def test_clean_png_reaches_reader(monkeypatch):
    reader = Mock(return_value=vlm_reader.VlmOutcome("unreadable", None, "offline", 0))
    monkeypatch.setattr(vlm_reader, "read_lines", reader)
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as client:
        result = client.post("/api/read", content=PNG,
                             headers={"X-KK-Client": "1", "Content-Type": "image/png"})
    assert result.status_code == 200
    reader.assert_called_once_with(PNG, "image/png")
