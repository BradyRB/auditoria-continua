"""Contract-level tests for C-32."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from audit_rules import (
    C32Configuration,
    CoreReconciliationDimension,
    ReconciliationToleranceMode,
)


def test_only_approved_sign_multipliers_are_allowed(
    c32_configuration: C32Configuration,
) -> None:
    payload = c32_configuration.model_dump()
    payload["allowed_sign_multipliers"] = [Decimal("0.5")]
    with pytest.raises(ValidationError):
        C32Configuration.model_validate(payload)


def test_included_and_excluded_modules_cannot_overlap(
    c32_configuration: C32Configuration,
) -> None:
    payload = c32_configuration.model_dump()
    payload["excluded_modules"] = ["LOANS"]
    with pytest.raises(ValidationError):
        C32Configuration.model_validate(payload)


def test_multiple_currencies_require_dimension(
    c32_configuration: C32Configuration,
) -> None:
    payload = c32_configuration.model_dump()
    payload["reconciliation_dimensions"] = [
        item
        for item in c32_configuration.reconciliation_dimensions
        if item is not CoreReconciliationDimension.CURRENCY_CODE
    ]
    with pytest.raises(ValidationError):
        C32Configuration.model_validate(payload)


def test_relative_mode_requires_relative_tolerance(
    c32_configuration: C32Configuration,
) -> None:
    payload = c32_configuration.model_dump()
    payload["tolerance_mode"] = ReconciliationToleranceMode.BOTH
    payload["relative_tolerance"] = None
    with pytest.raises(ValidationError):
        C32Configuration.model_validate(payload)


def test_configuration_rejects_unknown_fields(
    c32_configuration: C32Configuration,
) -> None:
    payload = c32_configuration.model_dump()
    payload["sql_expression"] = "balance_amount * 2"
    with pytest.raises(ValidationError):
        C32Configuration.model_validate(payload)
