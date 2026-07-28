"""Input and configuration contracts for C-30."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import TypedDict
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, model_validator

from audit_rules.common.contracts import SourceBatch
from audit_rules.common.normalization import normalize_text

_CURRENCY_CODE = re.compile(r"^[A-Z]{3}$")
_ALLOWED_EVIDENCE_FIELDS = frozenset(
    {
        "source_record_reference",
        "borrower_id",
        "auxiliary_record_count",
        "ledger_record_count",
        "top_candidate_count",
        "target_account_count",
    }
)


class LoanPortfolioRecord(TypedDict, total=False):
    """Canonical row shape accepted in ``loan_portfolio_subledger``."""

    record_id: object
    loan_id: object
    borrower_id: object
    accounting_account: object
    product_code: object
    portfolio_type: object
    currency_code: object
    branch_code: object
    cost_center: object
    component_type: object
    principal_balance: object
    accrued_interest_balance: object
    other_balance: object
    total_book_balance: object
    loan_status: object
    origination_date: object
    maturity_date: object
    as_of_date: object
    source_record_reference: object


class GeneralLedgerRecord(TypedDict, total=False):
    """Canonical row shape accepted in ``general_ledger_balances``."""

    record_id: object
    accounting_account: object
    account_name: object
    product_code: object
    portfolio_type: object
    currency_code: object
    branch_code: object
    cost_center: object
    component_type: object
    opening_balance: object
    debit_amount: object
    credit_amount: object
    ending_balance: object
    as_of_date: object
    source_record_reference: object


class AccountMappingRecord(TypedDict, total=False):
    """Canonical row shape accepted in ``account_mapping``."""

    mapping_id: object
    source_account: object
    product_code: object
    portfolio_type: object
    currency_code: object
    branch_code: object
    cost_center: object
    component_type: object
    target_gl_account: object
    effective_from: object
    effective_to: object
    enabled: object
    priority: object
    mapping_version: object
    source_record_reference: object


class ReconciliationDimension(StrEnum):
    """Closed list of dimensions that may participate in aggregation."""

    CURRENCY_CODE = "currency_code"
    BRANCH_CODE = "branch_code"
    COST_CENTER = "cost_center"
    PRODUCT_CODE = "product_code"
    PORTFOLIO_TYPE = "portfolio_type"
    COMPONENT_TYPE = "component_type"


class MappingDimension(StrEnum):
    """Closed list of deterministic mapping selectors."""

    SOURCE_ACCOUNT = "source_account"
    PRODUCT_CODE = "product_code"
    PORTFOLIO_TYPE = "portfolio_type"
    CURRENCY_CODE = "currency_code"
    BRANCH_CODE = "branch_code"
    COST_CENTER = "cost_center"
    COMPONENT_TYPE = "component_type"


class AuxiliaryAmountField(StrEnum):
    """Safe fields that may form the auxiliary reconcilable amount."""

    PRINCIPAL_BALANCE = "principal_balance"
    ACCRUED_INTEREST_BALANCE = "accrued_interest_balance"
    OTHER_BALANCE = "other_balance"
    TOTAL_BOOK_BALANCE = "total_book_balance"


class LedgerAmountField(StrEnum):
    """Safe ledger balance fields supported by this implementation."""

    ENDING_BALANCE = "ending_balance"


class SignConvention(StrEnum):
    """Explicit transformations applied before comparing both balances."""

    AS_PROVIDED = "as_provided"
    INVERT_AUXILIARY = "invert_auxiliary"
    INVERT_LEDGER = "invert_ledger"


class ExpectedSign(StrEnum):
    """Optional data-quality expectation for a configured currency."""

    ANY = "any"
    NONNEGATIVE = "nonnegative"
    NONPOSITIVE = "nonpositive"


class ToleranceMode(StrEnum):
    """How absolute and optional relative tolerances are combined."""

    ABSOLUTE_ONLY = "absolute_only"
    EITHER = "either"
    BOTH = "both"


class AuxiliaryAmountDefinition(BaseModel):
    """Controlled expression formed only from known balance components."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    components: tuple[AuxiliaryAmountField, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_components(self) -> AuxiliaryAmountDefinition:
        if len(set(self.components)) != len(self.components):
            raise ValueError("auxiliary amount components cannot contain duplicates")
        if AuxiliaryAmountField.TOTAL_BOOK_BALANCE in self.components and len(self.components) > 1:
            raise ValueError("total_book_balance cannot be combined with other components")
        return self


