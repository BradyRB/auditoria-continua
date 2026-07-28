"""Completely synthetic C-32 fixtures."""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from audit_rules import (
    C32Configuration,
    C32Sources,
    CoreAmountDefinition,
    CoreAmountField,
    CoreMappingDimension,
    CoreReconciliationDimension,
    ExecutionContext,
    SourceBatch,
    UnmappedRecordTreatment,
)
from audit_rules.common.reconciliation import (
    CurrencyRule,
    ExpectedSign,
    LedgerAmountDefinition,
    LedgerAmountField,
    SignConvention,
    ToleranceMode,
)

FIXTURES = Path(__file__).parents[1] / "fixtures" / "c32"


def load_c32_records(name: str) -> tuple[dict[str, Any], ...]:
    return tuple(json.loads((FIXTURES / name).read_text(encoding="utf-8")))


@pytest.fixture
def c32_configuration() -> C32Configuration:
    return C32Configuration(
        cutoff_at=datetime.fromisoformat("2026-06-30T23:59:59-04:00"),
        timezone="America/Santo_Domingo",
        maximum_source_age_days=2,
        included_modules=("LOANS", "DEPOSITS", "PAYMENTS"),
        excluded_modules=(),
        included_products=(),
        included_balance_types=("PRINCIPAL", "LIABILITY", "CLEARING"),
        reconciliation_dimensions=(
            CoreReconciliationDimension.CURRENCY_CODE,
            CoreReconciliationDimension.BRANCH_CODE,
            CoreReconciliationDimension.BUSINESS_UNIT,
            CoreReconciliationDimension.MODULE_CODE,
            CoreReconciliationDimension.PRODUCT_CODE,
            CoreReconciliationDimension.BALANCE_TYPE,
        ),
        core_amount_definition=CoreAmountDefinition(field=CoreAmountField.BALANCE_AMOUNT),
        accounting_amount_definition=LedgerAmountDefinition(field=LedgerAmountField.ENDING_BALANCE),
        sign_convention=SignConvention.AS_PROVIDED,
        allowed_sign_multipliers=(Decimal("-1"), Decimal("1")),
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
            CoreMappingDimension.CORE_ACCOUNT_CODE,
            CoreMappingDimension.MODULE_CODE,
            CoreMappingDimension.PRODUCT_CODE,
            CoreMappingDimension.BALANCE_TYPE,
            CoreMappingDimension.CURRENCY_CODE,
            CoreMappingDimension.BRANCH_CODE,
            CoreMappingDimension.BUSINESS_UNIT,
        ),
        treatment_of_unmapped_records=UnmappedRecordTreatment.WARNING,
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
        evidence_fields=("source_record_reference",),
        masked_fields=(),
        severity_suggestions={},
    )


@pytest.fixture
def c32_execution_context() -> ExecutionContext:
    return ExecutionContext(
        execution_id="synthetic-c32-001",
        started_at=datetime.fromisoformat("2026-07-01T13:00:00-04:00"),
        completed_at=datetime.fromisoformat("2026-07-01T13:00:02-04:00"),
        actor="synthetic-test",
    )


@pytest.fixture
def c32_sources() -> C32Sources:
    common = {
        "source_as_of": "2026-06-30T18:00:00-04:00",
        "extracted_at": "2026-07-01T08:00:00-04:00",
        "source_timezone": "America/Santo_Domingo",
        "schema_version": "SYNTH-1",
    }
    return C32Sources(
        core_balances=SourceBatch(
            name="core_balances",
            records=load_c32_records("core_balances.json"),
            source_system="synthetic_core",
            **common,
        ),
        accounting_system_balances=SourceBatch(
            name="accounting_system_balances",
            records=load_c32_records("accounting_system_balances.json"),
            source_system="synthetic_accounting",
            **common,
        ),
        core_accounting_mapping=SourceBatch(
            name="core_accounting_mapping",
            records=load_c32_records("core_accounting_mapping.json"),
            source_system="synthetic_mapping_registry",
            **common,
        ),
    )
