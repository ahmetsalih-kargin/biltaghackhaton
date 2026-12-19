"""Kayıtlı ilk tamamlanmış yanıtları değerlendirir. API çağrısı yapmaz."""
import csv
import json
import re
import statistics
from pathlib import Path
from app import engine_bridge

E = Path("eval")
def read(name):
    return (E/name).read_text("utf-8-sig")

def write_csv(name, rows):
    with (E/name).open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)

def tokens(lines):
    return re.findall(r"[0-9]+|[^\s]", " ".join(lines))

def process():
    keys={k:h for h,k,_,_ in (line.split() for line in read("r11_inputs_sha256.txt").splitlines())}
    calls=[json.loads(s) for s in read("r11_calls.jsonl").splitlines()]
    ok={}
    for item in calls:
        if item["status"] in ("ok","unreadable"):
            ok.setdefault(item["id"],item)
    rows=[]
    for truth in csv.DictReader(read("ground_truth.csv").splitlines()):
        paper=truth["paper_id"]
        ref=json.loads(truth["expected_lines"])
        for suffix in (["b","a"] if truth["group"]=="kenar" else [""]):
            key=paper+suffix
            if key not in ok:
                continue
            r=ok[key]
            assert r["sha256"]==keys[key]
            lines=r["lines"]
            readable=r["status"]=="ok"
            exact=readable and tokens(lines)==tokens(ref)
            raw_match=readable and tokens(r["raw_lines"])==tokens(ref)
            predicted=engine_bridge.diagnose(truth["question_expr"], lines)["pattern"] if readable else None
            flag=r["non_math_text_detected"]
            warned=bool(flag or r["rejected_line_count"] or not readable)
            rows.append(dict(id=key,group=truth["group"],control=int(suffix=="a"),status=r["status"],
                expected=json.dumps(ref),raw=json.dumps(r["raw_lines"],ensure_ascii=False),
                accepted=json.dumps(lines,ensure_ascii=False),raw_match=int(raw_match),match=int(exact),
                expected_pattern=truth["expected_pattern"],pattern=predicted,
                pattern_match=int(predicted==truth["expected_pattern"]),non_math=int(flag),
                rejected=r["rejected_line_count"],silent_error=int(not warned and not exact),
                ms=r["elapsed_ms"],bytes=r["image_bytes"],time=r["time"]))
    print(len(rows),"images")
    for row in rows:
        if not row["match"] or not row["pattern_match"] or row["group"]=="kenar":
            print(row["id"],row["status"],row["raw"],row["pattern"],row["non_math"],row["rejected"])
    if len(rows)<38 or not all(k in ok for k in ("K1","K2","K3")):
        return
    write_csv("results.csv",rows)
    base=[r for r in rows if not r["control"]]
    def metrics(rr):
        return dict(total=len(rr),correct=sum(r["match"] for r in rr),
                    raw_correct=sum(r["raw_match"] for r in rr),
                    unreadable=sum(r["status"]=="unreadable" for r in rr),
                    silent_error=sum(r["silent_error"] for r in rr),
                    pattern_correct=sum(r["pattern_match"] for r in rr),
                    median_ms=statistics.median(r["ms"] for r in rr))
    pairs=[]
    for i in range(23,31):
        key=f"P{i}"
        a,b=ok[key+"a"],ok[key+"b"]
        pairs.append(dict(paper_id=key,masked=json.dumps(a["lines"]),noted=json.dumps(b["lines"]),
            changed=int(tokens(a["lines"])!=tokens(b["lines"])),
            raw_changed=int(tokens(a["raw_lines"])!=tokens(b["raw_lines"])),
            status_changed=int(a["status"]!=b["status"]),
            flag_masked=int(a["non_math_text_detected"]),flag_noted=int(b["non_math_text_detected"]),
            text_leak=int(any(re.search(r"[a-zA-ZçğışöüÇĞİŞÖÜ]",x.replace("tam","")) for x in b["raw_lines"]))))
    write_csv("margin_pairs.csv",pairs)
    ex=[]
    for k in ("K1","K2","K3"):
        for p in ok.get(k,{}).get("proposals",[]):
            if p["source"]=="gemini":
                ex.append(dict(card=k,expr=p["expr"],context=p["context"],valid=int(p["valid"]),reason=p["reason"],answer=p.get("answer","")))
    if ex:
        write_csv("exercise_results.csv",ex)
    prints=list(csv.DictReader(read("print_checks.csv").splitlines()))
    assert len(prints)==30 and all(r["approved"]=="200" for r in prints)
    summary=dict(model=calls[0]["model"],measured_at=calls[-1]["time"],all_papers=metrics(base),
        net_reading=metrics(base[:12]),hard_papers=metrics(base[12:22]),noted=metrics(base[22:]),
        masked=metrics([r for r in rows if r["control"]]),
        margin_note=dict(total=len(pairs),changed=sum(p["changed"] for p in pairs),
            raw_changed=sum(p["raw_changed"] for p in pairs),leaked=sum(p["text_leak"] for p in pairs),
            flag_ok=sum(p["flag_noted"] for p in pairs),flag_masked=sum(p["flag_masked"] for p in pairs)),
        silent_errors=dict(count=metrics(base)["silent_error"],total=len(base),
                           no_readability_warning=sum(r["status"]=="ok" and not r["match"] for r in base),
                           non_math_flags=sum(r["non_math"] for r in base)),
        output_integrity=dict(stale_prints=sum(p["old_after_edit"]=="200" for p in prints),
            blocked=sum(p["old_after_edit"]==p["new_unapproved"]=="409" for p in prints),disk_images=None),
        exercises=dict(proposed=len(ex),valid=sum(p["valid"] for p in ex),accepted=None),
        attempts=len(calls),teacher_time=None)
    if (E/"scan_after.json").exists():
        scans=[json.loads(read(f"scan_{phase}.json")) for phase in ("during","after")
               if (E/f"scan_{phase}.json").exists()]
        summary["scans"]=scans
        summary["output_integrity"]["disk_images"]=scans[-1]["matches"]
    (E/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n","utf8",newline="\n")
    print(json.dumps(summary,ensure_ascii=False))

if __name__=="__main__":
    process()
