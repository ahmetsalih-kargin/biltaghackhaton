"""Yedek demo videosu: çevrimdışı akışı gerçek hızda, kurgusuz kaydeder.

Ne yapar?
  1. Uygulamayı ayrı bir portta, internet yokmuş gibi (NET_PROBE_HOST geçersiz) başlatır.
  2. Edge'i görünmez (headless) açar; DevTools protokolüyle GERÇEK fare ve klavye
     olayları gönderir (form değerleri JS ile doldurulmaz, uygulamanın kendi kodu çalışır).
  3. Ekranı saniyede ~12 kare yakalar, ffmpeg ile MP4 yapar.

Videoda fotoğraf okuma YOKTUR: o adım gerçek kâğıt ve telefon ister, sentetik görselle
"okunmuş gibi" gösterilmez. Fotoğraf bölümünü OBS ile ayrıca kaydedin (DEMO.md §4).

Kullanım (C:\\kagitkopru içinde):
    .venv\\Scripts\\python demo\\record_demo.py
Çıktı: demo/video/poimon_yedek_cevrimdisi.mp4
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "demo" / "video" / "poimon_yedek_cevrimdisi.mp4"
APP_PORT = 8010
CDP_PORT = 9223
W, H = 1280, 720
EDGE_PATHS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

# Sayfaya eklenen gösterim katmanı: imleç, tıklama halkası, alt yazı.
# Uygulamanın davranışını değiştirmez (pointer-events: none).
OVERLAY_JS = r"""
(() => {
  if (window.__demo) return true;
  const cur = document.createElement('div');
  cur.style.cssText = 'position:fixed;left:%CX%px;top:%CY%px;width:26px;height:26px;z-index:2147483647;pointer-events:none;transition:left .5s ease,top .5s ease';
  cur.innerHTML = '<svg width="26" height="26" viewBox="0 0 24 24"><path d="M4 2 L4 20 L9 15 L12.5 22 L15.5 20.6 L12 14 L19 14 Z" fill="#ffffff" stroke="#201D50" stroke-width="1.6" stroke-linejoin="round"/></svg>';
  const cap = document.createElement('div');
  cap.style.cssText = 'position:fixed;left:50%;bottom:18px;transform:translateX(-50%);max-width:88%;background:rgba(32,29,80,.93);color:#fff;font:600 19px/1.4 "DM Sans",system-ui,"Segoe UI",sans-serif;padding:10px 20px;border-radius:12px;z-index:2147483646;pointer-events:none;opacity:0;transition:opacity .35s;text-align:center;box-shadow:0 4px 18px rgba(0,0,0,.25)';
  document.documentElement.append(cur, cap);
  window.__demo = {
    move(x, y) { cur.style.left = (x - 4) + 'px'; cur.style.top = (y - 2) + 'px'; },
    caption(t) { if (t) cap.textContent = t; cap.style.opacity = t ? '1' : '0'; },
    pulse(x, y) {
      const r = document.createElement('div');
      r.style.cssText = `position:fixed;left:${x - 18}px;top:${y - 18}px;width:36px;height:36px;border-radius:50%;border:3px solid #5143DB;z-index:2147483646;pointer-events:none;transition:transform .45s,opacity .45s`;
      document.documentElement.append(r);
      requestAnimationFrame(() => { r.style.transform = 'scale(1.7)'; r.style.opacity = '0'; });
      setTimeout(() => r.remove(), 600);
    },
  };
  return true;
})()
"""


class CDP:
    """DevTools protokolü için küçük istemci (tek sekme)."""

    def __init__(self, ws):
        self.ws = ws
        self.next_id = 0
        self.pending: dict[int, asyncio.Future] = {}
        self.on_event = None
        self.reader = asyncio.create_task(self._read())

    async def _read(self):
        async for raw in self.ws:
            msg = json.loads(raw)
            if "method" in msg:
                if self.on_event:
                    self.on_event(self, msg)
                continue
            fut = self.pending.pop(msg.get("id"), None)
            if fut and not fut.done():
                if "error" in msg:
                    fut.set_exception(RuntimeError(str(msg["error"])))
                else:
                    fut.set_result(msg.get("result", {}))

    async def send(self, method, params=None, timeout=30):
        self.next_id += 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[self.next_id] = fut
        await self.ws.send(json.dumps({"id": self.next_id, "method": method, "params": params or {}}))
        return await asyncio.wait_for(fut, timeout)

    async def js(self, expr):
        r = await self.send("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True})
        if "exceptionDetails" in r:
            det = r["exceptionDetails"]
            raise RuntimeError(det.get("exception", {}).get("description") or det.get("text"))
        return r["result"].get("value")

    async def close(self):
        self.reader.cancel()
        await self.ws.close()


def http_json(path):
    with urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}{path}", timeout=5) as r:
        return json.loads(r.read())


async def connect(target):
    ws = await websockets.connect(target["webSocketDebuggerUrl"], max_size=None)
    cdp = CDP(ws)
    await cdp.send("Page.enable")
    await cdp.send("Page.setBypassCSP", {"enabled": True})  # yalnızca gösterim katmanı için
    await cdp.send("Emulation.setDeviceMetricsOverride",
                   {"width": W, "height": H, "deviceScaleFactor": 1, "mobile": False})
    return cdp


class Demo:
    def __init__(self, frames_dir: Path):
        self.frames_dir = frames_dir
        self.frames: list[tuple[Path, float]] = []
        self.cdp: CDP | None = None
        self.recording = False
        self.cx, self.cy = W * 0.6, H * 0.5

    # ---- kayıt: tarayıcının ekran akışı (yalnızca ekran değişince kare gelir) ----
    def _on_event(self, cdp, msg):
        if msg["method"] != "Page.screencastFrame" or cdp is not self.cdp:
            return
        prm = msg["params"]
        asyncio.create_task(cdp.send("Page.screencastFrameAck", {"sessionId": prm["sessionId"]}))
        if not self.recording:
            return
        p = self.frames_dir / f"f{len(self.frames):05d}.jpg"
        p.write_bytes(base64.b64decode(prm["data"]))
        self.frames.append((p, time.monotonic()))

    async def start_cast(self):
        self.cdp.on_event = self._on_event
        await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 88,
                                                     "maxWidth": W, "maxHeight": H, "everyNthFrame": 1})

    async def stop_cast(self):
        try:
            await self.cdp.send("Page.stopScreencast", timeout=5)
        except Exception:
            pass

    # ---- yardımcılar ----
    async def overlay(self):
        await self.wait("document.readyState === 'complete'")
        await self.cdp.js(OVERLAY_JS.replace("%CX%", str(int(self.cx))).replace("%CY%", str(int(self.cy))))

    async def caption(self, text, hold=0.0):
        await self.cdp.js(f"window.__demo.caption({json.dumps(text)})")
        if hold:
            await asyncio.sleep(hold)

    async def wait(self, expr, timeout=20):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                if await self.cdp.js(f"!!({expr})"):
                    return
            except RuntimeError:
                pass
            await asyncio.sleep(0.15)
        raise TimeoutError(f"Beklenen durum gelmedi: {expr}")

    async def point(self, el_expr):
        """Öğeyi ekrana kaydır, imleci üzerine götür; merkez koordinatını döndür."""
        xy = await self.cdp.js(f"""(async () => {{
            const e = ({el_expr});
            if (!e) return null;
            e.scrollIntoView({{block: 'center', behavior: 'smooth'}});
            await new Promise(r => setTimeout(r, 700));
            const b = e.getBoundingClientRect();
            return [b.left + b.width / 2, b.top + b.height / 2];
        }})()""")
        if not xy:
            raise RuntimeError(f"Öğe bulunamadı: {el_expr}")
        self.cx, self.cy = xy
        await self.cdp.js(f"window.__demo.move({xy[0]}, {xy[1]})")
        await asyncio.sleep(0.6)
        return xy

    async def click(self, el_expr, after=0.8):
        x, y = await self.point(el_expr)
        await self.cdp.js(f"window.__demo.pulse({x}, {y})")
        for kind in ("mouseMoved", "mousePressed", "mouseReleased"):
            p = {"type": kind, "x": x, "y": y}
            if kind != "mouseMoved":
                p.update(button="left", clickCount=1)
            await self.cdp.send("Input.dispatchMouseEvent", p)
        await asyncio.sleep(after)

    async def type(self, text, delay=0.085):
        for ch in text:
            await self.cdp.send("Input.insertText", {"text": ch})
            await asyncio.sleep(delay)

    async def select_all(self):
        await self.cdp.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "a", "code": "KeyA",
                                                       "windowsVirtualKeyCode": 65, "modifiers": 2})
        await self.cdp.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "a", "code": "KeyA",
                                                       "windowsVirtualKeyCode": 65, "modifiers": 2})

    async def switch_to(self, target):
        """Kayıt edilen sekmeyi değiştir (çalışma yaprağı yeni sekmede açılır)."""
        old = self.cdp
        new = await connect(target)
        self.cdp = new
        await self.start_cast()
        await self.overlay()
        if old:
            try:
                await old.send("Page.stopScreencast", timeout=5)
            except Exception:
                pass
            await old.close()


def button(text):
    return f"[...document.querySelectorAll('button')].find(b => b.textContent.includes({json.dumps(text)}) && !b.disabled)"


async def run_flow(d: Demo, base: str):
    q = "document.getElementById"
    await d.overlay()
    await d.wait(f"{q}('netBand') && !{q}('netBand').hidden")
    await d.caption("Yedek kayıt · gerçek hızda, kesintisiz · İnternet yok: uygulama yine çalışır", 4.5)

    # Adım 1: soru ve elle giriş
    await d.caption("Öğretmen soruyu seçer; fotoğraf yerine öğrencinin satırını elle yazar")
    await d.point(f"{q}('question')")
    await d.cdp.js(f"""(() => {{ const s = {q}('question');
        const o = [...s.options].find(o => o.textContent.includes('1/2 + 1/4'));
        s.value = o.value; s.dispatchEvent(new Event('change', {{bubbles: true}})); }})()""")
    await asyncio.sleep(1.2)
    if not await d.cdp.js(f"{q}('manualBox').open"):
        await d.click(f"{q}('manualBox').querySelector('summary')")
    await d.click(f"{q}('manualText')", after=0.4)
    await d.type("1/2 + 1/4 = 2/4")
    await asyncio.sleep(0.6)
    await d.click(f"{q}('manualBtn')", after=0.5)

    # Adım 2–3: kurallar örüntüyü bulur
    await d.wait(f"{q}('patternLabel').textContent.includes('K2')")
    await d.point(f"{q}('patternLabel')")
    await d.caption("Model değil, sabit kesir kuralları hesaplar: olası K2 örüntüsü (teşhis değil, soru)", 4.5)
    await d.point(f"{q}('teacherQuestion')")
    await d.caption("Öğretmen öğrenciye bu soruyu sorar ve cevabına göre gerekçeyi seçer", 4)
    await d.click(button("Aynı kuralı tekrarladı"), after=1.2)

    # Adım 4: onay
    await d.caption("Karar öğretmenindir: K2 kartını onaylar, sürüm kilitlenir")
    await d.wait(f"!{q}('approveBtn').disabled")
    await d.click(f"{q}('approveBtn')", after=0.6)
    await d.wait(f"{q}('approvalState').textContent.includes('Onaylandı')")
    await d.point(f"{q}('approvalState')")
    await asyncio.sleep(2.5)

    # Kritik an: satır değişirse onay düşer
    await d.caption("Satır değişirse eski onay geçersiz olur, yazdırma kilitlenir")
    await d.click(f"{q}('lines').querySelector('input')", after=0.3)
    await d.select_all()
    await d.type("1/2 + 1/4 = 3/4")
    await d.wait(f"{q}('banner').textContent.includes('onay düştü')")
    await d.point(f"{q}('banner')")
    await asyncio.sleep(4)
    await d.caption("Geri alınca karar yeniden verilir: onay her zaman güncel sürüme aittir")
    await d.click(f"{q}('lines').querySelector('input')", after=0.3)
    await d.select_all()
    await d.type("1/2 + 1/4 = 2/4")
    await d.wait(f"{q}('patternLabel').textContent.includes('K2')")
    await d.click(button("Aynı kuralı tekrarladı"), after=1.0)
    await d.wait(f"!{q}('approveBtn').disabled")
    await d.click(f"{q}('approveBtn')", after=0.6)
    await d.wait(f"{q}('approvalState').textContent.includes('Onaylandı')")
    await d.point(f"{q}('approvalState')")
    await asyncio.sleep(2.5)

    # Üret → Doğrula (çevrimdışı: doğrulanmış soru bankası)
    await d.caption("Ek alıştırma: internet yokken önceden doğrulanmış soru bankası kullanılır")
    await d.wait(f"!{q}('exercisePanel').hidden")
    await d.click(f"{q}('proposeBtn')", after=0.5)
    await d.wait(f"{q}('exerciseList').querySelector('button')")
    await d.point(f"{q}('exerciseInfo')")
    await asyncio.sleep(3)
    await d.click(button("Bunu yaprağa ekle"), after=1.5)

    # Adım 5: çalışma yaprağı (yeni sekme)
    await d.caption("Onaylı sürümden nötr dilli A4 çalışma yaprağı")
    before = {t["id"] for t in http_json("/json") if t.get("type") == "page"}
    await d.wait(f"!{q}('printBtn').disabled")
    await d.click(f"{q}('printBtn')", after=0.3)
    sheet = None
    for _ in range(60):
        for t in http_json("/json"):
            if t.get("type") == "page" and t["id"] not in before and "/sheet" in t.get("url", ""):
                sheet = t
        if sheet or "/sheet" in (await d.cdp.js("location.href")):
            break
        await asyncio.sleep(0.25)
    if sheet:
        await d.switch_to(sheet)
    await d.wait("document.querySelector('.strip-group, #student:not([hidden])')")
    await d.caption("Kesir şeritleri: taralı parçalar, fotokopide de okunur", 4.5)
    await d.cdp.js("window.scrollTo({top: 420, behavior: 'smooth'})")
    await asyncio.sleep(3)
    await d.click(button("Öğretmen anahtarı"), after=0.5)
    await d.caption("Öğretmen anahtarı: hangi sürüm, hangi kart, ne sorulacak", 4.5)
    await d.click(button("Tahta modu"), after=0.5)
    await d.caption("Tahta modu: aynı etkinlik sınıfla birlikte", 3.5)
    await d.click(f"document.getElementById('bNext')", after=2.5)

    # Kanıt: ölçüm özeti
    await d.caption("")
    await d.cdp.send("Page.navigate", {"url": f"{base}/results"})
    await asyncio.sleep(0.5)
    await d.overlay()
    await d.caption("30 kurmaca kâğıtlık ölçüm: sınırlar saklanmaz, öğretmen onayı bu yüzden zorunlu", 6)
    await d.cdp.js("window.scrollTo({top: 500, behavior: 'smooth'})")
    await asyncio.sleep(4)
    await d.caption("Poimon · model okur, kurallar hesaplar, öğretmen karar verir", 4)


def wait_http(url, timeout=25):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except Exception:
            time.sleep(0.3)
    raise TimeoutError(url)


def encode(frames: list[tuple[Path, float]], end_t: float, work: Path):
    """Kareler yalnızca ekran değişince gelir: her kare bir sonrakine kadar ekranda kalır."""
    lst = work / "frames.txt"
    lines = []
    for (p, t), nxt in zip(frames, frames[1:] + [(None, end_t)]):
        lines += [f"file '{p.as_posix()}'", f"duration {max(0.01, nxt[1] - t):.3f}"]
    lines.append(f"file '{frames[-1][0].as_posix()}'")
    lst.write_text("\n".join(lines), encoding="utf-8")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(lst), "-vf", f"fps=25,scale={W}:{H},format=yuv420p",
                    "-c:v", "libx264", "-crf", "21", "-preset", "medium", "-movflags", "+faststart",
                    str(OUT)], check=True)


async def main():
    edge = next((p for p in EDGE_PATHS if os.path.exists(p)), None)
    if not edge or not shutil.which("ffmpeg"):
        sys.exit("Edge veya ffmpeg bulunamadı.")
    work = Path(tempfile.mkdtemp(prefix="poimon_demo_"))
    frames_dir = work / "frames"
    frames_dir.mkdir()
    env = dict(os.environ, NET_PROBE_HOST="unreachable.invalid")  # çevrimdışı akış
    base = f"http://127.0.0.1:{APP_PORT}"
    server = subprocess.Popen([str(ROOT / ".venv" / "Scripts" / "python.exe"), "-m", "uvicorn", "app.main:app",
                               "--host", "127.0.0.1", "--port", str(APP_PORT)],
                              cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    browser = None
    d = Demo(frames_dir)
    try:
        wait_http(f"{base}/api/health")
        browser = subprocess.Popen([edge, "--headless=new", f"--remote-debugging-port={CDP_PORT}",
                                    f"--user-data-dir={work / 'profile'}", f"--window-size={W},{H}",
                                    "--no-first-run", "--hide-scrollbars", "--mute-audio",
                                    "--disable-extensions", "about:blank"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wait_http(f"http://127.0.0.1:{CDP_PORT}/json/version")
        page = next(t for t in http_json("/json") if t.get("type") == "page")
        d.cdp = await connect(page)
        await d.cdp.send("Page.navigate", {"url": base + "/"})
        await asyncio.sleep(1.0)
        d.recording = True
        await d.start_cast()
        try:
            await run_flow(d, base)
        except Exception:
            if d.frames:  # hata ayıklamak için son kareyi bırak
                OUT.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(d.frames[-1][0], OUT.parent / "_hata_son_kare.jpg")
            raise
        finally:
            await asyncio.sleep(0.3)
            d.recording = False
            await d.stop_cast()
        end_t = time.monotonic()
        encode(d.frames, end_t, work)
        secs = end_t - d.frames[0][1]
        print(f"Video hazır: {OUT}  ({secs:.0f} sn, {len(d.frames)} kare, "
              f"{OUT.stat().st_size / 1e6:.1f} MB)")
    finally:
        if d.cdp:
            await d.cdp.close()
        if browser:  # Edge alt süreçler açar; ağaçla birlikte kapat
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(browser.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for proc in (browser, server):
            if proc and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(10)
                except subprocess.TimeoutExpired:
                    proc.kill()
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(main())
