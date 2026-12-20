"""Bellek içi anonim oturumlar: sürüm ve onay kilidi (sahibi: Ahmet).

Kurallar (plan §4, §6):
- Satırlar her değiştiğinde version += 1; eski gerekçe, kart ve ONAY düşer.
- Onay yalnızca güncel sürüm için verilir; eski sürümle onay/yazdırma 409 Conflict.
- Gerekçe "aynı kuralı tekrarladı" değilse kişisel yaprak (K1–K8) seçilemez.
- Hiçbir şey diske yazılmaz; oturum kodu isim içeremez (A07 biçimi).
"""
import re
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field

from app import cards_data, engine_bridge, scoring, second_opinion

SESSION_CODE_RE = re.compile(r"^[A-Z][0-9]{2}$")
MAX_SESSIONS = 300


class Conflict(Exception):
    """Eski sürümle işlem → 409."""

    def __init__(self, message: str, session: "Session"):
        super().__init__(message)
        # Kilit içinde fırlatılır: anlık görüntü burada alınır (kilit dışında yarım durum okunmaz)
        self.session = session.public()


class Invalid(Exception):
    """Geçersiz istek → 400/422."""


@dataclass
class Session:
    session_code: str
    question_expr: str
    version: int = 0
    last_seen: float = field(default_factory=time.monotonic)
    input_channel: str = "manual"
    lines: list[str] = field(default_factory=list)
    rejected_line_count: int = 0
    diagnosis: dict = field(default_factory=dict)
    # Toplu soru: kâğıtta birden fazla işlem varsa soru başına teşhis; tek soruda boş kalır.
    items: list[dict] = field(default_factory=list)
    rationale_outcome: str | None = None
    approved_version: int | None = None
    selected_card: str | None = None
    photo_status: str | None = None  # Fotoğraf denendiyse sonucu (ok/unreadable/quota/...)
    exercise_proposals: list[dict] = field(default_factory=list)  # Yalnızca doğrulamadan geçenler
    proposals_version: int | None = None
    chosen_exercise: dict | None = None
    # Aynı geçici kod tekrar kullanılabilir. Bu kimlik yalnızca tek bir kâğıda aittir.
    paper_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    comparison: dict | None = None
    photo_count: int | None = None
    expected_count: int | None = None
    count_warning: str = ""
    photo_vote_count: int = 0
    photo_filtered: bool = False

    @property
    def printable(self) -> bool:
        return (
            self.approved_version is not None
            and self.approved_version == self.version
            and self.selected_card in cards_data.CARDS
        )

    def public(self) -> dict:
        data = asdict(self)
        data.pop("last_seen")
        pattern = self.diagnosis.get("candidate") or self.diagnosis.get("pattern", "BELIRSIZ")
        data["teacher_question"] = cards_data.teacher_question_for(pattern)
        data["printable"] = self.printable
        data["score"] = scoring.evaluate(self)
        if self.count_warning and data["comparison"]:
            data["comparison"]["points"] = None
            for row in data["comparison"]["rows"]:
                row["points"] = None
        if self.input_channel == "photo" and self.approved_version != self.version:
            pending = self.needs_photo_review(data["score"])
            if data["comparison"] and (pending or data["comparison"]["points"] == 100):
                data["comparison"]["points"] = None
            for row in (data["comparison"] or {}).get("rows", []):
                if row["points"] == 100:
                    row["points"] = None
            if pending:
                data["score"].update(points=None, pending_review=True)
        return data

    def needs_photo_review(self, score):
        # Aynı yanlış okuma iki değerlendirmeyi de yanıltabilir (ör. eksik payda).
        return (self.input_channel == "photo" and score["points"] is not None
                and (score["points"] == 100 or score["total"] > 1))


_lock = threading.Lock()
_sessions: dict[str, Session] = {}
# Eşit erişim sayacı: oturum kapansa da kod başına SON onaylı karar kalır (yalnızca reset siler).
# İçerik yok: yalnızca kart, giriş yolu ve fotoğraf sonucu.
_decisions: dict[str, dict] = {}
PHOTO_FAILED = {"unreadable", "quota", "unavailable", "not_configured"}


def _check_code(code: str) -> str:
    code = (code or "").strip().upper()
    if not SESSION_CODE_RE.fullmatch(code):
        raise Invalid("Geçici kod bir harf ve iki rakam olmalı (örn. A07). İsim yazılamaz.")
    return code


# Her kod için sürüm tek yönde ilerler. Eski baskı bağlantıları aynı kodla
# açılmış başka bir oturuma bağlanmaz. Bu sayaçlar öğrenci verisi içermez.
_versions: dict[str, int] = {}
IDLE_SECONDS = 60 * 60


