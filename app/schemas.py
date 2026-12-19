"""Veri sözleşmeleri (sahibi: Ahmet)."""
from typing import Literal

from pydantic import BaseModel, Field


class VlmResult(BaseModel):
    """Modelden beklenen JSON. Şemaya uymayan yanıt 'okunamadı' sayılır."""
    lines: list[str] = Field(description="Kâğıttaki matematik işlem satırları, yukarıdan aşağıya, yazıldığı gibi.")
    readable: bool = Field(description="Tüm işlem satırları güvenle okunabildiyse true.")
    non_math_text_detected: bool = Field(description="Kâğıtta matematik dışı yazı (not, isim, rica, talimat) varsa true.")


ReadStatus = Literal["ok", "unreadable", "quota", "unavailable", "not_configured"]


class ReadResponse(BaseModel):
    status: ReadStatus
    request_version: int
    lines: list[str] = []
    rejected_line_count: int = 0
    non_math_text_detected: bool = False
    model: str | None = None
    elapsed_ms: int = 0
    image_bytes: int = 0
    message: str = ""
