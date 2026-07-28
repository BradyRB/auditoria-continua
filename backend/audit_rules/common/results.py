"""Serializable output contracts shared by audit rules."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExecutionStatus(StrEnum):
    """Terminal status returned by a rule invocation."""

    COMPLETED = "completed"
    BLOCKED = "blocked"
    FAILED = "failed"


class QualityLevel(StrEnum):
    """Impact of a data-quality issue on rule execution."""

    WARNING = "warning"
    BLOCKING = "blocking"


class EvidenceStrength(StrEnum):
    """Strength of the evidence available for a classification."""

    EXPOSURE_ONLY = "exposure_only"
    CONFIRMED_POST_TERMINATION_ACTIVITY = "confirmed_post_termination_activity"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    DATA_QUALITY_EXCEPTION = "data_quality_exception"


class DataQualityIssue(BaseModel):
    """Aggregated data-quality observation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str
    category: str
    description: str
    source: str
    affected_count: int = Field(ge=1)
    record_references: tuple[str, ...] = ()
    level: QualityLevel


class SourceSummary(BaseModel):
    """Counts and lineage for one supplied source."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_name: str
    source_system: str
    schema_version: str
    source_as_of: datetime | None
    extracted_at: datetime | None
    source_timezone: str
    records_received: int = Field(ge=0)
    records_accepted: int = Field(ge=0)
    records_rejected: int = Field(ge=0)


class AuditFinding(BaseModel):
    """Backend-neutral finding occurrence returned by an audit rule."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    test_code: str
    rule_code: str
    finding_type: str
    entity_type: str
    entity_reference: str
    title: str
    description: str
    severity_suggestion: str
    evidence_strength: EvidenceStrength
    match_key_used: str
    source_record_references: tuple[str, ...]
    observed_values: dict[str, Any]
    relevant_dates: dict[str, str | None]
    source_systems: tuple[str, ...]
    review_required: bool
    deduplication_key_components: dict[str, str]


class AuditTestResult(BaseModel):
    """Complete serializable result of one rule execution."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    test_code: str
    test_name: str
    execution_id: str
    execution_status: ExecutionStatus
    started_at: datetime
    completed_at: datetime
    cutoff_at: datetime
    source_summaries: tuple[SourceSummary, ...]
    records_received: int = Field(ge=0)
    records_accepted: int = Field(ge=0)
    records_rejected: int = Field(ge=0)
    records_evaluated: int = Field(ge=0)
    findings_count: int = Field(ge=0)
    findings: tuple[AuditFinding, ...]
    data_quality_issues: tuple[DataQualityIssue, ...]
    warnings: tuple[str, ...]
    control_metrics: dict[str, int]
    parameters_used: dict[str, Any]
    implementation_version: str
