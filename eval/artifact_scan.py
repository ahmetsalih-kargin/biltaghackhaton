"""R12. Proje kökünde python -B -m eval.artifact_scan --browser

--browser: R11'in Chrome Canvas girdilerini yeniden üretir (Playwright gerekir).
Varsayılan: 30 kaynak JPEG. Gerçek HTTP, yerel Uvicorn, kayıtlı model yanıtı.
Dosyaların adları, içerikleri ve ham günlükler rapora alınmaz.
"""
import argparse
import asyncio
import csv
import hashlib
import json
import logging
import os
import re
import stat
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import httpx
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "eval"
EXCLUDE = {ROOT / ".git", ROOT / ".venv", E / "images"}


def signature(header):
    if header.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if header.startswith(b"\x89PNG"):
        return "PNG"
    if header[4:8] == b"ftyp":
        return "HEIF" if header[8:12] in (
            b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1"
        ) else "other_ftyp"
    return None


def inspect_file(entry):
    path, stamp = entry
    try:
        with path.open("rb") as f:
            kind = signature(f.read(12))
            digest = ""
            if kind and stamp[0] <= 2 * 1024 * 1024:
                f.seek(0)
                digest = hashlib.file_digest(f, "sha256").hexdigest()
        return path, (stamp, kind, digest)
    except OSError:
        return path, None


def snapshot(root, previous, references):
    """İlk taramada imza oku. Sonra yalnızca değişmeyen kayıtları yeniden kullan."""
    stats = Counter()
    files = {}
    pending = []
    stack = [root]
    while stack:
        folder = stack.pop()
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    path = Path(entry.path)
                    if path in EXCLUDE:
                        continue
                    try:
                        info = entry.stat(follow_symlinks=False)
                        flags = getattr(info, "st_file_attributes", 0)
                        if entry.is_symlink() or flags & (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE):
                            stats["skipped"] += 1
                        elif stat.S_ISDIR(info.st_mode):
                            stack.append(path)
                        elif stat.S_ISREG(info.st_mode):
                            stamp = (info.st_size, info.st_mtime_ns, info.st_ctime_ns)
                            if path in previous and previous[path][0] == stamp:
                                files[path] = previous[path]
                            else:
                                pending.append((path, stamp))
                    except OSError:
                        stats["skipped"] += 1
        except OSError:
            stats["skipped"] += 1
    with ThreadPoolExecutor(max_workers=6) as pool:
        for n in range(0, len(pending), 96):
            for path, result in pool.map(inspect_file, pending[n:n+96]):
                if result is None:
                    stats["skipped"] += 1
                else:
                    files[path] = result
    stats["files"] = len(files)
    for path, (stamp, kind, digest) in files.items():
        if not kind:
            continue
        stats[kind] += 1
        if digest in references:
            stats["matches"] += 1
        if previous and (path not in previous or previous[path][0] != stamp):
            stats["changed_media"] += 1
            if digest in references:
                stats["changed_matches"] += 1
    return files, {k: stats[k] for k in ("files","skipped","JPEG","PNG","HEIF","other_ftyp",
                                        "matches","changed_media","changed_matches")}


class LogAudit(logging.Handler):
    def __init__(self, needles):
        super().__init__()
        self.counts = Counter(filename=0, content=0, encoded_image=0, secret=0,
                              unexpected_fields=0, error_level=0)
        self.needles = needles

    def emit(self, record):
        if not record.name.startswith(("uvicorn", "kagitkopru")):
            return
        msg = self.format(record)
        # Log seviyesini ve kaynağı içeren biçim önekini alan testine katma.
        body = record.getMessage()
        self.counts[record.name] += 1
        if record.levelno >= logging.ERROR:
            self.counts["error_level"] += 1
        if record.name == "kagitkopru" and not re.fullmatch(
            r"read status=\w+ bytes=\d+ lines=\d+ rejected=\d+ ms=\d+|"
            r"lines session=[A-Z][0-9]{2} version=\d+ lines=\d+ pattern=(?:K[123]|DOGRU|BELIRSIZ)", body
        ):
            self.counts["unexpected_fields"] += 1
        if record.name == "uvicorn.access" and not re.fullmatch(
            r'127\.0\.0\.1:\d+ - "(?:POST /api/(?:read|session)|PUT /api/session/P\d{2}/lines) HTTP/1\.1" 200(?: OK)?', body
        ):
            self.counts["unexpected_fields"] += 1
        if re.search(r"\.(?:jpe?g|png|heic|heif)\b|filename=|\b[A-Za-z]:[\\/]", msg, re.I):
            self.counts["filename"] += 1
        if any(needle in msg for needle in self.needles):
            self.counts["content"] += 1
        if re.search(r"data:image/|/9j/|iVBORw0KGgo|[A-Za-z0-9+/]{128,}", msg):
            self.counts["encoded_image"] += 1
        if re.search(r"(?i)pin\D{0,20}[0-9]{6}|AIza[\w-]{30,}|api[_-]?key=", msg):
            self.counts["secret"] += 1


