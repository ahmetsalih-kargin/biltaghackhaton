"""R13. Run from repo root with python -m eval.exif_audit (piexif, playwright, Chrome)."""
import hashlib
import json
import logging
import os
import struct
import subprocess
import threading
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def tag(data, exif):
    """Attach APP1 or eXIf in memory without modifying the source file."""
    if data.startswith(b"\xff\xd8"):
        return data[:2] + b"\xff\xe1" + struct.pack(">H", len(exif)+2) + exif + data[2:]
    require(data[12:16] == b"IHDR", "Expected PNG")
    chunk = b"eXIf" + exif[6:]
    return (data[:33] + struct.pack(">I", len(chunk)-4) + chunk
            + struct.pack(">I", zlib.crc32(chunk)) + data[33:])


def fixture():
    import piexif as p
    g = p.GPSIFD
    return p.dump({
        "0th": {p.ImageIFD.Make: b"R13-Fiction", p.ImageIFD.Model: b"R13-Device"},
        "Exif": {p.ExifIFD.DateTimeOriginal: b"2001:02:03 04:05:06"},
        "GPS": {g.GPSLatitudeRef: b"N", g.GPSLongitudeRef: b"E",
                g.GPSLatitude: ((1, 1), (2, 1), (3, 1)),
                g.GPSLongitude: ((4, 1), (5, 1), (6, 1))}})


def inspect_jpeg(data):
    import piexif as p
    require(data.startswith(b"\xff\xd8\xff"), "Expected JPEG")
    info = p.load(data)
    return dict(exif=b"Exif\0\0" in data, gps=bool(info["GPS"]),
                model=p.ImageIFD.Model in info["0th"],
                date=p.ExifIFD.DateTimeOriginal in info["Exif"],
                marker=any(s in data for s in (b"R13-Fiction", b"R13-Device", b"2001:02:03 04:05:06")))


def verify():
    counts = {}
    for name in ("manifest_sha256", "results_sha256"):
        lines = Path("eval", name+".txt").read_text(encoding="utf-8-sig").splitlines()
        for line in lines:
            digest, path = line.split(maxsplit=1)
            require(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, name)
        counts[name] = len(lines)
    return counts


def run():
    import httpx
    import uvicorn
    from playwright.sync_api import sync_playwright
    # Standalone process. Only the local fake client receives SDK calls.
    logging.disable(logging.CRITICAL)
    os.environ.update(GEMINI_API_KEY="offline-r13", GEMINI_MAX_PER_MIN="60")
    from app import main, vlm_reader, netcheck

    before = verify()
    root = Path("eval/images")
    sources = sorted(f for f in root.rglob("*") if f.suffix.lower() in (".jpg", ".jpeg"))
    batch = sorted((root/"test").glob("*.jpeg"))
    require(len(batch) == 30, "Expected 30 R10 test papers")
    flags = [inspect_jpeg(f.read_bytes()) for f in sources]
    report = dict(commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                  utc=datetime.now(timezone.utc).isoformat(), files=len(flags),
                  unique=len({hashlib.sha256(f.read_bytes()).digest() for f in sources}),
                  counts={k: sum(d[k] for d in flags) for k in flags[0]}, uploads=[], direct=[])
    exif = fixture()
    jpeg = tag(batch[0].read_bytes(), exif)
    png = tag(Path("static/brand/app-180.png").read_bytes(), exif)
    report["positive_control"] = inspect_jpeg(jpeg)
    require(all(report["positive_control"].values()), "Invalid positive control")
    cases = [("tagged-jpeg", jpeg), ("tagged-png", png)]
    cases.extend((f.stem, f.read_bytes()) for f in batch)
    phones = [f for f in sources if root/"phone" in f.parents]
    cases.extend(("phone", f.read_bytes()) for f in phones)
    report["phone_files"] = len(phones)
    heic_path = os.environ.get("R13_HEIC")
    if heic_path:
        import io
        import pillow_heif
        original = Path(heic_path).read_bytes()
        require(original[4:12] == b"ftypheic", "Expected HEIC")
        photo = pillow_heif.open_heif(io.BytesIO(original))
        metadata = photo.info["exif"]
        buf = io.BytesIO()
        photo.to_pillow().convert("RGB").save(buf, "JPEG", quality=90, exif=metadata)
        bridge = buf.getvalue()
        require(metadata in bridge, "EXIF block changed")
        report["heic"] = dict(exif_preserved=True, source=inspect_jpeg(bridge))
        cases.append(("phone-heic-via-jpeg", bridge))
        report["phone_files"] += 1
    incoming, outgoing = [], []

    async def observe(scope, receive, send):
        if scope.get("path") != "/api/read":
            return await main.app(scope, receive, send)
        body = bytearray()
        async def tee():
            msg = await receive()
            body.extend(msg.get("body", b""))
            if msg["type"] == "http.request" and not msg.get("more_body"):
                incoming.append(bytes(body))
            return msg
        await main.app(scope, tee, send)

    def capture(*, contents, **kwargs):
        outgoing.append(bytes(contents[0].inline_data.data))
        return SimpleNamespace(text=json.dumps(dict(lines=["1/2 + 1/2 = 1"], readable=True,
                                                    non_math_text_detected=False)))

    fake = SimpleNamespace(models=SimpleNamespace(generate_content=capture))
    server = uvicorn.Server(uvicorn.Config(observe, host="127.0.0.1", port=0, log_config=None))
    thread = threading.Thread(target=server.run, daemon=True)
    with (patch.object(netcheck, "internet_ok", return_value=True),
          patch.object(vlm_reader, "_get_client", return_value=fake)):
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(.05)
            require(server.started, "Server startup failed")
            url = "http://127.0.0.1:" + str(server.servers[0].sockets[0].getsockname()[1])
            with httpx.Client(base_url=url, trust_env=False) as client:
                for fmt, data in (("jpeg", jpeg), ("png", png)):
                    r = client.post("/api/read", content=data,
                                    headers={"Content-Type": "image/"+fmt, "X-KK-Client": "1"})
                    require(r.status_code == 400 and not outgoing and incoming == [data], fmt)
                    incoming.clear()
                    report["direct"].append(dict(format=fmt, status=r.status_code, sdk_calls=0))
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome", headless=True)
                report["chrome"] = browser.version
                page = browser.new_page(service_workers="block")
                page.route("**/*", lambda route: route.continue_()
                           if route.request.url.startswith(url+"/") else route.abort())
                page.goto(url+"/")
                for label, data in cases:
                    fmt = "png" if data.startswith(b"\x89PNG") else "jpeg"
                    page.wait_for_selector("#photo:enabled", state="attached", timeout=10000)
                    with page.expect_response(lambda r: "/api/read?" in r.url, timeout=15000) as res:
                        page.set_input_files("#photo", dict(name="sample."+fmt,
                                             mimeType="image/"+fmt, buffer=data))
                    response = res.value
                    require(response.ok and response.json()["status"] == "ok", label+" response")
                    require(len(incoming) == len(outgoing) == 1, label+" call count")
                    raw, sdk = incoming.pop(), outgoing.pop()
                    a, b = inspect_jpeg(raw), inspect_jpeg(sdk)
                    require(raw == sdk and not any(a.values()) and not any(b.values()), label)
                    row = dict(case=label, status=response.status,
                               bytes=len(raw), server=a, sdk=b, identical=True)
                    if label.startswith("phone"):
                        row["source"] = inspect_jpeg(data)
                    report["uploads"].append(row)
                if heic_path:
                    page.reload()
                    page.set_input_files("#photo", dict(name="sample.heic",
                                         mimeType="image/heic", buffer=original))
                    page.wait_for_selector("#photo:enabled", state="attached", timeout=20000)
                    if incoming:
                        require(len(incoming) == len(outgoing) == 1, "HEIC call count")
                        require(incoming == outgoing and not any(inspect_jpeg(incoming[0]).values()),
                                "HEIC metadata")
                        report["heic"]["native"] = "clean"
                    else:
                        page.get_by_text("Bu fotoğraf tarayıcıda açılamadı", exact=False).first.wait_for(timeout=5000)
                        require(not outgoing, "Unexpected SDK call")
                        report["heic"]["native"] = "decode_error"
                    report["heic"].update(server_calls=len(incoming), sdk_calls=len(outgoing))
                    require(Path(heic_path).read_bytes() == original, "Source changed")
                browser.close()
        finally:
            server.should_exit = True
            thread.join(10)
    phone_runs = sum(row["case"].startswith("phone") for row in report["uploads"])
    require(phone_runs == report["phone_files"], "Incomplete phone checks")
    report["phone_check"] = "passed" if phone_runs else "pending"
    require(before == verify(), "Manifest changed")
    report["verified_before_after"] = before
    report["external_gemini_calls"] = 0
    Path("eval/exif_results.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(len(cases), "passed", report["counts"], report["unique"], report["chrome"], before)


if __name__ == "__main__":
    run()
