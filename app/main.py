"""KâğıtKöprü AI — FastAPI sunucusu (sahibi: Ahmet).

Çalıştırma (telefondan erişim için 0.0.0.0):
    .venv\\Scripts\\uvicorn app.main:app --host 0.0.0.0 --port 8000
"""
import asyncio
from contextlib import asynccontextmanager, suppress
import logging
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")  # Modüller içe aktarılmadan ÖNCE (access.py ACCESS_PIN'i açılışta okur)

from fastapi import FastAPI, Query, Request  # noqa: E402
from fastapi.exceptions import RequestValidationError
from fastapi.concurrency import run_in_threadpool  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from app import (access, cards_data, engine_bridge, exercise_gen, netcheck, results,  # noqa: E402
                 second_opinion, session_store, timing, vlm_reader)
from app.schemas import (Approval, ExerciseChoice, ExerciseRequest, LinesUpdate, PinRequest,  # noqa: E402
                         RationaleUpdate, ReadResponse, StartSession, TimingRecord)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("kagitkopru")


class _ProactorResetFilter(logging.Filter):
    """Windows'ta istemci (ör. iPhone Safari) bağlantıyı sert kapatınca asyncio'nun bastığı
    zararsız `_call_connection_lost` / ConnectionResetError izlerini gizler. İstek zaten
    tamamlanmıştır; uygulama etkilenmez. Diğer asyncio hataları olduğu gibi görünür."""

    def filter(self, record: logging.LogRecord) -> bool:
        exc = record.exc_info[1] if record.exc_info else None
        return not (isinstance(exc, ConnectionResetError)
                    and "_call_connection_lost" in record.getMessage())


logging.getLogger("asyncio").addFilter(_ProactorResetFilter())

# Plan §7.1: Görsel multipart ile DEĞİL ham gövde ile alınır. Kurulu Starlette sürümü
# multipart dosyalarını 1 MB üstünde SpooledTemporaryFile ile diske yazıyor.
MAX_IMAGE_BYTES = 2 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg", "image/png"}

# Konum/cihaz bilgisi taşıyabilen üstveri imzaları. Tarayıcı bunları zaten siler
# (static/app.js stripJpegMetadata); bu kontrol API'ye doğrudan gönderilen görseller için.
_JPEG_META_MARKERS = (
    b"Exif\x00\x00",                    # APP1 Exif (GPS IFD dahil)
    b"http://ns.adobe.com/xap/1.0/",    # APP1 XMP (exif:GPSLatitude taşıyabilir)
    b"<x:xmpmeta",                      # XMP paketi
    b"Photoshop 3.0\x00",               # APP13 IPTC (konum, kişi alanları)
)
_PNG_META_KEYWORDS = (b"XML:com.adobe.xmp", b"Raw profile type")  # XMP / Exif taşıyan metin blokları


def _has_location_metadata(buffer: bytes | bytearray, content_type: str) -> bool:
    if content_type == "image/png":
        pos = 8  # imzadan sonra: [uzunluk 4][tür 4][veri][crc 4]
        while pos + 8 <= len(buffer):
            length = int.from_bytes(buffer[pos:pos + 4], "big")
            ctype = bytes(buffer[pos + 4:pos + 8])
            data = buffer[pos + 8:pos + 8 + min(length, 64)]
            if ctype == b"eXIf":
                return True
            if ctype in (b"tEXt", b"iTXt", b"zTXt") and bytes(data).startswith(_PNG_META_KEYWORDS):
                return True
            if ctype == b"IEND" or length > len(buffer):
                break
            pos += 12 + length
        return b"eXIf" in buffer or b"<x:xmpmeta" in buffer  # bozuk yapıya karşı ikinci kontrol
    return any(marker in buffer for marker in _JPEG_META_MARKERS)

async def _cleanup_sessions():
    while True:
        await asyncio.sleep(60)
        session_store.expire_idle()


@asynccontextmanager
async def lifespan(app):
    cleanup = asyncio.create_task(_cleanup_sessions())
    try:
        yield
    finally:
        cleanup.cancel()
        with suppress(asyncio.CancelledError):
            await cleanup
        await run_in_threadpool(vlm_reader.close_client)


# Belgeleme uçları kapalı: /docs, /redoc ve uç nokta listesini veren /openapi.json.
app = FastAPI(title="KâğıtKöprü AI", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


# Host kontrolü, CSRF başlığı, LAN PIN'i, no-store (app/access.py)
app.middleware("http")(access.guard)



@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError):
    # FastAPI varsayılan ayrıntılarında kullanıcının girdisi de bulunabilir.
    return _error(422, "Girdi biçimini kontrol edin. En fazla 20 satır ve satır başına 80 karakter kullanın.")


def _error(status_code: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"detail": message})


@app.get("/pin")
def pin_page():
    return FileResponse(ROOT / "static" / "pin.html")


