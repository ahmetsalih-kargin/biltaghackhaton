"""Yerel Chrome ile çalıştırın: python -m eval.progress_browser (Playwright gerekir)."""
import os
import threading
import time

os.environ.update(GEMINI_API_KEY="", PYTHON_DOTENV_DISABLED="1")
import uvicorn
from playwright.sync_api import sync_playwright
from app import main, netcheck


def check(browser, url, width):
    page = browser.new_page(viewport={"width": width, "height": 800})
    page.set_default_timeout(4000)
    errors, sent = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("request", lambda r: sent.append(r.url + str(r.headers) + (r.post_data or "")))
    page.context.route("**/*", lambda r: r.continue_() if r.request.url.startswith(url+"/") else r.abort())
    page.on("dialog", lambda d: d.accept())
    name, password = "DenemeProfil89", "TestParola-98765"
    loc = page.locator
    def click(text):
        page.get_by_role("button", name=text, exact=True).click()

    def unlock(first=False):
        page.click("#progressOpen")
        loc("#progress input").first.fill(password)
        if first:
            loc("#progress input").last.fill(password)
        click("Şifreli kayıt oluştur" if first else "Kilidi aç")
        loc("#pgView select").first.wait_for()
        if not first:
            loc("#pgView select").first.select_option(label=name)

    def approve(bad):
        page.goto(url)
        page.click("#manualBox summary")
        text = "3/4 + 1/2 = 4/6" if bad else "3/4 + 1/2 = 6/8 + 4/8 = 10/8"
        page.fill("#manualText","\n".join(f"{i}) {text}" for i in range(1,4)))
        page.click("#manualBtn")
        page.click('#panel-s2 [data-go="s3"]')
        loc("#itemsList li").first.wait_for()
        assert page.is_hidden("#progressAttach")
        page.click("#detailMode summary")
        loc("#rationaleButtons button").nth(0 if bad else 2).click()
        page.click('[data-go="s4"]')
        page.click("#approveBtn")
        loc("#detailApproval").filter(has_text="Onaylandı").wait_for()
        page.click('#panel-s4 [data-go="s3"]')
        loc("#progressAttach").wait_for()

    def save(update=False):
        loc("#progress input[type=checkbox]").check()
        click("Bu çalışmayı güncelle" if update else "Çalışmayı kaydet")
        loc("#pgStatus").filter(has_text="kaydedildi").wait_for()

    approve(True)
    assert page.evaluate("localStorage.length") == 0
    unlock(True)
    loc("#progress input[type=text]").fill(name)
    click("Profil oluştur")
    loc("#progress input[type=checkbox]").wait_for()
    click("Çalışmayı kaydet")
    assert "doğrulayın" in page.inner_text("#pgStatus")
    loc("#progress .pgBox input[type=text]").fill("LocalObservation89")
    save()
    save(True)
    assert "1 çalışma · 3" in page.inner_text("#progress")
    assert page.evaluate("document.querySelector('#progress').scrollWidth <= document.querySelector('#progress').clientWidth")
    raw = page.evaluate("JSON.stringify(localStorage)")
    assert all(x not in raw for x in [name, password, "LocalObservation89", "history"])
    page.keyboard.press("Escape")
    assert name not in page.content()
    page.click("#progressOpen")
    loc("#progress input").first.fill("WrongPassword123")
    click("Kilidi aç")
    loc("#pgStatus").filter(has_text="yanlış").wait_for()
    assert name not in page.content()
    page.click("#pgClose")
    approve(False)
    unlock()
    save()
    assert "2 çalışma · 6" in page.inner_text("#progress")
    assert "Önceki 3 soruda 3 → son 3 soruda 0" in page.inner_text("#progress")
    click_period = loc("#progress summary").filter(has_text="Haftalık")
    click_period.click()
    assert "3/6 doğru" in page.inner_text("#progress")
    loc("#progress details select").select_option("month")
    assert "3/6 doğru" in page.inner_text("#progress")
    page.emulate_media(media="print")
    assert loc(".pgReport").is_visible() and not loc(".pgReport h3").is_visible()
    assert not loc("#progress input").first.is_visible()
    page.emulate_media(media="screen")
    page.route("**/api/session/A01",lambda r:r.fulfill(json={"version":-1}))
    loc("#progress input[type=checkbox]").check()
    click("Bu çalışmayı güncelle")
    loc("#pgStatus").filter(has_text="doğrulanamadı").wait_for()
    page.unroute("**/api/session/A01")
    print(width, "trend, encryption, dedup OK", flush=True)
    page.click("#pgClose")
    page.click('[data-panel="s2"]')
    page.locator("#lines input").first.fill("1) 3/4 + 1/2 = 4/6")
    assert page.is_hidden("#progressAttach")
    loc("#saveState").filter(has_text="kaydedildi").wait_for()
    unlock()
    assert not loc("#progress input[type=checkbox]").count()
    loc("#progress summary").last.click()
    loc("#progress button.pgDelete").first.click()
    loc("#progress").filter(has_text="1 çalışma · 3").wait_for()
    loc("#progress summary").last.click()
    click("Öğrenciyi ve geçmişini sil")
    loc("#progress input[type=text]").wait_for()
    assert name not in page.content()
    assert all(name not in req and password not in req and "LocalObservation89" not in req for req in sent)
    page.click("#pgClose")
    page.click('[data-panel="s1"]')
    loc("#manualText").fill("1) 1/4 + 2/4 = 3/4\n2) 3/4 + 1/2 = 4/6\n3) 1/2 + 1/4 =")
    page.click("#manualBtn")
    page.click('#panel-s2 [data-go="s3"]')
    assert "3 sorudan 2 tanesi" in page.inner_text("#paperScore")
    assert "/100" not in page.inner_text("#paperScore")
    assert page.is_disabled("#quickApprove")
    page.click('[data-panel="s2"]')
    loc("#lines input").last.fill("3) 1/2 + 1/4 = 3/4")
    loc("#saveState").filter(has_text="kaydedildi").wait_for()
    page.click('#panel-s2 [data-go="s3"]')
    assert "67/100" in page.inner_text("#paperScore")
    assert not page.is_visible("#rationaleButtons")
    page.click("#quickApprove")
    loc("#progressAttach").wait_for()
    assert page.is_disabled("#printBtn")
    page.click('[data-panel="sStats"]')
    loc("#classScore").filter(has_text="67/100").wait_for()
    assert "2 / 1" in page.inner_text("#classScore")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click('[data-panel="s2"]')
    loc("#lines input").first.fill("1) 1/4 + 2/4 = 3/8")
    page.click('#panel-s2 [data-go="s3"]')
    assert page.is_hidden("#progressAttach") and page.is_enabled("#quickApprove")
    page.click('[data-panel="sStats"]')
    loc("#classScore").filter(has_text="0 / 0").wait_for()
    assert not errors, errors
    print(width, "delete, network, anonymous OK", flush=True)
    page.context.close()


