"""Run in a separate process from the repository root with Playwright and Chrome."""
import json
import logging
import os
import subprocess
import threading
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import uvicorn
from playwright.sync_api import sync_playwright


def check(ok, label):
    if not ok:
        raise RuntimeError(label)


def run():
    os.environ.update(GEMINI_API_KEY="local-test-only", PYTHON_DOTENV_DISABLED="1")
    logging.disable(logging.CRITICAL)
    from app import main, exercise_gen, netcheck, vlm_reader

    report = dict(utc=datetime.now(timezone.utc).isoformat(),
                  commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip())
    counts = Counter()
    online = threading.Event()
    photo_started, photo_release = threading.Event(), threading.Event()
    exercise_started, exercise_release = threading.Event(), threading.Event()
    delay = threading.Event()
    real_propose = exercise_gen.propose

    def connection(*args, **kwargs):
        from contextlib import nullcontext
        if online.is_set():
            return nullcontext()
        counts["offline_probe"] += 1
        raise OSError("simulated uplink loss")

    def generate(**kwargs):
        counts["fake_model"] += 1
        photo_started.set()
        check(photo_release.wait(20), "photo timeout")
        return SimpleNamespace(text=json.dumps(dict(lines=["1/2 + 1/4 = 3/4"],
            readable=True, non_math_text_detected=False)))

    def slow_propose(*args, **kwargs):
        if delay.is_set():
            exercise_started.set()
            check(exercise_release.wait(20), "proposal timeout")
        return real_propose(*args, **kwargs)

    async def observed(scope, receive, send):
        path = scope.get("path", "")
        if path.startswith("/api/"):
            counts[scope["method"]+" "+path] += 1
        await main.app(scope, receive, send)
        if path == "/api/read":
            counts["read_finished"] += 1

    fake = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    server = uvicorn.Server(uvicorn.Config(observed, host="127.0.0.1", port=0, log_config=None))
    thread = threading.Thread(target=server.run, daemon=True)
    with (patch.object(netcheck, "socket", SimpleNamespace(create_connection=connection)),
          patch.object(vlm_reader, "_get_client", return_value=fake),
          patch.object(exercise_gen, "propose", side_effect=slow_propose)):
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(.05)
            check(server.started, "server")
            url = "http://127.0.0.1:"+str(server.servers[0].sockets[0].getsockname()[1])
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome", headless=True)
                report["chrome"] = browser.version
                context = browser.new_context(service_workers="block", viewport=dict(width=1360,height=920))
                context.route("**/*", lambda r: r.continue_() if r.request.url.startswith(url+"/") else r.abort())
                p = context.new_page()
                errors = []
                p.on("pageerror", lambda e: errors.append(type(e).__name__))
                p.set_default_timeout(6500)
                def wait(pred):
                    for _ in range(200):
                        if pred():
                            return
                        p.wait_for_timeout(25)
                    raise RuntimeError("wait condition failed")

                def open_case(code):
                    p.goto(url)
                    p.fill("#sessionCode", code)
                    p.click("#questionOptions summary")
                    p.select_option("#question", label="1/2 + 1/4")

                def manual():
                    if not p.locator("#manualBox[open]").count():
                        p.click("#manualBox summary")
                    p.fill("#manualText", "1/2 + 1/4 = 1/4 + 1/4 = 2/4")
                    p.dblclick("#manualBtn")
                    p.click('#panel-s2 [data-go="s3"]')
                    p.click("#detailMode summary")
                    p.wait_for_selector("#rationaleButtons button:enabled")
                    check("K2" in p.inner_text("#patternLabel"), "K2")

                def session(code):
                    return context.request.get(url+"/api/session/"+code).json()

                def photo():
                    p.set_input_files("#photo", "static/brand/app-180.png")

                online.set()
                open_case("R51")
                p.locator("#health").filter(has_text="Görsel okuma hazır").wait_for()
                online.clear()
                netcheck._cache.update(ok=None, at=0)
                p.evaluate("window.dispatchEvent(new Event('offline'))")
                p.locator("#health").filter(has_text="Çevrimdışı").wait_for()
                p.wait_for_selector("#netBand")
                with p.expect_response(lambda r: "/api/read?" in r.url) as read:
                    photo()
                check(read.value.json()["status"] == "unavailable", "offline read")
                p.wait_for_selector("#manualBox[open]")
                wait(lambda: counts["POST /api/session"] == 1)
                wait(lambda: p.evaluate("window.kk.state.session?.photo_status === 'unavailable'"))
                start_count = counts["POST /api/session"]
                manual()
                p.dblclick("#rationaleButtons button")
                p.click('[data-go="s4"]')
                p.dblclick("#approveBtn")
                with p.expect_response(lambda r: r.url.endswith("/exercises")) as proposals:
                    p.dblclick("#proposeBtn")
                result = proposals.value.json()
                check(result["source"] == "offline" and result["valid_count"] > 0, "offline pool")
                p.click("#exerciseList button")
                p.wait_for_selector("#exerciseList .chosen")
                p.click('#panel-s4 [data-go="s5"]')
                with p.expect_popup() as popup:
                    p.click("#printBtn")
                sheet = popup.value
                sheet.wait_for_selector("#student:not([hidden])", timeout=6000)
                old = session("R51")
                check(old["printable"] and old["chosen_exercise"] and not counts["fake_model"], "offline sheet")
                report["offline"] = dict(online_to_offline=True, read="unavailable", valid=result["valid_count"],
                                         source=result["source"], sheet=True, model_calls=counts["fake_model"])
                double = {k: counts["POST /api/session/R51/"+k] for k in ("rationale","approve","exercises")}
                double["manual"] = counts["POST /api/session"]-start_count
                report["double_click_posts"] = double
                print("offline", report["offline"], double, flush=True)

                delay.set()
                p.click('[data-panel="s3"]')
                p.click("#detailMode summary")
                p.click('[data-go="s4"]')
                with p.expect_response(lambda r: r.url.endswith("/exercises"), timeout=18000) as late:
                    p.click("#proposeBtn")
                    wait(exercise_started.is_set)
                    p.click('[data-panel="s2"]')
                    with p.expect_response(lambda r: r.url.endswith("/lines")) as saved:
                        p.fill("#lines input", "1/2 + 1/4 = 3/4")
                        check(p.is_disabled("#printBtn"), "immediate lock")
                    check(saved.value.ok, "new version")
                    p.click('#panel-s2 [data-go="s3"]')
                    p.locator("#patternLabel").filter(has_text="Doğru").wait_for()
                    exercise_release.set()
                current = session("R51")
                check(late.value.status == 409 and current["version"] > old["version"]
                      and not current["printable"] and current["approved_version"] is None
                      and not current["exercise_proposals"] and not current["chosen_exercise"], "stale proposal")
                sheet.reload()
                sheet.wait_for_selector("#locked:not([hidden])", timeout=6000)
                sheet.close()
                api = url+"/api/session/R51"
                status = {"exercises": late.value.status}
                for op, extra in [("approve",dict(card=old["selected_card"])), ("exercise-choice",dict(index=0))]:
                    status[op] = context.request.post(api+"/"+op, headers={"X-KK-Client":"1"},
                        data=dict(version=old["version"], **extra)).status
                status["print"] = context.request.get(api+"/print?version="+str(old["version"])).status
                check(all(v == 409 for v in status.values()) and p.is_disabled("#printBtn")
                      and not session("R51")["printable"], "409")
                check(not p.locator("#exerciseList button").count(), "stale UI proposals")
                report["stale"] = dict(status=status, before=old["version"], after=current["version"],
                                       sheet_locked=True)
                print("stale", report["stale"], flush=True)

                online.set()
                netcheck._cache.update(ok=None, at=0)
                open_case("R52")
                p.locator("#health").filter(has_text="Görsel okuma hazır").wait_for()
                photo()
                wait(photo_started.is_set)
                manual()
                before = session("R52")
                photo_release.set()
                wait(lambda: counts["read_finished"] == 2)
                p.wait_for_selector("#photo:enabled", state="attached")
                after = session("R52")
                check(before["lines"] == after["lines"] == [p.input_value("#lines input")]
                      and before["version"] == after["version"] and after["input_channel"] == "manual"
                      and "K2" in p.inner_text("#patternLabel"), "late photo")
                report["late_photo"] = dict(manual_preserved=True, fake_calls=counts["fake_model"])
                p.click('[data-panel="s1"]')
                context.set_offline(True)
                p.locator("#health").filter(has_text="Sunucuya ulaşılamıyor").wait_for()
                context.set_offline(False)
                p.locator("#health").filter(has_text="Görsel okuma hazır").wait_for()
                check(p.input_value("#lines input") == after["lines"][0], "reconnection")
                report.update(browser_disconnect_recovery=True, page_errors=len(errors),
                              external_model_calls=0, offline_probe_failures=counts["offline_probe"])
                browser.close()
        finally:
            photo_release.set()
            exercise_release.set()
            server.should_exit = True
            thread.join(10)
    Path("eval/offline_race_results.json").write_text(json.dumps(report,indent=2)+"\n", encoding="utf-8")
    print(report)
    check(not errors and all(v == 1 for v in double.values()), "double click or JS error")


if __name__ == "__main__":
    run()
