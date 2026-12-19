"""Yerel test sürecinde baskı sürümü ve bilinen görsel kopyaları."""
import asyncio
import csv
import hashlib
import json
import logging
import os
from pathlib import Path
import tempfile
import httpx

E = Path("eval")


async def print_checks():
    logging.disable(logging.CRITICAL)
    from app import main, session_store as store
    rows = list(csv.DictReader((E / "ground_truth.csv").read_text("utf-8-sig").splitlines()))
    out = []
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app),
                                 base_url="http://localhost") as client:
        for row in rows:
            code = row["paper_id"]
            store.start(code, row["question_expr"])
            lines = json.loads(row["expected_lines"])
            v = store.set_lines(code, lines, "manual")["version"]
            store.set_rationale(code, v, "confirmed_misconception")
            # Sabit kartla yalnızca sürüm kilidi denenir. Öğretmen onayı ölçümü değildir.
            store.approve(code, v, "K2")
            async def check(version):
                return (await client.get(f"/api/session/{code}/print?version={version}")).status_code
            before = await check(v)
            new = store.set_lines(code, lines + ["= 1/2"], "manual", v)["version"]
            after = await check(v)
            current = await check(new)
            out.append([code, before, after, current])
            store.close(code)
    return out


def scan(recent_only=False):
    refs = set()
    for name in ["manifest_sha256.txt", "r11_inputs_sha256.txt"]:
        for line in (E/name).read_text().splitlines():
            if not line.endswith(".csv"):
                refs.add(line[:64])
    from datetime import datetime
    start=datetime.fromisoformat(json.loads((E/"r11_calls.jsonl").read_text("utf8").splitlines()[0])["time"]).timestamp()-60
    stats = dict(files=0, signatures=0, matches=0, skipped=0, recent_only=recent_only)
    def failed(_):
        stats["skipped"] += 1
    for root in [Path.cwd(), Path(tempfile.gettempdir())]:
        for folder, dirs, names in os.walk(root,onerror=failed):
            base=Path(folder)
            dirs[:]=[d for d in dirs if d not in (".git",".venv","__pycache__")
                     and base/d != Path.cwd()/"eval"/"images"
                     and not (base/d).is_symlink() and not (base/d).is_junction()]
            for name in names:
                path=base/name
                try:
                    if recent_only and max(path.stat().st_ctime, path.stat().st_mtime)<start:
                        continue
                    if path.is_symlink() or not path.is_file():
                        continue
                    with path.open("rb") as f:
                        head=f.read(12)
                        stats["files"]+=1
                        if head.startswith((b"\xff\xd8\xff", b"\x89PNG")) or head[4:8]==b"ftyp":
                            stats["signatures"]+=1
                            if path.stat().st_size <= 2*1024*1024:
                                f.seek(0)
                                stats["matches"]+=int(hashlib.file_digest(f,"sha256").hexdigest() in refs)
                except OSError as exc:
                    failed(exc)
    return stats


if __name__ == "__main__":
    import sys
    if "--print-test" in sys.argv:
        result=asyncio.run(print_checks())
        print(len(result),sum(r[1:]==[200,409,409] for r in result))
        with (E/"print_checks.csv").open("w",encoding="utf-8",newline="") as out:
            csv.writer(out,lineterminator="\n").writerows(
                [["paper_id","approved","old_after_edit","new_unapproved"]]+result)
    if "--scan" in sys.argv:
        print(json.dumps(scan("--recent" in sys.argv)))
