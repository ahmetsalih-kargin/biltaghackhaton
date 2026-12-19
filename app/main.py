"""KâğıtKöprü AI — FastAPI sunucusu (sahibi: Ahmet).

Çalıştırma (telefondan erişim için 0.0.0.0):
    .venv\\Scripts\\uvicorn app.main:app --host 0.0.0.0 --port 8000
"""
import logging
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import engine_bridge, vlm_reader
from app.schemas import ReadResponse

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("kagitkopru")

# Plan §7.1: Görsel multipart ile DEĞİL ham gövde ile alınır. Kurulu Starlette sürümü
# multipart dosyalarını 1 MB üstünde SpooledTemporaryFile ile diske yazıyor.
MAX_IMAGE_BYTES = 2 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg", "image/png"}

app = FastAPI(title="KâğıtKöprü AI", docs_url=None, redoc_url=None)


@app.middleware("http")
async def no_cache(request: Request, call_next):
    # Geliştirme sırasında telefon/tarayıcı eski JS/CSS'i göstermesin.
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    return response


def _error(status_code: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"detail": message})


@app.get("/api/health")
def health():
    return {
        "vlm_configured": vlm_reader.is_configured(),
        "model": vlm_reader._model(),
        "max_image_bytes": MAX_IMAGE_BYTES,
        "sanitizer": "stub" if engine_bridge.using_stub() else "security_guard",
    }


@app.post("/api/read", response_model=ReadResponse)
async def read_image(
    request: Request,
    request_version: int = Query(0, ge=0, description="İstemcinin istek sayacı; geç gelen eski yanıtı istemci atar."),
):
    content_type = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if content_type not in ALLOWED_TYPES:
        return _error(415, "Yalnızca image/jpeg veya image/png kabul edilir.")

    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_IMAGE_BYTES:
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
        outcome = await run_in_threadpool(vlm_reader.read_lines, bytes(buffer), content_type)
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
        resp.rejected_line_count = len(rejected)
        # Modelin kendi bayrağı ayrı tutulur (§7.2 ölçümü için); filtre sonucu rejected_line_count'ta.
        resp.non_math_text_detected = outcome.result.non_math_text_detected

    # Logda yalnızca sayılar: görsel, satır içeriği veya isim YOK.
    log.info(
        "read status=%s bytes=%d lines=%d rejected=%d ms=%d",
        resp.status, image_bytes, len(resp.lines), resp.rejected_line_count, resp.elapsed_ms,
    )
    return resp


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")
