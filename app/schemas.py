
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


DISCLAIMER = (
    "This tool provides general guidance on how urgently to seek "
    "medical care. It does not diagnose conditions and is not a "
    "substitute for a qualified healthcare professional. "
    "If you think this is an emergency, contact your local "
    "emergency services immediately."
)


class Urgency(str, Enum):
    SELF_CARE = "self_care"
    DOCTOR_VISIT = "doctor_visit"
    EMERGENCY = "emergency"


class TriageRequest(BaseModel):
    symptoms: str = Field(
        min_length=3,
        max_length=2000,
        description="Symptoms described by the user"
    )

    age: int | None = Field(
        default=None,
        ge=0,
        le=120
    )

    sex: Literal["male", "female", "other"] | None = None


class TriageAssessment(BaseModel):
    """What the LLM is allowed to produce."""

    urgency: Urgency

    reasoning: str

    red_flags_noted: list[str]

    recommended_actions: list[str]

    follow_up_questions: list[str] = Field(max_length=3)


class TriageResult(TriageAssessment):
    """What the API returns: LLM output plus fields added by our code."""

    disclaimer: str = DISCLAIMER
    decided_by: Literal["safety_rules", "llm"] = "llm"