def _expire_idle() -> None:
    cutoff = time.monotonic() - IDLE_SECONDS
    for code in [k for k, s in _sessions.items() if s.last_seen < cutoff]:
        del _sessions[code]


def expire_idle() -> None:
    with _lock:
        _expire_idle()


def _get(code: str) -> Session:
    _expire_idle()
    session = _sessions.get(_check_code(code))
    if session is None:
        raise KeyError(code)
    session.last_seen = time.monotonic()
    return session


def start(code: str, question_expr: str, photo_status: str | None = None, batch: bool = False) -> dict:
    code = _check_code(code)
    if question_expr != "auto" and question_expr not in cards_data.QUESTIONS:
        raise Invalid("Bu soru desteklenen soru ailesinde değil.")
    if photo_status is not None and photo_status not in PHOTO_FAILED | {"ok"}:
        raise Invalid("Bilinmeyen fotoğraf durumu.")
    with _lock:
        _expire_idle()
        if batch:
            # Seçim ve kayıt aynı kilitte. Kapanmış onaylı oturumların sayacını da koru.
            for letter in "TUVWXYZABCDEFGHIJKLMNOPQRS":
                for number in range(1, 100):
                    candidate = f"{letter}{number:02}"
                    if candidate not in _sessions and candidate not in _decisions:
                        code = candidate
                        break
                else:
                    continue
                break
            else:
                raise Invalid("Boş tarama kodu kalmadı.")
        if code not in _sessions and len(_sessions) >= MAX_SESSIONS:
            raise Invalid("Çok fazla açık oturum; demoyu sıfırlayın.")
        version = _versions.get(code, -1) + 1
        _versions[code] = version
        session = Session(session_code=code, version=version, question_expr=question_expr, photo_status=photo_status)
        session.diagnosis = engine_bridge.diagnose(question_expr, [])
        _sessions[code] = session
        _decisions.pop(code, None)  # Aynı kodla yeni çözüm: eski oturum ve karar tamamen silinir
        return session.public()


def get(code: str) -> dict:
    with _lock:
        return _get(code).public()


def set_lines(code: str, raw_lines: list[str], input_channel: str, version: int | None = None,
              reading_id=None, automatic=False, expected_count=None) -> dict:
    if input_channel not in ("photo", "manual"):
        raise Invalid("input_channel photo veya manual olmalı.")
    accepted, rejected = engine_bridge.sanitize_lines(raw_lines)
    with _lock:
        s = _get(code)
        if version is not None:
            _require_current(s, version, "Düzenleme")
        # Teşhis, oturum DEĞİŞMEDEN önce hesaplanır: hata olursa yarım güncelleme kalmaz.
        photo = input_channel == "photo"
        diagnosis, items = engine_bridge.diagnose_paper(
            s.question_expr, accepted, cards_data.QUESTIONS,
            automatic=bool(reading_id) or automatic or s.question_expr == "auto")
        if photo and reading_id:
            s.comparison = second_opinion.compare(reading_id, accepted, diagnosis, items)
        elif photo and (s.comparison or automatic or s.question_expr == "auto"):
            s.comparison = {"status": "edited", "points": None, "rows": []}
        else:
            s.comparison = None
        s.version += 1
        _versions[s.session_code] = s.version
        s.lines = accepted
        s.rejected_line_count = len(rejected)
        s.input_channel = input_channel
        s.diagnosis = diagnosis
        s.items = items
        if not photo or reading_id:
            s.expected_count = None
            evidence = s.comparison or {}
            s.photo_count = evidence.get("question_count")
            s.photo_vote_count = evidence.get("vote_count", 0)
            s.photo_filtered = evidence.get("filtered", False)
        if photo and not reading_id:
            s.expected_count = expected_count
        s.count_warning = scoring.check_count(s) if photo else ""
        # Her düzenleme eski kararı düşürür (sayaçtan da)
        s.rationale_outcome = None
        s.approved_version = None
        s.selected_card = None
        _clear_exercise(s)
        _decisions.pop(s.session_code, None)
        return s.public()  # Anlık görüntü kilit İÇİNDE alınır


def _clear_exercise(s: Session) -> None:
    s.exercise_proposals = []
    s.proposals_version = None
    s.chosen_exercise = None


def _require_current(s: Session, version: int, action: str) -> None:
    if version != s.version:
        raise Conflict(f"Sürüm {version} eski; güncel sürüm {s.version}. {action} yeniden yapılmalı.", s)