def run(browser):
    if Path.cwd() != ROOT:
        raise RuntimeError("Proje kökünde çalıştırın.")
    started = datetime.now().astimezone().isoformat(timespec="seconds")
    refs = set()
    for line in (E/"manifest_sha256.txt").read_text().splitlines():
        h, name = line.split("  ")
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != h:
            raise ValueError("R10 özeti değişmiş.")
        if not name.endswith(".csv"):
            refs.add(h)
    rows = list(csv.DictReader((E/"ground_truth.csv").read_text("utf-8-sig").splitlines()))
    calls = {r["id"]: r for r in map(json.loads, (E/"r11_calls.jsonl").read_text("utf8").splitlines())
             if r["id"].startswith("P") and r["status"] in ("ok", "unreadable")}
    refs.update(c["sha256"] for c in calls.values())
    if len(rows) != 30 or len(calls) != 38:
        raise ValueError("R10 veya R11 kaydı eksik.")
    audit = LogAudit(["R12DenemeKisi", "R12DenemeDosya"] +
                     [r["margin_note"] for r in rows if r["margin_note"]] +
                     [json.loads(r["expected_lines"])[0] for r in rows if r["paper_id"] != "P28"])
    logging.basicConfig(level=logging.INFO, handlers=[audit], force=True)
    from app import main, vlm_reader
    from app.schemas import VlmResult
    if browser:
        from eval.run_30_benchmark import prepare
        data = asyncio.run(prepare(rows))
    else:
        data = {Path(r["photo_file"]).stem: (E/"images/test"/r["photo_file"]).read_bytes() for r in rows}
    selected = {Path(r["photo_file"]).stem: r for r in rows}
    replay = {}
    for key in selected:
        digest = hashlib.sha256(data[key]).hexdigest()
        if browser and digest != calls[key]["sha256"]:
            raise ValueError("R11 ağ girdisi değişmiş.")
        replay[digest] = calls[key]
    if len(replay) != 30:
        raise ValueError("Yinelenen girdi.")
    roots = {"project": ROOT, "temp": Path(tempfile.gettempdir())}
    cache = {label: {} for label in roots}
    snapshots = {}
    def scan(phase):
        snapshots[phase] = {}
        for label, root in roots.items():
            cache[label], measures = snapshot(root, cache[label], refs)
            snapshots[phase][label] = measures
            print(phase, label, measures, flush=True)

    scan("before")
    entered, release = threading.Event(), threading.Event()
    writing = False
    writes = Counter()
    def on_open(event, args):
        if writing and event == "open" and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC):
            writes["opens"] += 1
    sys.addaudithook(on_open)

    def replay_read(image, mime):
        record = replay[hashlib.sha256(image).hexdigest()]
        if record["id"] == "P15":
            entered.set()
            if not release.wait(120):
                raise TimeoutError("Tarama zaman aşımı")
        result = VlmResult(lines=record["raw_lines"], readable=record["status"]=="ok",
                           non_math_text_detected=record["non_math_text_detected"])
        return vlm_reader.VlmOutcome(record["status"], result, "R11-replay", 0)

    server = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=0,
                                            log_config=None, access_log=True, log_level="info"))
    thread = threading.Thread(target=server.run, daemon=True)
    counts = Counter()
    headers = {"X-KK-Client":"1", "Content-Type":"image/jpeg"}
    with patch.object(vlm_reader, "read_lines", replay_read):
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(.05)
            if not server.started:
                raise RuntimeError("Uvicorn başlamadı.")
            port = server.servers[0].sockets[0].getsockname()[1]
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=150) as client:
                writing = True
                for key, row in selected.items():
                    if key == "P15":
                        with ThreadPoolExecutor(max_workers=1) as pool:
                            upload = pool.submit(client.post,"/api/read",headers=headers,content=data[key])
                            try:
                                if not entered.wait(8):
                                    raise TimeoutError("Canlı yükleme doğrulanamadı.")
                                scan("during")
                            finally:
                                release.set()
                            response = upload.result()
                    else:
                        response = client.post("/api/read", headers=headers, content=data[key])
                    response.raise_for_status()
                    actual = response.json()
                    if actual["lines"] != calls[key]["lines"]:
                        raise ValueError("Beklenen okuma sonucu değişmiş.")
                    counts["uploads"] += 1
                    code = row["paper_id"]
                    h = {"X-KK-Client":"1"}
                    session = client.post("/api/session", headers=h, json=dict(
                        session_code=code,question_expr=row["question_expr"],photo_status=actual["status"]))
                    session.raise_for_status()
                    lines = list(actual["lines"])
                    if key == "P01":
                        lines.append("R12DenemeKisi R12DenemeDosya.jpeg")
                    saved = client.put(f"/api/session/{code}/lines",headers=h,json=dict(
                        version=session.json()["version"],lines=lines,input_channel="photo"))
                    saved.raise_for_status()
                    if key=="P01" and (saved.json()["rejected_line_count"]!=1 or "R12Deneme" in saved.text):
                        raise ValueError("Deneme metni filtrelenmedi.")
                    counts["sessions"] += 1
                scan("processed")
        finally:
            release.set()
            server.should_exit=True
            thread.join(15)
            writing=False
    if thread.is_alive():
        raise RuntimeError("Sunucu kapanmadı.")
    scan("stopped")
    if audit.counts["uvicorn.access"] < 90 or audit.counts["kagitkopru"] < 60:
        raise RuntimeError("Günlük kapsamı eksik.")
    result = dict(start=started,end=datetime.now().astimezone().isoformat(timespec="seconds"),
        revision=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        browser=browser, counts=counts, snapshots=snapshots, logs=audit.counts,
        write_opens=writes["opens"],reference_hashes=len(refs))
    print(json.dumps({k:v for k,v in result.items() if k!="snapshots"}))
    (E/"artifact_results.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--browser", action="store_true")
    run(parser.parse_args().browser)
