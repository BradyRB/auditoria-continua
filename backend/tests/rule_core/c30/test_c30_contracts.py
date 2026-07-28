"""Contract-level tests for C-30."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from audit_rules import (
    AuxiliaryAmountDefinition,
    AuxiliaryAmountField,
    C30Configuration,
    CurrencyRule,
    ReconciliationDimension,
    ToleranceMode,
)


def test_total_balance_cannot_be_combined_with_components() -> None:
    """The controlled amount expression prevents accidental double counting."""
    with pytest.raises(ValidationError):
        AuxiliaryAmountDefinition(
            components=(
                AuxiliaryAmountField.TOTAL_BOOK_BALANCE,
                AuxiliaryAmountField.PRINCIPAL_BALANCE,
            )
        )


def test_multiple_currencies_require_currency_dimension(
    c30_configuration: C30Configuration,
) -> None:
    """Balances from different currencies cannot be silently aggregated."""
    dimensions = tuple(
        item
        for item in c30_configuration.reconciliation_dimensions
        if item is not ReconciliationDimension.CURRENCY_CODE
    )
    with pytest.raises(ValidationError):
        c30_configuration.model_copy(
            update={"reconciliation_dimensions": dimensions}
        ).model_validate(c30_configuration.model_dump() | {"reconciliation_dimensions": dimensions})


def test_relative_mode_requires_relative_tolerance(
    c30_configuration: C30Configuration,
) -> None:
    """Tolerance semantics must be explicit and internally coherent."""
    payload = c30_configuration.model_dump()
    payload["tolerance_mode"] = ToleranceMode.EITHER
    payload["relative_tolerance"] = None
    with pytest.raises(ValidationError):
        C30Configuration.model_validate(payload)


def test_currency_rule_normalizes_code() -> None:
    """Currency identifiers are normalized without changing account codes."""
    rule = CurrencyRule(
        currency_code=" dop ",
        decimal_separator=".",
        thousands_separator=",",
    )
    assert rule.currency_code == "DOP"


def test_tolerances_are_decimal(
    c30_configuration: C30Configuration,
) -> None:
    """Configuration never coerces accounting tolerance to float."""
    assert isinstance(c30_configuration.absolute_tolerance, Decimal)
