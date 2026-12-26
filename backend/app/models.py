from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


DecisionStatus = Literal["ACCEPT", "SEND_FOR_REVIEW", "ABSTAIN"]


class ExtractedField(BaseModel):
    value: str | None = None
    page_number: int | None
    confidence: float = Field(ge=0, le=1)
    source_bbox: list[float] | None = None
    pass1_match: bool
    pass2_match: bool
    decision_status: DecisionStatus


class RuleOutcome(BaseModel):
    rule_id: str
    passed: bool
    status: DecisionStatus
    explanation: str


class FieldEvidence(BaseModel):
    page_number: int = Field(ge=1)
    confidence: float = Field(ge=0, le=1)
    source_bbox: list[float] | None = Field(default=None, min_length=4, max_length=4)


class ClaimData(BaseModel):
    claim_type: str = "family_pension"
    claimant_name: str | None = None
    relationship: str | None = None
    claim_date: str | None = None
    deceased_name: str | None = None
    death_date: str | None = None
    registration_number: str | None = None
    dob: str | None = None
    ppo_number: str | None = None
    pension_amount: str | None = None
    account_number: str | None = None
    ifsc: str | None = None
    raw_ocr: str = ""
    evidence: dict[str, FieldEvidence] = Field(default_factory=dict)


class ExtractionResult(BaseModel):
    documents: list[str] = Field(default_factory=list)
    claim: ClaimData


class CaseCreate(BaseModel):
    case_id: str
    documents: dict[str, str]
    expected_status: DecisionStatus | None = None


class Case(BaseModel):
    id: str
    owner_id: str
    status: DecisionStatus
    possible_duplicate_upload: bool = False
    risk_level: Literal["low", "medium", "high"]
    fields: dict[str, ExtractedField]
    rules: list[RuleOutcome]
    pass1: ClaimData
    pass2: ClaimData
    documents: list[str]
    blur_variance: float
    skew_angle: float
    prompt_injection: bool
    model_version: str
    prompt_version: str
    rule_version: str
    created_at: datetime
    audit: list[dict]


class ReviewRequest(BaseModel):
    reviewer_id: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=3, max_length=1000)
    new_value: DecisionStatus
    action: Literal["DECISION", "REQUEST_REUPLOAD"] = "DECISION"


class AssistantRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)