@app.post("/api/pin")
def submit_pin(request: Request, body: PinRequest):
    ok, message = access.check_pin(request, body.pin)
    if not ok:
        return _error(429 if "deneme" in message else 401, message)
    response = JSONResponse(content={"ok": True})
    access.set_auth_cookie(response, request)
    return response


@app.get("/api/health")
def health(request: Request, probe: bool = False):
    # probe=1: Gemini sunucusuna TCP yoklaması (API çağrısı yok, kota harcamaz)
    return {
        # PIN yalnızca dizüstünün kendi ekranına gösterilir
        "access_pin": access.current_pin() if access.is_loopback(request) else None,
        "internet": netcheck.internet_ok() if probe else None,
        "vlm_configured": vlm_reader.is_configured(),
        "model": vlm_reader._model(),
        "max_image_bytes": MAX_IMAGE_BYTES,
        "sanitizer": "stub" if engine_bridge.using_stub() else "security_guard",
    }


@app.post("/api/read", response_model=ReadResponse)
async def read_image(
    request: Request,
    sign_check: bool = False,
    request_version: int = Query(0, ge=0, description="İstemcinin istek sayacı; geç gelen eski yanıtı istemci atar."),
):
    content_type = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if content_type not in ALLOWED_TYPES:
        return _error(415, "Yalnızca image/jpeg veya image/png kabul edilir.")

    declared = request.headers.get("content-length")
    if declared and (not declared.isascii() or not declared.isdigit() or len(declared) > 12):
        return _error(400, "Görsel boyutu geçersiz.")
    if declared and int(declared) > MAX_IMAGE_BYTES:
        return _error(413, "Görsel çok büyük. Tarayıcıda küçültülmüş görsel gönderin.")

    # Gövdeyi parça parça belleğe al; sınır aşılırsa hemen bırak (diske hiçbir şey yazılmaz).
    buffer = bytearray()
    async for chunk in request.stream():
        buffer.extend(chunk)
        if len(buffer) > MAX_IMAGE_BYTES:
            buffer.clear()
            return _error(413, "Görsel çok büyük. Tarayıcıda küçültülmüş görsel gönderin.")
    if not buffer:
        return _error(400, "Boş görsel.")

    image_bytes = len(buffer)
    try:
        signature = b"\xff\xd8\xff" if content_type == "image/jpeg" else b"\x89PNG\r\n\x1a\n"
        if not buffer.startswith(signature):
            return _error(415, "Dosya biçimi görsel türüne uymuyor.")
        if _has_location_metadata(buffer, content_type):
            return _error(400, "Konum bilgisi içerebilen görseli uygulamadan yeniden seçin.")
        reader = vlm_reader.read_lines if sign_check else vlm_reader.read_with_review
        outcome = await run_in_threadpool(reader, bytes(buffer), content_type)
    finally:
        buffer.clear()  # Görsel referansını bırak

    resp = ReadResponse(
        status=outcome.status,
        request_version=request_version,
        model=outcome.model,
        elapsed_ms=outcome.elapsed_ms,
        image_bytes=image_bytes,
        message=outcome.message,
    )
    if outcome.result is not None:
        accepted, rejected = engine_bridge.sanitize_lines(outcome.result.lines)
        resp.lines = accepted
        if not accepted and resp.status == "ok":
            resp.status = "unreadable"
        resp.rejected_line_count = len(rejected)
        if resp.status == "ok":
            resp.reading_id = second_opinion.remember(
                accepted, getattr(outcome.result, "suggestions", []), rejected,
                "symbol" if sign_check else outcome.verification,
                getattr(outcome.result, "question_count", None))
        # Modelin kendi bayrağı ayrı tutulur (§7.2 ölçümü için); filtre sonucu rejected_line_count'ta.
        resp.non_math_text_detected = outcome.result.non_math_text_detected

    # Logda yalnızca sayılar: görsel, satır içeriği veya isim YOK.
    log.info(
        "read status=%s bytes=%d lines=%d rejected=%d ms=%d",
        resp.status, image_bytes, len(resp.lines), resp.rejected_line_count, resp.elapsed_ms,
    )
    return resp


# ---------- Oturum, sürüm ve onay kilidi (A5) ----------

def _session_call(fn, *args, **kwargs):
    """session_store fonksiyonları kilit içinde alınmış anlık görüntü (dict) döndürür."""
    try:
        return fn(*args, **kwargs)
    except session_store.Conflict as exc:
        return JSONResponse(status_code=409, content={"detail": str(exc), "session": exc.session})
    except session_store.Invalid as exc:
        return _error(400, str(exc))
    except KeyError:
        return _error(404, "Oturum bulunamadı; çözümü yeniden başlatın.")


@app.get("/api/config")
def config():
    return {
        "questions": cards_data.QUESTIONS,
        "rationale_outcomes": cards_data.RATIONALE_OUTCOMES,
        "cards": {k: {"teacher_label": v["teacher_label"], "student_title": v["student_title"]}
                  for k, v in cards_data.CARDS.items()},
    }


@app.post("/api/session")
def start_session(body: StartSession):
    return _session_call(session_store.start, body.session_code, body.question_expr, body.photo_status, body.batch)


