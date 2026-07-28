"""Completely synthetic C-31 fixtures."""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from audit_rules import (
    C31Configuration,
    C31Sources,
    ComponentTreatment,
    DepositAmountDefinition,
    DepositAmountField,
    DepositMappingDimension,
    DepositReconciliationDimension,
    DormantAccountTreatment,
    ExecutionContext,
    SourceBatch,
)
from audit_rules.common.reconciliation import (
    CurrencyRule,
    ExpectedSign,
    LedgerAmountDefinition,
    LedgerAmountField,
    SignConvention,
    ToleranceMode,
)

FIXTURES = Path(__file__).parents[1] / "fixtures" / "c31"


def load_c31_records(name: str) -> tuple[dict[str, Any], ...]:
    return tuple(json.loads((FIXTURES / name).read_text(encoding="utf-8")))


@pytest.fixture
def c31_configuration() -> C31Configuration:
    return C31Configuration(
        cutoff_at=datetime.fromisoformat("2026-06-30T23:59:59-04:00"),
        timezone="America/Santo_Domingo",
        maximum_source_age_days=2,
        reconciliation_dimensions=(
            DepositReconciliationDimension.CURRENCY_CODE,
            DepositReconciliationDimension.BRANCH_CODE,
            DepositReconciliationDimension.PRODUCT_CODE,
            DepositReconciliationDimension.DEPOSIT_TYPE,
            DepositReconciliationDimension.COMPONENT_TYPE,
        ),
        deposit_amount_definition=DepositAmountDefinition(
            components=(DepositAmountField.PRINCIPAL_BALANCE,)
        ),
        ledger_amount_definition=LedgerAmountDefinition(field=LedgerAmountField.ENDING_BALANCE),
        liability_sign_convention=SignConvention.AS_PROVIDED,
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
            DepositMappingDimension.SOURCE_ACCOUNT,
            DepositMappingDimension.PRODUCT_CODE,
            DepositMappingDimension.DEPOSIT_TYPE,
            DepositMappingDimension.CURRENCY_CODE,
            DepositMappingDimension.BRANCH_CODE,
            DepositMappingDimension.COMPONENT_TYPE,
        ),
        included_products=(),
        excluded_products=(),
        included_account_statuses=("ACTIVE", "DORMANT"),
        excluded_account_statuses=("CLOSED",),
        treatment_of_dormant_accounts=DormantAccountTreatment.EXCLUDE,
        treatment_of_blocked_balances=ComponentTreatment.EXCLUDED,
        treatment_of_accrued_interest=ComponentTreatment.EXCLUDED,
        include_zero_balances=True,
        decimal_precision=28,
        decimal_scale=2,
        quality_rules=(
            "EMPTY_REQUIRED_SOURCE",
            "MISSING_REQUIRED_COLUMN",
            "MISSING_SOURCE_AS_OF",
            "INVALID_SOURCE_AS_OF",
            "SOURCE_AFTER_CUTOFF",
            "STALE_SOURCE",
            "SOURCE_AS_OF_MISMATCH",
            "CUTOFF_MISMATCH",
        ),
        evidence_fields=("source_record_reference", "customer_id"),
        masked_fields=("customer_id",),
        severity_suggestions={},
    )


@pytest.fixture
def c31_execution_context() -> ExecutionContext:
    return ExecutionContext(
        execution_id="synthetic-c31-001",
        started_at=datetime.fromisoformat("2026-07-01T12:00:00-04:00"),
        completed_at=datetime.fromisoformat("2026-07-01T12:00:02-04:00"),
        actor="synthetic-test",
    )


@pytest.fixture
def c31_sources() -> C31Sources:
    common = {
        "source_as_of": "2026-06-30T18:00:00-04:00",
        "extracted_at": "2026-07-01T08:00:00-04:00",
        "source_timezone": "America/Santo_Domingo",
        "schema_version": "SYNTH-1",
    }
    return C31Sources(
        deposit_subledger=SourceBatch(
            name="deposit_subledger",
            records=load_c31_records("deposit_subledger.json"),
            source_system="synthetic_deposit_core",
            **common,
        ),
        general_ledger_deposit_balances=SourceBatch(
            name="general_ledger_deposit_balances",
            records=load_c31_records("general_ledger_deposit_balances.json"),
            source_system="synthetic_general_ledger",
            **common,
        ),
        deposit_account_mapping=SourceBatch(
            name="deposit_account_mapping",
            records=load_c31_records("deposit_account_mapping.json"),
            source_system="synthetic_mapping_registry",
            **common,
        ),
    )