class LedgerAmountDefinition(BaseModel):
    """Controlled selection of the final ledger balance."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    field: LedgerAmountField


class CurrencyRule(BaseModel):
    """Parsing and sign expectations for one currency."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    currency_code: str
    decimal_separator: str = Field(pattern=r"^[.,]$")
    thousands_separator: str | None = Field(default=None, pattern=r"^[., ]$")
    expected_sign: ExpectedSign = ExpectedSign.ANY

    @model_validator(mode="after")
    def validate_currency_rule(self) -> CurrencyRule:
        code = self.currency_code.strip().upper()
        if not _CURRENCY_CODE.fullmatch(code):
            raise ValueError("currency_code must be a three-letter alphabetic code")
        if self.thousands_separator == self.decimal_separator:
            raise ValueError("decimal and thousands separators must be different")
        object.__setattr__(self, "currency_code", code)
        return self


class C30Sources(BaseModel):
    """All source batches required by C-30."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    loan_portfolio_subledger: SourceBatch
    general_ledger_balances: SourceBatch
    account_mapping: SourceBatch

    @model_validator(mode="after")
    def validate_source_names(self) -> C30Sources:
        expected = {
            "loan_portfolio_subledger": self.loan_portfolio_subledger.name,
            "general_ledger_balances": self.general_ledger_balances.name,
            "account_mapping": self.account_mapping.name,
        }
        for canonical, supplied in expected.items():
            if supplied != canonical:
                raise ValueError(f"expected source name {canonical!r}, received {supplied!r}")
        return self


class C30Configuration(BaseModel):
    """Externally approved parameters for one C-30 execution."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    cutoff_at: datetime
    timezone: str
    maximum_source_age_days: int = Field(ge=0)
    reconciliation_dimensions: tuple[ReconciliationDimension, ...]
    auxiliary_amount_definition: AuxiliaryAmountDefinition
    ledger_amount_definition: LedgerAmountDefinition
    sign_convention: SignConvention
    absolute_tolerance: Decimal = Field(ge=0)
    relative_tolerance: Decimal | None = Field(default=None, ge=0)
    tolerance_mode: ToleranceMode
    currency_rules: tuple[CurrencyRule, ...] = Field(min_length=1)
    mapping_precedence: tuple[MappingDimension, ...]
    blocking_quality_rules: tuple[str, ...]
    allowed_statuses: tuple[str, ...]
    excluded_statuses: tuple[str, ...]
    include_zero_balances: bool
    evidence_fields: tuple[str, ...]
    masked_fields: tuple[str, ...]
    severity_suggestions: dict[str, str]
    decimal_precision: int = Field(ge=1, le=38)
    decimal_scale: int = Field(ge=0, le=12)
    max_quality_references: int = Field(default=20, ge=0, le=100)

    @model_validator(mode="after")
    def validate_configuration(self) -> C30Configuration:
        if self.cutoff_at.tzinfo is None:
            raise ValueError("cutoff_at must include a timezone")
        try:
            ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"unknown timezone: {self.timezone}") from exc
        if self.decimal_scale > self.decimal_precision:
            raise ValueError("decimal_scale cannot exceed decimal_precision")

        dimensions = tuple(dict.fromkeys(self.reconciliation_dimensions))
        if dimensions != self.reconciliation_dimensions:
            raise ValueError("reconciliation_dimensions cannot contain duplicates")
        precedence = tuple(dict.fromkeys(self.mapping_precedence))
        if precedence != self.mapping_precedence:
            raise ValueError("mapping_precedence cannot contain duplicates")

        currencies = [rule.currency_code for rule in self.currency_rules]
        if len(set(currencies)) != len(currencies):
            raise ValueError("currency_rules cannot contain duplicate currencies")
        if (
            len(currencies) > 1
            and ReconciliationDimension.CURRENCY_CODE not in self.reconciliation_dimensions
        ):
            raise ValueError(
                "currency_code must be a reconciliation dimension when multiple currencies "
                "are configured and no conversion method exists"
            )

        allowed = tuple(normalize_text(value) for value in self.allowed_statuses)
        excluded = tuple(normalize_text(value) for value in self.excluded_statuses)
        if any(value is None for value in (*allowed, *excluded)):
            raise ValueError("status values cannot be empty")
        overlap = {value for value in allowed if value} & {value for value in excluded if value}
        if overlap:
            raise ValueError(f"allowed and excluded statuses overlap: {sorted(overlap)}")

        if (
            self.relative_tolerance is None
            and self.tolerance_mode is not ToleranceMode.ABSOLUTE_ONLY
        ):
            raise ValueError("relative_tolerance is required when tolerance_mode is either or both")
        if len(set(self.evidence_fields)) != len(self.evidence_fields):
            raise ValueError("evidence_fields cannot contain duplicates")
        unknown_evidence = set(self.evidence_fields) - _ALLOWED_EVIDENCE_FIELDS
        if unknown_evidence:
            raise ValueError(f"unsupported evidence_fields: {sorted(unknown_evidence)}")
        if not set(self.masked_fields).issubset(self.evidence_fields):
            raise ValueError("masked_fields must be included in evidence_fields")
        return self

    @property
    def cutoff_date(self) -> date:
        """Return the official calendar date in the configured timezone."""
        return self.cutoff_at.astimezone(ZoneInfo(self.timezone)).date()
