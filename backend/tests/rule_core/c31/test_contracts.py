"""Contract-level tests for C-31."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from audit_rules import (
    C31Configuration,
    ComponentTreatment,
    DepositAmountDefinition,
    DepositAmountField,
    DepositReconciliationDimension,
    ReconciliationToleranceMode,
)


def test_total_balance_cannot_be_combined() -> None:
    with pytest.raises(ValidationError):
        DepositAmountDefinition(
            components=(
                DepositAmountField.TOTAL_BOOK_BALANCE,
                DepositAmountField.PRINCIPAL_BALANCE,
            )
        )


def test_excluded_interest_cannot_be_selected(
    c31_configuration: C31Configuration,
) -> None:
    payload = c31_configuration.model_dump()
    payload["deposit_amount_definition"] = {
        "components": [DepositAmountField.ACCRUED_INTEREST_PAYABLE]
    }
    payload["treatment_of_accrued_interest"] = ComponentTreatment.EXCLUDED
    with pytest.raises(ValidationError):
        C31Configuration.model_validate(payload)


def test_multiple_currencies_require_dimension(
    c31_configuration: C31Configuration,
) -> None:
    payload = c31_configuration.model_dump()
    payload["reconciliation_dimensions"] = [
        item
        for item in c31_configuration.reconciliation_dimensions
        if item is not DepositReconciliationDimension.CURRENCY_CODE
    ]
    with pytest.raises(ValidationError):
        C31Configuration.model_validate(payload)


def test_relative_mode_requires_relative_tolerance(
    c31_configuration: C31Configuration,
) -> None:
    payload = c31_configuration.model_dump()
    payload["tolerance_mode"] = ReconciliationToleranceMode.EITHER
    payload["relative_tolerance"] = None
    with pytest.raises(ValidationError):
        C31Configuration.model_validate(payload)


def test_financial_values_are_decimal(c31_configuration: C31Configuration) -> None:
    assert isinstance(c31_configuration.absolute_tolerance, Decimal)
