"""Completely synthetic fixtures for C-30."""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from audit_rules import (
    AuxiliaryAmountDefinition,
    AuxiliaryAmountField,
    C30Configuration,
    C30Sources,
    CurrencyRule,
    ExecutionContext,
    ExpectedSign,
    LedgerAmountDefinition,
    LedgerAmountField,
    MappingDimension,
    ReconciliationDimension,
    SignConvention,
    SourceBatch,
    ToleranceMode,
)

FIXTURES = Path(__file__).parents[1] / "fixtures" / "c30"


def load_c30_records(name: str) -> tuple[dict[str, Any], ...]:
    """Load a committed fictional C-30 population."""
    return tuple(json.loads((FIXTURES / name).read_text(encoding="utf-8")))


@pytest.fixture
def c30_configuration() -> C30Configuration:
    """Synthetic parameters; none represent institutional policy."""
    return C30Configuration(
        cutoff_at=datetime.fromisoformat("2026-06-30T23:59:59-04:00"),
        timezone="America/Santo_Domingo",
        maximum_source_age_days=2,
        reconciliation_dimensions=(
            ReconciliationDimension.CURRENCY_CODE,
            ReconciliationDimension.BRANCH_CODE,
            ReconciliationDimension.PRODUCT_CODE,
            ReconciliationDimension.COMPONENT_TYPE,
        ),
        auxiliary_amount_definition=AuxiliaryAmountDefinition(
            components=(AuxiliaryAmountField.PRINCIPAL_BALANCE,)
        ),
        ledger_amount_definition=LedgerAmountDefinition(field=LedgerAmountField.ENDING_BALANCE),
        sign_convention=SignConvention.AS_PROVIDED,
        absolute_tolerance=Decimal("1.00"),
        relative_tolerance=None,
        tolerance_mode=ToleranceMode.ABSOLUTE_ONLY,
        currency_rules=(
            CurrencyRule(
                currency_code="DOP",
                decimal_separator=".",
                thousands_separator=",",
                expected_sign=ExpectedSign.ANY,
            ),
            CurrencyRule(
                currency_code="USD",
                decimal_separator=",",
                thousands_separator=".",
                expected_sign=ExpectedSign.ANY,
            ),
        ),
        mapping_precedence=(
            MappingDimension.SOURCE_ACCOUNT,
            MappingDimension.PRODUCT_CODE,
            MappingDimension.PORTFOLIO_TYPE,
            MappingDimension.CURRENCY_CODE,
            MappingDimension.BRANCH_CODE,
            MappingDimension.COST_CENTER,
            MappingDimension.COMPONENT_TYPE,
        ),
        blocking_quality_rules=(
            "EMPTY_REQUIRED_SOURCE",
            "MISSING_REQUIRED_COLUMN",
            "MISSING_SOURCE_AS_OF",
            "INVALID_SOURCE_AS_OF",
            "MISSING_EXTRACTED_AT",
            "INVALID_EXTRACTED_AT",
            "SOURCE_AFTER_CUTOFF",
            "STALE_SOURCE",
            "CUTOFF_MISMATCH",
        ),
        allowed_statuses=("ACTIVE", "DELINQUENT", "CHARGED_OFF"),
        excluded_statuses=("CLOSED",),
        include_zero_balances=True,
        evidence_fields=(
            "source_record_reference",
            "borrower_id",
            "auxiliary_record_count",
            "ledger_record_count",
            "top_candidate_count",
            "target_account_count",
        ),
        masked_fields=("borrower_id",),
        severity_suggestions={
            "DIFFERENCE_ABOVE_TOLERANCE": "unclassified",
            "UNMAPPED_SUBLEDGER_RECORDS": "unclassified",
            "GL_BALANCE_WITHOUT_SUBLEDGER": "unclassified",
            "SUBLEDGER_BALANCE_WITHOUT_GL": "unclassified",
            "AMBIGUOUS_MAPPING": "unclassified",
            "CUTOFF_MISMATCH": "unclassified",
            "INVALID_OR_INCOMPLETE_DATA": "unclassified",
        },
        decimal_precision=28,
        decimal_scale=2,
    )


@pytest.fixture
def c30_execution_context() -> ExecutionContext:
    """Caller-injected deterministic execution metadata."""
    return ExecutionContext(
        execution_id="synthetic-c30-001",
        started_at=datetime.fromisoformat("2026-07-01T11:00:00-04:00"),
        completed_at=datetime.fromisoformat("2026-07-01T11:00:02-04:00"),
        actor="synthetic-test",
    )


@pytest.fixture
def c30_sources() -> C30Sources:
    """Full fictional source set exercising mapping and reconciliation."""
    common = {
        "source_as_of": "2026-06-30T18:00:00-04:00",
        "extracted_at": "2026-07-01T08:00:00-04:00",
        "source_timezone": "America/Santo_Domingo",
        "schema_version": "SYNTH-1",
    }
    return C30Sources(
        loan_portfolio_subledger=SourceBatch(
            name="loan_portfolio_subledger",
            records=load_c30_records("loan_portfolio_subledger.json"),
            source_system="synthetic_loan_core",
            **common,
        ),
        general_ledger_balances=SourceBatch(
            name="general_ledger_balances",
            records=load_c30_records("general_ledger_balances.json"),
            source_system="synthetic_general_ledger",
            **common,
        ),
        account_mapping=SourceBatch(
            name="account_mapping",
            records=load_c30_records("account_mapping.json"),
            source_system="synthetic_mapping_registry",
            **common,
        ),
    )
