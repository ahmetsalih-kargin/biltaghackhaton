"""Bellek içi anonim oturumlar: sürüm ve onay kilidi (sahibi: Ahmet).

Kurallar (plan §4, §6):
- Satırlar her değiştiğinde version += 1; eski gerekçe, kart ve ONAY düşer.
- Onay yalnızca güncel sürüm için verilir; eski sürümle onay/yazdırma 409 Conflict.
- Gerekçe "aynı kuralı tekrarladı" değilse kişisel yaprak (K1–K3) seçilemez.
- Hiçbir şey diske yazılmaz; oturum kodu isim içeremez (A07 biçimi).
"""
import re
import threading
from dataclasses import asdict, dataclass, field

from app import cards_data, engine_bridge

SESSION_CODE_RE = re.compile(r"^[A-Z]\d{2}$")
MAX_SESSIONS = 300


class Conflict(Exception):
    """Eski sürümle işlem → 409."""

    def __init__(self, message: str, session: "Session"):
        super().__init__(message)
        self.session = session


class Invalid(Exception):
    """Geçersiz istek → 400/422."""


@dataclass
class Session:
    session_code: str
    question_expr: str
    version: int = 0
    input_channel: str = "manual"
    lines: list[str] = field(default_factory=list)
    rejected_line_count: int = 0
    diagnosis: dict = field(default_factory=dict)
    rationale_outcome: str | None = None
    approved_version: int | None = None
    selected_card: str | None = None

    @property
    def printable(self) -> bool:
        return (
            self.approved_version is not None
            and self.approved_version == self.version
            and self.selected_card in cards_data.CARDS
        )

    def public(self) -> dict:
        data = asdict(self)
        pattern = self.diagnosis.get("pattern", "BELIRSIZ")
        data["teacher_question"] = cards_data.teacher_question_for(pattern)
        data["printable"] = self.printable
        return data


_lock = threading.Lock()
_sessions: dict[str, Session] = {}


def _check_code(code: str) -> str:
    code = (code or "").strip().upper()
    if not SESSION_CODE_RE.fullmatch(code):
        raise Invalid("Geçici kod bir harf ve iki rakam olmalı (örn. A07). İsim yazılamaz.")
    return code


def _get(code: str) -> Session:
    session = _sessions.get(_check_code(code))
    if session is None:
        raise KeyError(code)
    return session


def start(code: str, question_expr: str) -> Session:
    code = _check_code(code)
    if question_expr not in cards_data.QUESTIONS:
        raise Invalid("Bu soru desteklenen soru ailesinde değil.")
    with _lock:
        if code not in _sessions and len(_sessions) >= MAX_SESSIONS:
            raise Invalid("Çok fazla açık oturum; demoyu sıfırlayın.")
        session = Session(session_code=code, question_expr=question_expr)
        session.diagnosis = engine_bridge.diagnose(question_expr, [])
        _sessions[code] = session  # Aynı kod yeniden başlarsa eski oturum tamamen silinir
        return session


def get(code: str) -> Session:
    with _lock:
        return _get(code)


def set_lines(code: str, raw_lines: list[str], input_channel: str) -> Session:
    if input_channel not in ("photo", "manual"):
        raise Invalid("input_channel photo veya manual olmalı.")
    accepted, rejected = engine_bridge.sanitize_lines(raw_lines)
    with _lock:
        s = _get(code)
        s.version += 1
        s.lines = accepted
        s.rejected_line_count = len(rejected)
        s.input_channel = input_channel
        s.diagnosis = engine_bridge.diagnose(s.question_expr, accepted)
        # Her düzenleme eski kararı düşürür
        s.rationale_outcome = None
        s.approved_version = None
        s.selected_card = None
        return s


def _require_current(s: Session, version: int, action: str) -> None:
    if version != s.version:
        raise Conflict(f"Sürüm {version} eski; güncel sürüm {s.version}. {action} yeniden yapılmalı.", s)


def set_rationale(code: str, version: int, outcome: str) -> Session:
    if outcome not in cards_data.RATIONALE_OUTCOMES:
        raise Invalid("Bilinmeyen gerekçe.")
    with _lock:
        s = _get(code)
        _require_current(s, version, "Gerekçe")
        s.rationale_outcome = outcome
        s.approved_version = None  # Gerekçe değişirse onay da yeniden verilmeli
        s.selected_card = None
        return s


def approve(code: str, version: int, card: str) -> Session:
    if card not in cards_data.CARD_CHOICES:
        raise Invalid("Kart K1, K2, K3 veya NONE olmalı.")
    with _lock:
        s = _get(code)
        _require_current(s, version, "Onay")
        if not s.lines:
            raise Invalid("Onaylanacak satır yok.")
        if s.rationale_outcome is None:
            raise Invalid("Önce öğrencinin gerekçesini kaydedin.")
        if card in cards_data.CARDS and s.rationale_outcome != "confirmed_misconception":
            raise Invalid("Gerekçe 'aynı kuralı tekrarladı' değilken kişisel çalışma yaprağı seçilemez.")
        s.approved_version = s.version
        s.selected_card = card
        return s


def printable_payload(code: str, version: int) -> dict:
    with _lock:
        s = _get(code)
        _require_current(s, version, "Yazdırma")
        if s.approved_version != s.version:
            raise Conflict("Bu sürüm onaylanmadı; yazdırma kilitli.", s)
        if s.selected_card not in cards_data.CARDS:
            raise Invalid("Bu karar için basılacak çalışma yaprağı yok.")
        card = cards_data.CARDS[s.selected_card]
        return {
            "session_code": s.session_code,
            "version": s.version,
            "card": s.selected_card,
            # Öğrenci sayfası başlığı nötr: kod • sürüm • soru başlığı
            "student_heading": f"Çalışma Yaprağı {s.selected_card} • Sürüm {s.version} • {card['student_title']}",
        }


def close(code: str) -> None:
    with _lock:
        _sessions.pop(_check_code(code), None)


def reset_all() -> int:
    with _lock:
        n = len(_sessions)
        _sessions.clear()
        return n
