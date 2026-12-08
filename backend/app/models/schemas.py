from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

AllowedLanguage = Literal["auto", "hi", "en", "ur", "awadhi", "bhojpuri"]


# Where a web filing came from (QR poster, installed app): counted on the loop-health page.
FilingSource = Literal["web", "qr", "pwa"]

class ContactFields(BaseModel):
    """Optional mobile number for a receipt and updates (web form or CSC helper).

    Stored encrypted, never in the complaint text. Linked unverified until the citizen
    proves the number (OTP, a WhatsApp message or a call from it).
    """

    contact_phone: Optional[str] = Field(default=None, max_length=20)
    contact_consent: bool = Field(
        default=False, description="Citizen agrees to receive the receipt and updates on this number"
    )
    callback_consent: bool = Field(default=False, description="Consent to one call after filing")
    assisted: bool = Field(default=False, description="Filed by a CSC operator or helper for the citizen")
    source: Optional[FilingSource] = Field(
        default=None, description="Where the filer came from: a QR poster, the installed app, or the web site"
    )

    @field_validator("contact_phone")
    @classmethod
    def validate_contact_phone(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not value.strip():
            return None
        from app.services.contact_vault import InvalidPhoneError, normalise_indian_mobile

        try:
            return normalise_indian_mobile(value)
        except InvalidPhoneError as exc:
            raise ValueError(str(exc)) from exc

    @model_validator(mode="after")
    def _consent_needed(self) -> "ContactFields":
        if self.contact_phone and not self.contact_consent:
            raise ValueError("Tick the consent box to get the receipt and updates on this number.")
        if self.callback_consent and not self.contact_phone:
            raise ValueError("Enter a mobile number to request a filing call.")
        return self


class TextGrievanceCreate(ContactFields):
    text: str = Field(..., description="Citizen grievance text (1 to 5000 characters)")
    language: Optional[AllowedLanguage] = Field(
        default="auto",
        description="Optional language code; 'auto' triggers script detection",
    )

    @field_validator("text")
    @classmethod
    def validate_text_non_empty_and_bounded(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Grievance text cannot be empty or whitespace only.")
        if len(stripped) > 5000:
            raise ValueError("Grievance text must not exceed 5000 characters.")
        return stripped


class VoiceTranscriptCreate(ContactFields):
    """A voice complaint transcribed in the citizen's browser (Web Speech API).

    The citizen sees the transcript, may correct it, and submits it. No audio reaches
    the server.
    """

    transcript: str = Field(..., description="Transcript shown to and submitted by the citizen")
    confidence: Optional[float] = Field(
        default=None, ge=0.0, le=1.0, description="Recogniser confidence, if the browser reports one"
    )
    edited: bool = Field(default=False, description="True if the citizen corrected the transcript")
    language_hint: Literal["auto", "hi", "awadhi", "bhojpuri", "en"] = "auto"
    engine: str = Field(default="browser-web-speech", max_length=64)

    @field_validator("transcript")
    @classmethod
    def validate_transcript(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Transcript cannot be empty.")
        if len(stripped) > 5000:
            raise ValueError("Transcript must not exceed 5000 characters.")
        return stripped


class GrievanceCreateResponse(BaseModel):
    ticket_id: str
    grievance_id: int
    status: str
    detected_language: str
    redacted_text: Optional[str] = None
    transcription_confidence: Optional[float] = None
    evidence_tags: Optional[list[str]] = None
    tag_confidence: Optional[float] = None
    abstention_reason: Optional[str] = None
    # The ticket as digits only, for the phone line keypad (see services/phone_code.py).
    phone_code: Optional[str] = None
    # Set when the complaint mentions a threat to someone's safety: show the 112 advice.
    safety_alert: Optional[str] = None
    contact_linked: Optional[str] = None  # masked number the receipt went to
    callback_status: Optional[str] = None
    # Lets the filer read this one complaint back (X-Receipt-Token), see app/core/access.py.
    receipt_token: Optional[str] = None

    @model_validator(mode="after")
    def _fill_derived(self) -> "GrievanceCreateResponse":
        if self.phone_code is None:
            from app.services.phone_code import phone_code

            self.phone_code = phone_code(self.ticket_id)
        if self.receipt_token is None:
            from app.core.access import receipt_token

            self.receipt_token = receipt_token(self.grievance_id)
        if self.safety_alert is None and self.redacted_text:
            from app.services.urgency_model import SAFETY_ADVICE_EN, SAFETY_ADVICE_HI, safety_signals

            if safety_signals(self.redacted_text):
                self.safety_alert = f"{SAFETY_ADVICE_HI} {SAFETY_ADVICE_EN}"
        return self


class GrievanceDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: str
    raw_text_redacted: str
    input_mode: str
    language: str
    domain: str = "jansunwai_1076"
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    department_code: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    district_id: Optional[int] = None
    district_name: Optional[str] = None
    block_id: Optional[int] = None
    block_name: Optional[str] = None
    urgency_score: Optional[int] = None
    sla_days: Optional[int] = None
    transcription_confidence: Optional[float] = None
    evidence_tags: Optional[list[str]] = None
    tag_confidence: Optional[float] = None
    status: str
    overall_confidence: Optional[float] = None
    cluster_id: Optional[int] = None
    duplicate_count: Optional[int] = None
    routing_reason: Optional[str] = None
    processing_stage: Literal[
        "processing", "canonicalised", "needs_manual_classification"
    ] = "processing"
    field_confidences: dict[str, float] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class GrievanceListItem(BaseModel):
    id: int
    ticket_id: str
    snippet: str
    input_mode: str
    language: str
    domain: str = "jansunwai_1076"
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    department_code: Optional[str] = None
    district_id: Optional[int] = None
    district_name: Optional[str] = None
    category: Optional[str] = None
    urgency_score: Optional[int] = None
    sla_days: Optional[int] = None
    overall_confidence: Optional[float] = None
    cluster_id: Optional[int] = None
    duplicate_count: Optional[int] = None
    status: str
    created_at: datetime


class GrievanceListResponse(BaseModel):
    items: list[GrievanceListItem]
    total: int
    limit: int
    offset: int


class GrievanceOverrideRequest(BaseModel):
    new_department_id: int
    new_district_id: Optional[int] = None
    reason: str = Field(..., description="Mandatory non-empty reason for override")
    officer_id: Optional[str] = Field(
        default="officer_1076_mvp",
        description="MVP officer identifier (not full RBAC auth)",
    )

    @field_validator("reason")
    @classmethod
    def validate_reason_non_empty(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 5:
            raise ValueError(
                "Override reason is mandatory and must be at least 5 non-whitespace characters."
            )
        if len(stripped) > 1000:
            raise ValueError("Override reason must not exceed 1000 characters.")
        return stripped


class AuditLogEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    grievance_id: int
    action: str
    actor: str
    model_version: Optional[str] = None
    confidence_at_action: Optional[float] = None
    reason: str
    created_at: datetime


class DepartmentOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    domain: str


class DistrictOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    lgd_code: str


class FilterMetaResponse(BaseModel):
    active_domain: str
    departments: list[DepartmentOption]
    districts: list[DistrictOption]
