"""SANKET Sahayak API: the citizen's 24x7 AI helpline for one complaint.

Public like /track: the ticket number is the only key and nothing returned contains the
complaint text or personal data. Speech recognition and synthesis run in the browser; these
endpoints exchange text only.
"""

from typing import Literal, Optional

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.api.resolution import _get_by_ticket
from app.core.config import get_settings
from app.core.db import get_db
from app.models import AuditLog
from app.services import otp, sahayak

router = APIRouter(prefix="/sahayak", tags=["sahayak"])


class SahayakStart(BaseModel):
    ticket_id: str
    greeting: str
    language: str = "hi"
    engine: str
    suggestions: dict[str, list[str]]
    stage_hi: str
    stage_en: str
    department_name: Optional[str]
    district: Optional[str]
    category: Optional[str]
    due_on_hi: Optional[str]
    due_on_en: Optional[str]
    overdue: bool


class HistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., max_length=1000)


class SahayakTurnRequest(BaseModel):
    message: str
    history: list[HistoryTurn] = Field(default_factory=list, max_length=20)

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Message cannot be empty.")
        if len(stripped) > 500:
            raise ValueError("Message must not exceed 500 characters.")
        return stripped


class SahayakTurnResponse(BaseModel):
    reply: str
    language: str
    intent: str
    engine: str
    note_added: bool
    note_blocked: bool = False


def _engine_label() -> str:
    client = sahayak.get_llm_client()
    return getattr(client, "model_version", "llm") if getattr(client, "is_configured", False) else "offline"


@router.post("/{ticket_id}/start", response_model=SahayakStart)
def start_call(
    ticket_id: str, db: Session = Depends(get_db), language: Literal["hi", "en"] = "hi"
) -> SahayakStart:
    """Open a conversation: the spoken greeting and what the assistant knows (no PII)."""
    grievance = _get_by_ticket(db, ticket_id)
    facts = sahayak.ticket_facts(db, grievance)
    db.add(
        AuditLog(
            grievance_id=grievance.id,
            action="sahayak_call_started",
            actor="citizen",
            reason="Citizen opened the SANKET Sahayak voice assistant for this complaint.",
        )
    )
    db.commit()
    return SahayakStart(
        ticket_id=facts["ticket_id"],
        greeting=sahayak.greeting(facts, language=language),
        language=language,
        engine=_engine_label(),
        suggestions=sahayak.SUGGESTIONS,
        stage_hi=facts["stage_hi"],
        stage_en=facts["stage_en"],
        department_name=facts["department_name"],
        district=facts["district"],
        category=facts["category"],
        due_on_hi=facts["due_on_hi"],
        due_on_en=facts["due_on_en"],
        overdue=facts["overdue"],
    )


@router.post("/{ticket_id}/turn", response_model=SahayakTurnResponse)
def take_turn(
    ticket_id: str,
    payload: SahayakTurnRequest,
    db: Session = Depends(get_db),
    x_citizen_token: Optional[str] = Header(default=None),
) -> SahayakTurnResponse:
    """One citizen utterance in, one spoken reply out.

    Questions are open to anyone with the ticket number. Adding details to the complaint
    needs a verified number when CITIZEN_OTP_REQUIRED is on.
    """
    grievance = _get_by_ticket(db, ticket_id)
    allow_notes = not get_settings().citizen_otp_required or otp.check_token(x_citizen_token, grievance.id)
    turn = sahayak.converse(
        db,
        grievance,
        payload.message,
        history=[h.model_dump() for h in payload.history],
        allow_notes=allow_notes,
    )
    return SahayakTurnResponse(
        reply=turn.reply,
        language=turn.language,
        intent=turn.intent,
        engine=turn.engine,
        note_added=turn.note_added,
        note_blocked=turn.note_blocked,
    )
