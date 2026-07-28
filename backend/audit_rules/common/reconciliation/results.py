"""Shared output components for C-31 and C-32."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class FinancialEvidenceStrength(StrEnum):
    """Neutral strength labels for financial reconciliation evidence."""

    CONFIRMED_NUMERIC_DIFFERENCE = "confirmed_numeric_difference"
    CONFIRMED_UNMAPPED_BALANCE = "confirmed_unmapped_balance"
    CONFIRMED_MISSING_COUNTERPART = "confirmed_missing_counterpart"
    AMBIGUOUS_MAPPING = "ambiguous_mapping"
    DUPLICATE_OR_OVERLAPPING_MAPPING = "duplicate_or_overlapping_mapping"
    INSUFFICIENT_DATA = "insufficient_data"
    CUTOFF_INCOMPATIBLE = "cutoff_incompatible"
    DATA_QUALITY_EXCEPTION = "data_quality_exception"


class FinancialQualityIssue(BaseModel):
    """Aggregated quality issue without unnecessary row disclosure."""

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


class ToleranceApplied(BaseModel):
    """Tolerance and origin applied to one group."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    absolute: Decimal
    relative: Decimal | None
    mode: str
    rule_reference: str
    relative_base_amount: Decimal | None


class FinancialFinding(BaseModel):
    """Common minimal finding shape for C-31 and C-32."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    test_code: str
    rule_code: str
    finding_type: str
    entity_type: str
    entity_reference: str
    title: str
    neutral_description: str
    severity_suggestion: str
    evidence_strength: FinancialEvidenceStrength
    source_record_references: tuple[str, ...]
    accounting_dimensions: dict[str, str | None]
    observed_values: dict[str, Any]
    expected_values: dict[str, Any]
    source_balance: Decimal | None
    accounting_balance: Decimal | None
    difference_amount: Decimal | None
    difference_percentage: Decimal | None
    tolerance_used: ToleranceApplied
    cutoff_at: datetime
    source_systems: tuple[str, ...]
    mapping_reference: str | None
    review_required: bool
    deduplication_key_components: dict[str, str]
