import logging
from hashlib import sha256
import pytest
from eval.artifact_scan import LogAudit, snapshot, signature


@pytest.mark.parametrize("header,kind", [
    (b"\xff\xd8\xffx", "JPEG"), (b"\x89PNGxyz", "PNG"),
    (b"\x00\x00\x00\x18ftypheic", "HEIF"), (b"\0\0\0\0ftypmp42","other_ftyp"),
    (b"not a jpeg",None),
])
def test_signatures(header,kind):
    assert signature(header)==kind


def test_hidden_copy_and_existing_logo(tmp_path):
    (tmp_path/"logo.bin").write_bytes(b"\x89PNGdemo")
    data=b"\xff\xd8\xffr12"
    refs={sha256(data).hexdigest()}
    baseline,counts=snapshot(tmp_path,{},refs)
    assert counts["PNG"]==1 and counts["matches"]==0
    (tmp_path/"cache.tmp").write_bytes(data)
    _,counts=snapshot(tmp_path,baseline,refs)
    assert counts["matches"]==counts["changed_matches"]==counts["changed_media"]==1


def test_uvicorn_url_and_file_paths():
    guard=LogAudit(["R12DenemeKisi"])
    def emit(msg):
        guard.handle(logging.LogRecord("uvicorn.error",20,"",1,msg,(),None))
    emit("Uvicorn running on http://127.0.0.1:8018 (Press CTRL+C to quit)")
    assert guard.counts["filename"]==0
    emit(r"C:\Temp\cache.tmp")
    emit("R12DenemeKisi deneme.jpeg")
    assert guard.counts["filename"]==2 and guard.counts["content"]==1


def test_reject_unexpected_log_fields():
    guard=LogAudit([])
    guard.setFormatter(logging.Formatter(logging.BASIC_FORMAT))
    msg="lines session=P02 version=1 lines=1 pattern=K1"
    for line in [msg, msg+" isim=Deneme"]:
        guard.handle(logging.LogRecord("kagitkopru",20,"",1,line,(),None))
    assert guard.counts["unexpected_fields"]==1
