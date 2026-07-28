"""Shared configuration contracts for financial reconciliations."""

from __future__ import annotations

import re
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

_CURRENCY_CODE = re.compile(r"^[A-Z]{3}$")


class ExpectedSign(StrEnum):
    """Optional quality expectation for normalized monetary balances."""

    ANY = "any"
    NONNEGATIVE = "nonnegative"
    NONPOSITIVE = "nonpositive"


class SignConvention(StrEnum):
    """Explicit global sign transformation before reconciliation."""

    AS_PROVIDED = "as_provided"
    INVERT_SOURCE = "invert_source"
    INVERT_ACCOUNTING = "invert_accounting"


class ToleranceMode(StrEnum):
    """How absolute and optional relative tolerances are combined."""

    ABSOLUTE_ONLY = "absolute_only"
    EITHER = "either"
    BOTH = "both"


class LedgerAmountField(StrEnum):
    """Closed list of accepted accounting balance fields."""

    ENDING_BALANCE = "ending_balance"


class LedgerAmountDefinition(BaseModel):
    """Safe accounting amount selection."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    field: LedgerAmountField


class CurrencyRule(BaseModel):
    """Parsing and quality rules for one currency."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    currency_code: str
    decimal_separator: str = Field(pattern=r"^[.,]$")
    thousands_separator: str | None = Field(default=None, pattern=r"^[., ]$")
    expected_sign: ExpectedSign = ExpectedSign.ANY

    @model_validator(mode="after")
    def validate_currency(self) -> CurrencyRule:
        code = self.currency_code.strip().upper()
        if not _CURRENCY_CODE.fullmatch(code):
            raise ValueError("currency_code must be a three-letter alphabetic code")
        if self.decimal_separator == self.thousands_separator:
            raise ValueError("decimal and thousands separators must differ")
        object.__setattr__(self, "currency_code", code)
        return self


class ToleranceRule(BaseModel):
    """Optional scoped tolerance with deterministic selectors."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: str = Field(min_length=1)
    accounting_account: str | None = None
    currency_code: str | None = None
    product_code: str | None = None
    module_code: str | None = None
    balance_type: str | None = None
    branch_code: str | None = None
    cost_center: str | None = None
    business_unit: str | None = None
    absolute_tolerance: Decimal = Field(ge=0)
    relative_tolerance: Decimal | None = Field(default=None, ge=0)
    mode: ToleranceMode = ToleranceMode.ABSOLUTE_ONLY
    priority: int = Field(default=100, ge=0)

    @model_validator(mode="after")
    def validate_rule(self) -> ToleranceRule:
        if self.relative_tolerance is None and self.mode is not ToleranceMode.ABSOLUTE_ONLY:
            raise ValueError("relative_tolerance is required for either/both modes")
        for field_name in (
            "accounting_account",
            "currency_code",
            "product_code",
            "module_code",
            "balance_type",
            "branch_code",
            "cost_center",
            "business_unit",
        ):
            value = getattr(self, field_name)
            if value is not None:
                object.__setattr__(self, field_name, value.strip().upper() or None)
        return self


def validate_currency_rules(rules: tuple[CurrencyRule, ...]) -> None:
    """Reject duplicate currency parsing definitions."""
    codes = [rule.currency_code for rule in rules]
    if len(codes) != len(set(codes)):
        raise ValueError("currency_rules cannot contain duplicate currencies")


def validate_tolerance_rules(rules: tuple[ToleranceRule, ...]) -> None:
    """Reject identifiers or selector ranks that could be non-deterministic."""
    identifiers = [rule.rule_id for rule in rules]
    if "__global__" in identifiers:
        raise ValueError("__global__ is reserved for the configured default tolerance")
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("tolerance rule identifiers must be unique")
    selectors: set[tuple[object, ...]] = set()
    for rule in rules:
        key = (
            rule.accounting_account,
            rule.currency_code,
            rule.product_code,
            rule.module_code,
            rule.balance_type,
            rule.branch_code,
            rule.cost_center,
            rule.business_unit,
            rule.priority,
        )
        if key in selectors:
            raise ValueError("tolerance rules cannot share selectors and priority")
        selectors.add(key)
