from typing import Optional
from pydantic import BaseModel, Field, field_validator


class GrievanceObject(BaseModel):
    """Validated structured output produced by the LLM canonicaliser."""

    department: str = Field(..., description="Must match a seeded department code")
    category: str = Field(..., min_length=1, max_length=120)
    subcategory: Optional[str] = Field(default=None, max_length=120)
    district: Optional[str] = Field(
        default=None, description="Must match a seeded district name or LGD code"
    )
    block: Optional[str] = Field(default=None, max_length=120)
    summary: str = Field(
        ...,
        min_length=1,
        max_length=220,
        description="Neutral restatement of the redacted complaint",
    )
    field_confidence: dict[str, float] = Field(
        ...,
        description="0.0-1.0 confidence for department, category, district, block",
    )

    @field_validator("field_confidence")
    @classmethod
    def validate_confidences(cls, value: dict[str, float]) -> dict[str, float]:
        required_keys = {"department", "category", "district", "block"}
        missing = required_keys - set(value.keys())
        if missing:
            raise ValueError(f"field_confidence missing keys: {sorted(missing)}")
        for key, score in value.items():
            if not (0.0 <= float(score) <= 1.0):
                raise ValueError(
                    f"Confidence for '{key}' must be between 0.0 and 1.0, got {score}"
                )
        return {k: float(v) for k, v in value.items()}
