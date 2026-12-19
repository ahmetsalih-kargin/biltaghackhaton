"""Proje kökünden: python -m eval.run_30_benchmark [--send]. Chrome ve Playwright gerektirir."""
import argparse, asyncio, base64, csv, hashlib, json, logging, time
from datetime import datetime
from pathlib import Path

import httpx
from playwright.async_api import async_playwright
from app import main, exercise_gen, vlm_reader

E = Path("eval")
LOG = E / "r11_calls.jsonl"
CUTS = dict(zip(range(23,31), [464,672,640,720,544,272,608,480]))

def sha(b):
    return hashlib.sha256(b).hexdigest()

def inputs():
    manifest = {}
    for line in (E/"manifest_sha256.txt").read_text().splitlines():
        h, name = line.split("  ")
        if sha(Path(name).read_bytes()) != h:
            raise ValueError(name)
        manifest[Path(name)] = h
    rows = list(csv.DictReader((E/"ground_truth.csv").read_text("utf-8-sig").splitlines()))
    assert len(manifest)==31 and len(rows)==30
    for i,r in enumerate(rows,1):
        path = E/"images/test"/r["photo_file"]
        assert path in manifest and r["paper_id"]==f"P{i:02}"
    return rows

async def prepare(rows):
    prepared={}
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(channel="chrome",headless=True)
        page=await browser.new_page()
        js=(E/"r11_inputs.js").read_text("utf8")
        for i,row in enumerate(rows,1):
            data=(E/"images/test"/row["photo_file"]).read_bytes()
            src="data:image/jpeg;base64,"+base64.b64encode(data).decode()
            result=await page.evaluate(js,dict(src=src,cut=CUTS.get(i)))
            for kind in (reversed(result) if i%2 else result):
                key=row["paper_id"]+("a" if kind=="masked" else "b" if i>=23 else "")
                b=base64.b64decode(result[kind])
                assert b.startswith(b"\xff\xd8\xff") and b"Exif\x00\x00" not in b
                prepared[key]=b
        await browser.close()
    assert len(set(map(sha,prepared.values())))==38
    listing="".join(f"{sha(b)}  {k}  {len(b)}  {CUTS[int(k[1:3])] if k.endswith('a') else '-'}\n" for k,b in prepared.items())
    path=E/"r11_inputs_sha256.txt"
    if path.exists():
        assert path.read_text()==listing
    else:
        path.write_text(listing,encoding="ascii",newline="\n")
    return prepared

async def run(send):
    items=await prepare(inputs())
    print("38 inputs ready",flush=True)
    if not send:
        return
    assert vlm_reader.is_configured()
    records=[json.loads(x) for x in LOG.read_text("utf8").splitlines()] if LOG.exists() else []
    complete={x["id"] for x in records if x["status"] in ("ok","unreadable")}
    raw={}
    original=vlm_reader.read_lines
    def capture(*args):
        outcome=original(*args)
        raw["lines"]=outcome.result.lines if outcome.result else []
        return outcome
    vlm_reader.read_lines=capture
    async def request(key,data,client):
        if key.startswith("K"):
            res=await asyncio.to_thread(exercise_gen.propose,key,"R11","1/2 + 1/4")
            return dict(id=key,status="ok" if res["source"]=="gemini" else "fallback",
                        model=vlm_reader._model(),**res)
        raw.clear()
        resp=await client.post("/api/read",headers={"X-KK-Client":"1","Content-Type":"image/jpeg"},content=data)
        resp.raise_for_status()
        return dict(id=key,sha256=sha(data),raw_lines=raw["lines"],**resp.json())
    last=0
    failures=0
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app),base_url="http://localhost") as client:
        for key,data in list(items.items())+[(k,None) for k in ("K1","K2","K3")]:
            if key in complete:
                continue
            for attempt in range(2):
                await asyncio.sleep(max(0,last+5.3-time.monotonic()))
                last=time.monotonic()
                item=await request(key,data,client)
                item["time"]=datetime.now().astimezone().isoformat(timespec="seconds")
                with LOG.open("a",encoding="utf8") as f:
                    print(json.dumps(item,ensure_ascii=False),file=f)
                print(key,item["status"],item["elapsed_ms"],flush=True)
                if item["status"] in ("ok","unreadable"):
                    failures=0
                    break
                failures+=1
                if failures>=3:
                    return
                if not attempt:
                    await asyncio.sleep(63 if item["status"]=="quota" else 6)

if __name__=="__main__":
    logging.disable(logging.CRITICAL)
    parser=argparse.ArgumentParser()
    parser.add_argument("--send",action="store_true")
    try:
        asyncio.run(run(parser.parse_args().send))
    finally:
        vlm_reader.close_client()
