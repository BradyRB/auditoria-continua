"""Serializable result contracts specific to C-30."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from audit_rules.common.results import ExecutionStatus, SourceSummary


class C30EvidenceStrength(StrEnum):
    """Evidence classifications supported by the reconciliation."""

    CONFIRMED_NUMERIC_DIFFERENCE = "confirmed_numeric_difference"
    CONFIRMED_UNMAPPED_BALANCE = "confirmed_unmapped_balance"
    CONFIRMED_MISSING_COUNTERPART = "confirmed_missing_counterpart"
    AMBIGUOUS_MAPPING = "ambiguous_mapping"
    INSUFFICIENT_DATA = "insufficient_data"
    CUTOFF_INCOMPATIBLE = "cutoff_incompatible"
    DATA_QUALITY_EXCEPTION = "data_quality_exception"


class C30DataQualityIssue(BaseModel):
    """Aggregated financial data-quality observation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str
    category: str
    source: str
    level: str
    description: str
    affected_count: int = Field(ge=1)
    affected_amount: Decimal | None = None
    masked_record_references: tuple[str, ...] = ()
    blocking: bool
    recommended_review: str


class ToleranceUsed(BaseModel):
    """Tolerance policy applied to one comparison."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    absolute: Decimal
    relative: Decimal | None
    mode: str


class C30Finding(BaseModel):
    """One deterministic reconciliation exception."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    test_code: str
    rule_code: str
    finding_type: str
    entity_type: str
    entity_reference: str
    title: str
    neutral_description: str
    severity_suggestion: str
    evidence_strength: C30EvidenceStrength
    source_record_references: tuple[str, ...]
    accounting_dimensions: dict[str, str | None]
    observed_values: dict[str, Any]
    expected_values: dict[str, Any]
    auxiliary_balance: Decimal | None
    ledger_balance: Decimal | None
    difference_amount: Decimal | None
    difference_percentage: Decimal | None
    tolerance_used: ToleranceUsed
    cutoff_at: datetime
    source_systems: tuple[str, ...]
    mapping_reference: str | None
    review_required: bool
    deduplication_key_components: dict[str, str]


class ReconciliationSummary(BaseModel):
    """Financial control totals for a C-30 execution."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    total_subledger_received: Decimal
    total_subledger_accepted: Decimal
    total_subledger_mapped: Decimal
    total_subledger_unmapped: Decimal
    total_general_ledger: Decimal
    total_reconciled: Decimal
    net_difference: Decimal
    absolute_difference: Decimal
    reconciled_group_count: int = Field(ge=0)
    unreconciled_group_count: int = Field(ge=0)
    unmapped_record_count: int = Field(ge=0)
    ambiguous_mapping_count: int = Field(ge=0)
    currencies_evaluated: tuple[str, ...]
    dimensions_used: tuple[str, ...]


class C30AuditTestResult(BaseModel):
    """Complete backend-neutral result returned by ``run_c30``."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    test_code: str
    test_name: str
    execution_id: str
    execution_status: ExecutionStatus
    started_at: datetime
    completed_at: datetime
    cutoff_at: datetime
    records_received: int = Field(ge=0)
    records_accepted: int = Field(ge=0)
    records_rejected: int = Field(ge=0)
    records_evaluated: int = Field(ge=0)
    findings_count: int = Field(ge=0)
    findings: tuple[C30Finding, ...]
    data_quality_issues: tuple[C30DataQualityIssue, ...]
    warnings: tuple[str, ...]
    parameters_used: dict[str, Any]
    source_summaries: tuple[SourceSummary, ...]
    implementation_version: str
    reconciliation_summary: ReconciliationSummary
    classification_counts: dict[str, int]