def set_rationale(code: str, version: int, outcome: str) -> dict:
    if outcome not in cards_data.RATIONALE_OUTCOMES:
        raise Invalid("Bilinmeyen gerekçe.")
    with _lock:
        s = _get(code)
        _require_current(s, version, "Gerekçe")
        if not s.lines:
            raise Invalid("Önce işlem satırlarını girin.")
        if s.approved_version is not None:
            s.version += 1
            _versions[s.session_code] = s.version
        s.rationale_outcome = outcome
        s.approved_version = None  # Gerekçe değişirse onay da yeniden verilmeli
        s.selected_card = None
        _clear_exercise(s)
        _decisions.pop(s.session_code, None)
        return s.public()  # Anlık görüntü kilit İÇİNDE alınır


def approve(code: str, version: int, card: str, quick: bool = False, reviewed: bool = False) -> dict:
    if card not in cards_data.CARD_CHOICES:
        raise Invalid("Geçerli bir kart seçin.")
    with _lock:
        s = _get(code)
        _require_current(s, version, "Onay")
        if not s.lines:
            raise Invalid("Onaylanacak satır yok.")
        if s.count_warning:
            raise Invalid(s.count_warning)
        score = scoring.evaluate(s)
        if not reviewed and (s.needs_photo_review(score)
                             or (s.comparison and s.comparison["status"] != "agree")):
            raise Invalid("Fotoğrafı ve matematik sonucunu karşılaştırıp kontrolü doğrulayın.")
        if quick:
            if card != "NONE" or s.rationale_outcome or s.approved_version is not None:
                raise Invalid("Hızlı onay yalnızca gerekçesiz, onaysız puanlar için geçerli.")
            if score["partial"]:
                raise Invalid(f"{score['total']} sorudan {score['excluded']} tanesi puanlanamadı; 100 üzerinden puan "
                              "verilmez. Satırları düzeltin veya ayrıntılı değerlendirmeyi kullanın.")
            if score["points"] is None:
                raise Invalid("Puanlanabilir soru yok. Satırları kontrol edin.")
        elif s.rationale_outcome is None:
            raise Invalid("Önce öğrencinin gerekçesini kaydedin.")
        if card in cards_data.CARDS and s.rationale_outcome != "confirmed_misconception":
            raise Invalid("Gerekçe 'aynı kuralı tekrarladı' değilken kişisel çalışma yaprağı seçilemez.")
        if s.selected_card != card:
            _clear_exercise(s)
        s.approved_version = s.version
        s.selected_card = card
        _decisions[s.session_code] = {
            "score": score,
            "card": card,
            "input_channel": s.input_channel,
            "photo_failed": s.photo_status in PHOTO_FAILED,
        }
        return s.public()  # Anlık görüntü kilit İÇİNDE alınır


def _require_approved_sheet(s: Session, version: int) -> None:
    _require_current(s, version, "Alıştırma")
    if s.approved_version != s.version:
        raise Conflict("Önce bu sürümün kararını onaylayın.", s)
    if s.selected_card not in cards_data.CARDS:
        raise Invalid("Alıştırma yalnızca onaylı kişisel yapraklar için önerilir.")


def exercise_context(code: str, version: int) -> tuple[str, str]:
    """Öneri istemeden önce kontrol: (kart, soru)."""
    with _lock:
        s = _get(code)
        _require_approved_sheet(s, version)
        for item in s.items:
            if item["diagnosis"].get("candidate") == s.selected_card:
                return s.selected_card, item["question_expr"]
        return s.selected_card, s.diagnosis.get("paper_question", s.question_expr)


def store_proposals(code: str, version: int, valid_proposals: list[dict], *, expected_card: str | None = None) -> dict:
    """Model çağrısı sürerken satır değiştiyse öneriler atılır (409)."""
    with _lock:
        s = _get(code)
        _require_approved_sheet(s, version)
        if expected_card is not None and s.selected_card != expected_card:
            raise Conflict("Kart değişti. Yeniden öneri alın.", s)
        s.exercise_proposals = valid_proposals
        s.proposals_version = version
        s.chosen_exercise = None
        return s.public()  # Anlık görüntü kilit İÇİNDE alınır


def choose_exercise(code: str, version: int, index: int | None) -> dict:
    with _lock:
        s = _get(code)
        _require_approved_sheet(s, version)
        if index is None:
            s.chosen_exercise = None  # Yapraktaki varsayılan soruya dön
            return s.public()
        if s.proposals_version != version or not 0 <= index < len(s.exercise_proposals):
            raise Invalid("Geçerli bir öneri seçin.")
        s.chosen_exercise = s.exercise_proposals[index]
        return s.public()  # Anlık görüntü kilit İÇİNDE alınır


