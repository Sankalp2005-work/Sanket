from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

AllowedLanguage = Literal["auto", "hi", "en", "ur", "awadhi", "bhojpuri"]


class TextGrievanceCreate(BaseModel):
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


class CitizenVerificationRequest(BaseModel):
    choice: Literal["yes", "partially", "no"]
    note: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Optional citizen verification comment",
    )
