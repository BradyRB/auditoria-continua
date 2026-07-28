"""Specific output contracts for C-31."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from audit_rules.common.reconciliation.results import (
    FinancialFinding,
    FinancialQualityIssue,
)
from audit_rules.common.results import ExecutionStatus, SourceSummary


class C31ReconciliationSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_deposit_subledger_received: Decimal
    total_deposit_subledger_accepted: Decimal
    total_deposit_subledger_mapped: Decimal
    total_deposit_subledger_unmapped: Decimal
    total_general_ledger: Decimal
    total_reconciled: Decimal
    net_difference: Decimal
    absolute_difference: Decimal
    reconciled_group_count: int = Field(ge=0)
    unreconciled_group_count: int = Field(ge=0)
    unmapped_record_count: int = Field(ge=0)
    ambiguous_mapping_count: int = Field(ge=0)
    products_evaluated: tuple[str, ...]
    currencies_evaluated: tuple[str, ...]
    dimensions_used: tuple[str, ...]


class C31AuditTestResult(BaseModel):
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
    findings: tuple[FinancialFinding, ...]
    data_quality_issues: tuple[FinancialQualityIssue, ...]
    warnings: tuple[str, ...]
    parameters_used: dict[str, Any]
    source_summaries: tuple[SourceSummary, ...]
    implementation_version: str
    reconciliation_summary: C31ReconciliationSummary
    classification_counts: dict[str, int]