def _apply_exercise(sections: list[dict], key: list[str], ex: dict) -> tuple[list[dict], list[str]]:
    """Seçilen alıştırmayı yapraktaki 'Şimdi kendin dene' bölümüne yerleştirir."""
    from fractions import Fraction

    if ex.get("operation_card"):
        section = dict(title="Şimdi kendin dene", text=f"{ex['expr']} = ____", box=True)
        return ([*sections[:2], section, *sections[3:]],
                [*key[:2], f"3. adım — {ex['expr']} = {ex['answer']}", *key[3:]])
    total = Fraction(ex["answer"])
    parts = max(ex["b"], ex["d"])
    strips = [{"parts": parts, "shaded": [], "caption": "1. şerit" if total > 1 else ""}]
    if total > 1:
        strips.append({"parts": parts, "shaded": [], "caption": "2. şerit"})
    lead = ex["context"] or f"{ex['expr']} işlemini çöz."
    new_sec = {
        "title": "Şimdi kendin dene",
        "text": f"{lead} Sonucunu nasıl bulduğunu yaz veya öğretmenine anlat.",
        "strips": strips,
        "box": True,
        "box_small": True,
    }
    sections = [new_sec if sec["title"] == "Şimdi kendin dene" else sec for sec in sections]
    key = [
        (f"3. adım (bağımsız, seçilen alıştırma): {ex['expr']} = {ex['answer']}"
         + (f" = {ex['answer_mixed']}" if ex["answer_mixed"] != ex["answer"] else "")
         + "; eşdeğer gösterimler kabul edilir.") if k.startswith("3. adım") else k
        for k in key
    ]
    return sections, key


def stats() -> dict:
    """Anonim oturum özeti (plan §3 eşitlik göstergesi). Yalnızca sayılar."""
    with _lock:
        _expire_idle()
        decided = list(_decisions.values())
        waiting_photo_failed = sum(
            1 for code, s in _sessions.items()
            if code not in _decisions and s.photo_status in PHOTO_FAILED
        )
        by_card = {k: sum(1 for d in decided if d["card"] == k) for k in cards_data.CARD_CHOICES}
        return {
            "students_with_decision": len(decided),
            "analysis": scoring.summarize([d["score"] for d in decided]),
            "personal_sheets": sum(by_card[k] for k in cards_data.CARDS),
            "by_card": by_card,
            "via_photo": sum(1 for d in decided if d["input_channel"] == "photo"),
            "via_manual": sum(1 for d in decided if d["input_channel"] == "manual"),
            "photo_failed_completed_manually": sum(1 for d in decided if d["photo_failed"]),
            "photo_failed_waiting": waiting_photo_failed,
        }


def printable_payload(code: str, version: int) -> dict:
    with _lock:
        s = _get(code)
        _require_current(s, version, "Yazdırma")
        if s.approved_version != s.version:
            raise Conflict("Bu sürüm onaylanmadı; yazdırma kilitli.", s)
        if s.selected_card not in cards_data.CARDS:
            raise Invalid("Bu karar için basılacak çalışma yaprağı yok.")
        card = cards_data.CARDS[s.selected_card]
        sheet = cards_data.SHEETS[s.selected_card]
        sections, key = sheet["sections"], sheet["teacher_key"]
        if s.chosen_exercise:
            sections, key = _apply_exercise(sections, key, s.chosen_exercise)
        return {
            "session_code": s.session_code,
            "version": s.version,
            "card": s.selected_card,
            # Öğrenci sayfası başlığı nötr: kod • sürüm • soru başlığı
            "student_heading": f"Çalışma Yaprağı {s.selected_card} • Sürüm {s.version} • {card['student_title']}",
            "student_title": card["student_title"],
            "intro": sheet["intro"],
            "sections": sections,
            # Yalnızca öğretmen sayfasında gösterilir
            "teacher": {
                "question_expr": s.diagnosis.get("paper_question", s.question_expr),
                "approved_lines": list(s.lines),
                # Toplu soru: öğretmen anahtarında soru başına sonuç (tek soruda boş)
                "items": [{"question_expr": i["question_expr"], "lines": list(i["lines"]), "label": i["label"],
                           "pattern": i["diagnosis"].get("candidate") or i["diagnosis"]["pattern"]} for i in s.items],
                "teacher_label": card["teacher_label"],
                "key": key,
                "exercise_source": (s.chosen_exercise or {}).get("source"),
                "followup": sheet.get("followup", cards_data.FOLLOWUP_QUESTION),
            },
        }


def close(code: str, version: int | None = None) -> None:
    with _lock:
        if version is not None and _check_code(code) in _sessions:
            _require_current(_sessions[_check_code(code)], version, "Kapatma")
        _sessions.pop(_check_code(code), None)


def reset_all() -> int:
    with _lock:
        second_opinion.clear()
        n = len(_sessions)
        _sessions.clear()
        _decisions.clear()
        return n