def check_review_queue(browser, url):
    """50 yerel kâğıt, gerçek oturum API'si, temsili okuma yanıtları."""
    from pathlib import Path
    from app import second_opinion
    p = browser.new_page(viewport={"width": 360, "height": 800})
    p.set_default_timeout(7000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    bad = "1) 3/4 + 1/2 = 4/6"
    good = "1) 1/4 + 2/4 = 3/4"
    samples = {2: [bad, "2) 1/2 + 1/4 = 2/6"], 4: [bad, "2) 1/2 + 1/4 = 2/4"],
               6: [good, "2) 1/2 + 1/4 ="], 7: [bad], 9: []}
    reads = []

    def read(route):
        i = len(reads) + 1
        reads.append(i)
        lines = samples.get(i, [good])
        votes = {2: ["K1_0", "K1_0"], 4: ["K1_0","K2_0"], 6:["DOGRU_100","YANLIS_0"],
                 7:["K1_0"], 8:["K2_0"]}.get(i, ["DOGRU_100"])
        route.fulfill(json={"status": "unreadable" if i == 9 else "ok",
                            "reading_id": second_opinion.remember(lines,votes,i==50,"match"),
                            "lines": lines, "rejected_line_count": int(i == 50)})

    def speed_up(route):
        response = route.fetch()
        route.fulfill(response=response, body=response.text().replace("BATCH_GAP_MS = 5500", "BATCH_GAP_MS = 0"))

    p.route("**/static/batch.js", speed_up)
    p.route("**/api/read?*", read)
    p.goto(url)
    p.click("#batchBox summary")
    image = Path("static/brand/app-180.png").read_bytes()
    p.set_input_files("#batchFiles", [dict(name=f"{i}.png", mimeType="image/png", buffer=image)
                                      for i in range(51)])
    p.locator("#batchClear").wait_for(timeout=40000)
    assert len(reads) == 50
    p.click('[data-panel="sStats"]')
    rows = p.locator("#batchScores button")
    rows.first.wait_for()
    assert rows.count() == 50
    assert "Kısmi · 1/2 puanlandı" in rows.nth(5).inner_text()
    p.check("#reviewOnly")
    assert [x.split()[0] for x in rows.all_inner_texts()] == ["T02","T04","T06","T08","T09","T50"]
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    rows.first.click()
    p.click('#panel-s2 [data-go="s3"]')
    assert p.is_hidden("#teacherQuestion")
    assert p.is_disabled("#quickApprove") and "/100" not in p.inner_text("#paperScore")
    p.check("#verifyScore")
    p.click("#quickApprove")
    p.click("#quickNext")
    p.locator("#batchNavText").filter(has_text="T04").wait_for()
    p.click("#batchNext")
    p.locator("#batchNavText").filter(has_text="T06").wait_for()
    p.click('#panel-s2 [data-go="s3"]')
    assert p.is_hidden("#teacherQuestion")
    assert "Poimon AI ve matematik motoru toplam puan vermedi" in p.inner_text("#aiResult")
    assert "/100" not in p.inner_text("#aiResult")
    p.check("#verifyScore")
    assert p.is_disabled("#quickApprove")
    p.click("#detailMode summary")
    assert "kendi sözlerinle" in p.inner_text("#teacherQuestion")
    p.click('[data-panel="s2"]')
    p.click("#batchBack")
    p.locator("#reviewCount").filter(has_text="5 / 50").wait_for()
    rows.filter(has_text="T08").click()
    p.click('#panel-s2 [data-go="s3"]')
    assert p.is_disabled("#quickApprove") and "farklı" in p.inner_text("#aiResult")
    p.check("#verifyScore")
    assert p.is_enabled("#quickApprove")
    p.click('[data-panel="s2"]')
    p.fill("#lines input", "1/3 + 1/6 = 2/9")
    p.click('#panel-s2 [data-go="s3"]')
    assert not p.is_checked("#verifyScore") and p.is_disabled("#quickApprove")
    assert "kaldırıldı" in p.inner_text("#aiResult")
    p.click('[data-panel="sStats"]')
    p.uncheck("#reviewOnly")
    assert rows.count() == 50
    rows.first.click()
    p.click('#panel-s2 [data-go="s3"]')
    assert "İki okuma aynı" in p.inner_text("#aiResult")
    assert p.is_disabled("#quickApprove") and "100" not in p.inner_text("#paperScore")
    p.check("#verifyScore")
    p.click("#quickApprove")
    p.locator("#paperScore").filter(has_text="100/100").wait_for()
    assert not errors, errors
    print("50 pages, optional rationale, review filter, navigation OK")
    p.context.close()


def check_sign_retry(browser, url):
    """Yalnızca tek işaret farkını kabul et. İkinci çağrı ilk metni bozamaz."""
    from pathlib import Path
    from urllib.parse import parse_qs, urlsplit
    from app import second_opinion
    p = browser.new_page(viewport={"width": 360, "height": 800})
    p.set_default_timeout(10000)
    src = "5/6 + 1/3 = 7/6 - 1/6"
    fixed = "5/6 + 1/3 = 7/6 = 1/6"
    calls = []
    image = Path("static/brand/app-180.png").read_bytes()

    def read(route):
        args = parse_qs(urlsplit(route.request.url).query)
        retry = "sign_check" in args
        calls.append(retry)
        if retry and not alternate:
            route.fulfill(status=503, json={})
            return
        value = alternate if retry else initial
        key = second_opinion.remember([value], ["K3_0"], False, "symbol" if retry else None)
        route.fulfill(json=dict(status="ok", lines=[value], reading_id=key,
                                request_version=int(args["request_version"][0]), rejected_line_count=0))

    p.route("**/api/read?*", read)
    for initial, alternate, expected in [
        (src, fixed, fixed), (src, fixed.replace("7/6", "8/6"), src),
        (src, "", src), (src, src, src), ("5/6 - 1/6 = 4/6", "", "5/6 - 1/6 = 4/6")
    ]:
        calls.clear()
        p.goto(url)
        p.fill("#sessionCode", "Z91")
        p.set_input_files("#photo", dict(name="test.png", mimeType="image/png", buffer=image))
        p.locator("#saveState").filter(has_text="kaydedildi").wait_for()
        assert calls == ([False, True] if initial == src else [False])
        assert p.input_value("#lines input") == expected
        if expected == fixed:
            p.click('#panel-s2 [data-go="s3"]')
            assert p.is_disabled("#quickApprove") and "Son işaret" in p.inner_text("#aiResult")
            p.check("#verifyScore")
            assert p.is_enabled("#quickApprove")
    # Ayrı tam kısım önerisi, öğretmen kontrolünden önce puan vermemeli.
    p.unroute("**/api/read?*", read)

    def mixed(route):
        args = parse_qs(urlsplit(route.request.url).query)
        lines = ["3/4 + 1/2 = 5/4 = 1 1/4"]
        key = second_opinion.remember(lines, [], False, "whole_added")
        route.fulfill(json=dict(status="ok", lines=lines, reading_id=key,
                                request_version=int(args["request_version"][0]), rejected_line_count=0))

    p.route("**/api/read?*", mixed)
    p.goto(url)
    p.fill("#sessionCode", "Z92")
    p.set_input_files("#photo", dict(name="test.png", mimeType="image/png", buffer=image))
    p.click('#panel-s2 [data-go="s3"]')
    assert p.is_disabled("#quickApprove") and "tam sayı" in p.inner_text("#aiResult")
    assert "100/100" not in p.inner_text("#paperScore")
    p.check("#verifyScore")
    p.click("#quickApprove")
    p.locator("#paperScore").filter(has_text="100/100").wait_for()
    p.unroute("**/api/read?*", mixed)
    p.route("**/api/read?*", read)
    initial, alternate = src, fixed
    calls.clear()
    p.goto(url)
    p.click("#batchBox summary")
    p.set_input_files("#batchFiles", [dict(name="test.png", mimeType="image/png", buffer=image)])
    p.locator("#batchClear").wait_for()
    assert calls == [False, True]
    p.click('[data-panel="sStats"]')
    p.locator("#batchScores button").first.click()
    assert p.input_value("#lines input") == fixed
    p.context.close()
    print("Sign retry, real minus, changed digits, outage, review and batch OK")


def check_missing_photo(browser, url):
    from urllib.parse import parse_qs, urlsplit
    from pathlib import Path
    from app import second_opinion
    p = browser.new_page(viewport={"width": 360, "height": 800})
    p.set_default_timeout(8000)

    def missing(route):
        args = parse_qs(urlsplit(route.request.url).query)
        lines = ["1) 1/4 + 2/4 = 3/4", "2) 1/3 + 1/3 = 2/3"]
        key = second_opinion.remember(lines, ["DOGRU_100"] * 2, False, "match", 3)
        route.fulfill(json=dict(status="ok", lines=lines, reading_id=key,
                                request_version=int(args["request_version"][0]), rejected_line_count=0))

    p.route("**/api/read?*", missing)
    p.goto(url)
    p.fill("#sessionCode", "Z93")
    p.set_input_files("#photo", str(Path("static/brand/app-180.png")))
    p.locator("#countNotice").filter(has_text="okunan 2").wait_for()
    p.click('#panel-s2 [data-go="s3"]')
    assert p.is_disabled("#quickApprove") and "/100" not in p.inner_text("#aiResult")
    p.click('[data-panel="s2"]')
    p.click("#addLine")
    p.locator("#lines input").last.fill("3) 2/5 + 1/5 = 3/5")
    p.locator("#countNotice").filter(has_text="3 soru okundu").wait_for()
    p.fill("#expectedCount", "4")
    p.locator("#countNotice").filter(has_text="okunan 3").wait_for()
    p.fill("#expectedCount", "3")
    p.locator("#countNotice").filter(has_text="3 soru okundu").wait_for()
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    p.click('#panel-s2 [data-go="s3"]')
    p.check("#verifyScore")
    p.click("#quickApprove")
    p.locator("#paperScore").filter(has_text="100/100").wait_for()
    print("Missing last question, correction and count confirmation OK")
    p.context.close()


if __name__ == "__main__":
    netcheck.internet_ok = lambda: False
    server = uvicorn.Server(uvicorn.Config(main.app,host="127.0.0.1",port=0,log_level="error"))
    thread = threading.Thread(target=server.run,daemon=True)
    thread.start()
    try:
        while not server.started and thread.is_alive():
            time.sleep(.05)
        url = "http://127.0.0.1:"+str(server.servers[0].sockets[0].getsockname()[1])
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome",headless=True)
            for width in (360,1366):
                check(browser,url,width)
            check_review_queue(browser,url)
            check_sign_retry(browser,url)
            check_missing_photo(browser,url)
            browser.close()
    finally:
        server.should_exit = True
        thread.join(5)
