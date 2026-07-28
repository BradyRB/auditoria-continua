from datetime import datetime
from typing import Any

from pydantic import Field, field_validator

from app.core.constants import FINDING_CLASSIFICATIONS, FINDING_REVIEW_STATUSES
from app.schemas.base import APIModel
from app.schemas.evidence import FindingEvidenceRead


class AuditExecutionRequest(APIModel):
    test_code: str
    parameters: dict[str, Any] = Field(default_factory=dict)


class FindingReviewUpdate(APIModel):
    """Clasificación humana de una excepción en la pantalla de resultados."""

    review_status: str | None = None
    classification: str | None = None
    reviewer_note: str | None = None

    @field_validator("review_status")
    @classmethod
    def _validate_review_status(cls, value: str | None) -> str | None:
        if value is not None and value not in FINDING_REVIEW_STATUSES:
            allowed = ", ".join(FINDING_REVIEW_STATUSES)
            raise ValueError(f"Review status must be one of: {allowed}.")
        return value

    @field_validator("classification")
    @classmethod
    def _validate_classification(cls, value: str | None) -> str | None:
        if value is not None and value not in FINDING_CLASSIFICATIONS:
            allowed = ", ".join(FINDING_CLASSIFICATIONS)
            raise ValueError(f"Classification must be one of: {allowed}.")
        return value


class FindingRead(APIModel):
    id: str
    execution_id: str
    project_id: str
    test_code: str
    record_key: str
    title: str
    reason: str
    observed_value: str | None
    expected_value: str | None
    severity: str
    confidence: str
    source_file_ids: list[str]
    evidence: dict[str, Any]
    review_status: str
    classification: str | None = None
    reviewer_note: str | None = None
    reviewed_at: datetime | None = None
    evidences: list[FindingEvidenceRead] = Field(default_factory=list)
    created_at: datetime


class AuditExecutionRead(APIModel):
    id: str
    project_id: str
    test_code: str
    status: str
    parameters: dict[str, Any]
    started_at: datetime | None
    completed_at: datetime | None
    records_analyzed: int | None
    exceptions_found: int | None
    error_message: str | None


class AuditExecutionDetail(AuditExecutionRead):
    findings: list[FindingRead] = []
