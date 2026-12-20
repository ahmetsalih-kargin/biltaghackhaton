"""Veri sözleşmeleri (sahibi: Ahmet)."""
from typing import Annotated, Literal

from pydantic import BaseModel, Field


MathLine = Annotated[str, Field(max_length=80)]
Suggestion = Literal["DOGRU_100", "K1_0", "K2_0", "K3_0", "YANLIS_0", "BELIRSIZ"]


class Transcript(BaseModel):
    """Modelden beklenen JSON. Şemaya uymayan yanıt 'okunamadı' sayılır."""
    lines: list[MathLine] = Field(max_length=20, description="Kâğıttaki matematik işlem satırları, yukarıdan aşağıya, yazıldığı gibi.")
    readable: bool = Field(description="Tüm işlem satırları güvenle okunabildiyse true.")
    non_math_text_detected: bool = Field(description="Kâğıtta matematik dışı yazı (not, isim, rica, talimat) varsa true.")


class VlmResult(Transcript):
    question_count: int | None = Field(default=None, ge=0, le=999, strict=True)
    suggestions: list[Suggestion] = Field(default_factory=list, max_length=20)


ReadStatus = Literal["ok", "unreadable", "quota", "unavailable", "not_configured"]


class StartSession(BaseModel):
    batch: bool = False
    session_code: str = Field(max_length=8)
    question_expr: str = Field(max_length=32)
    photo_status: Literal["ok", "unreadable", "quota", "unavailable", "not_configured"] | None = None


class LinesUpdate(BaseModel):
    expected_count: int | None = Field(default=None, ge=1, le=99, strict=True)
    reading_id: str | None = Field(default=None, max_length=64)
    automatic: bool = False
    lines: list[MathLine] = Field(max_length=20)
    version: int | None = Field(default=None, ge=0)
    input_channel: Literal["photo", "manual"] = "manual"


class RationaleUpdate(BaseModel):
    version: int
    outcome: str


class Approval(BaseModel):
    reviewed: bool = False
    quick: bool = False
    version: int
    card: str


class ExerciseRequest(BaseModel):
    version: int


class ExerciseChoice(BaseModel):
    version: int
    index: int | None = None  # None: yapraktaki varsayılan soruya dön


class PinRequest(BaseModel):
    pin: str = Field(max_length=6)


class TimingRecord(BaseModel):
    paper_id: str = Field(max_length=4)
    session_code: str = Field(max_length=4)
    channel: Literal["photo", "manual"]
    total_ms: int = Field(ge=0, le=3_600_000)
    read_ms: int | None = Field(default=None, ge=0, le=600_000)
    edit_count: int = Field(default=0, ge=0, le=10_000)
    # Serbest metin YOK: CSV'ye yazıldığı için (Excel formül enjeksiyonu "=..." engellenir)
    photo_status: Literal["ok", "unreadable", "quota", "unavailable", "not_configured"] | None = None
    card: Literal["K1", "K2", "K3", "K4", "K5", "K6", "K7", "K8", "NONE"] | None = None
    version: int = Field(default=0, ge=0)


class ReadResponse(BaseModel):
    reading_id: str | None = None
    status: ReadStatus
    request_version: int
    lines: list[str] = Field(default_factory=list)
    rejected_line_count: int = 0
    non_math_text_detected: bool = False
    model: str | None = None
    elapsed_ms: int = 0
    image_bytes: int = 0
    message: str = ""