@app.get("/api/stats")
def stats():
    return session_store.stats()


@app.get("/api/session/{code}")
def get_session(code: str):
    return _session_call(session_store.get, code)


@app.put("/api/session/{code}/lines")
def update_lines(code: str, body: LinesUpdate):
    result = _session_call(session_store.set_lines, code, body.lines, body.input_channel, body.version,
                           body.reading_id, body.automatic or body.input_channel == "photo", body.expected_count)
    if isinstance(result, dict):
        log.info("lines session=%s version=%d lines=%d pattern=%s",
                 result["session_code"], result["version"], len(result["lines"]), result["diagnosis"]["pattern"])
    return result


@app.post("/api/session/{code}/rationale")
def set_rationale(code: str, body: RationaleUpdate):
    return _session_call(session_store.set_rationale, code, body.version, body.outcome)


@app.post("/api/session/{code}/approve")
def approve(code: str, body: Approval):
    result = _session_call(session_store.approve, code, body.version, body.card, body.quick, body.reviewed)
    if isinstance(result, dict):
        log.info("approve session=%s version=%d card=%s", result["session_code"], result["version"], result["selected_card"])
    return result


@app.post("/api/session/{code}/exercises")
async def propose_exercises(code: str, body: ExerciseRequest):
    """Üret → Doğrula: model önerir, kurallar doğrular, cevabı Fraction hesaplar."""
    try:
        card, question = session_store.exercise_context(code, body.version)
    except session_store.Conflict as exc:
        return JSONResponse(status_code=409, content={"detail": str(exc), "session": exc.session})
    except session_store.Invalid as exc:
        return _error(400, str(exc))
    except KeyError:
        return _error(404, "Oturum bulunamadı.")

    result = await run_in_threadpool(exercise_gen.propose, card, code.upper(), question)
    valid = [p for p in result["proposals"] if p["valid"]]
    stored = _session_call(session_store.store_proposals, code, body.version, valid, expected_card=card)
    if not isinstance(stored, dict):
        return stored  # Model çalışırken satır değişti → 409; öneriler atıldı
    # Arayüz elenen önerileri de görsün (demo: "biri doğrulamadan geçmedi"); seçim yalnızca geçenlerden.
    return {**result, "session": stored}


@app.post("/api/session/{code}/exercise-choice")
def choose_exercise(code: str, body: ExerciseChoice):
    return _session_call(session_store.choose_exercise, code, body.version, body.index)


@app.get("/api/session/{code}/print")
def print_sheet(code: str, version: int = Query(..., ge=0)):
    try:
        return session_store.printable_payload(code, version)
    except session_store.Conflict as exc:
        log.info("print BLOCKED session=%s requested=%d current=%d",
                 exc.session["session_code"], version, exc.session["version"])
        return JSONResponse(status_code=409, content={"detail": str(exc), "session": exc.session})
    except session_store.Invalid as exc:
        return _error(400, str(exc))
    except KeyError:
        return _error(404, "Oturum bulunamadı.")


@app.delete("/api/session/{code}")
def close_session(code: str, version: int | None = None):
    try:
        session_store.close(code, version)
    except session_store.Conflict:
        return _error(409, "Oturum değişti.")
    except session_store.Invalid as exc:
        return _error(400, str(exc))
    return {"closed": True}


# ---------- A9: süre ölçümü ----------

@app.post("/api/timing")
def record_timing(body: TimingRecord):
    if not session_store.SESSION_CODE_RE.fullmatch(body.session_code.upper()):
        return _error(400, "Geçersiz oturum kodu.")
    try:
        row = timing.record(body.model_dump())
    except ValueError as exc:
        return _error(400, str(exc))
    log.info("timing paper=%s channel=%s total_ms=%s", row["paper_id"], row["channel"], row["total_ms"])
    return {"row": row, "summary": timing.summary()}


@app.get("/api/timing/summary")
def timing_summary():
    return timing.summary()


@app.get("/api/timing/order/{paper_id}")
def timing_order(paper_id: str):
    paper = paper_id.upper()
    if not timing.PAPER_RE.fullmatch(paper):
        return _error(400, "Kâğıt numarası P01–P99 biçiminde olmalı.")
    return {"paper_id": paper, "order_scheme": timing.order_for(paper)}


@app.get("/api/results")
def results_summary():
    return results.collect()


@app.post("/api/reset")
def reset_demo():
    return {"cleared_sessions": session_store.reset_all()}


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/results")
def results_page():
    return FileResponse(ROOT / "static" / "results.html")


@app.get("/sheet")
def sheet_page():
    # Sayfa kabuktur; içerik /api/session/{code}/print üzerinden kilit kontrolüyle gelir.
    return FileResponse(ROOT / "static" / "sheet.html")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    # Tarayıcılar bu yolu kendiliğinden ister; 404 yerine marka simgesi (PNG) döner.
    return FileResponse(ROOT / "static" / "brand" / "favicon-32.png", media_type="image/png")
