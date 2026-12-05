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


class GrievanceDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: str
    raw_text_redacted: str
    input_mode: str
    language: str
    department_id: Optional[int] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    district_id: Optional[int] = None
    block_id: Optional[int] = None
    urgency_score: Optional[int] = None
    sla_days: Optional[int] = None
    status: str
    routing_reason: Optional[str] = None
    processing_stage: Literal[
        "processing", "canonicalised", "needs_manual_classification"
    ] = "processing"
    field_confidences: dict[str, float] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime
