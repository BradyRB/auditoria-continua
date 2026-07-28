"""Specific input and configuration contracts for C-31."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import TypedDict
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, model_validator

from audit_rules.common.contracts import SourceBatch
from audit_rules.common.normalization import normalize_text
from audit_rules.common.reconciliation.contracts import (
    CurrencyRule,
    LedgerAmountDefinition,
    SignConvention,
    ToleranceMode,
    ToleranceRule,
    validate_currency_rules,
    validate_tolerance_rules,
)


class DepositSubledgerRecord(TypedDict, total=False):
    record_id: object
    deposit_account_id: object
    customer_id: object
    accounting_account: object
    product_code: object
    deposit_type: object
    currency_code: object
    branch_code: object
    cost_center: object
    component_type: object
    principal_balance: object
    accrued_interest_payable: object
    blocked_balance: object
    other_balance: object
    total_book_balance: object
    account_status: object
    opening_date: object
    maturity_date: object
    as_of_date: object
    source_record_reference: object


class DepositLedgerRecord(TypedDict, total=False):
    record_id: object
    accounting_account: object
    account_name: object
    product_code: object
    deposit_type: object
    currency_code: object
    branch_code: object
    cost_center: object
    component_type: object
    ending_balance: object
    as_of_date: object
    source_record_reference: object


class DepositMappingRecord(TypedDict, total=False):
    mapping_id: object
    source_account: object
    product_code: object
    deposit_type: object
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


class DepositAmountField(StrEnum):
    PRINCIPAL_BALANCE = "principal_balance"
    ACCRUED_INTEREST_PAYABLE = "accrued_interest_payable"
    BLOCKED_BALANCE = "blocked_balance"
    OTHER_BALANCE = "other_balance"
    TOTAL_BOOK_BALANCE = "total_book_balance"


class DepositReconciliationDimension(StrEnum):
    CURRENCY_CODE = "currency_code"
    BRANCH_CODE = "branch_code"
    COST_CENTER = "cost_center"
    PRODUCT_CODE = "product_code"
    DEPOSIT_TYPE = "source_type"
    COMPONENT_TYPE = "component_type"


class DepositMappingDimension(StrEnum):
    SOURCE_ACCOUNT = "source_account"
    PRODUCT_CODE = "product_code"
    DEPOSIT_TYPE = "source_type"
    CURRENCY_CODE = "currency_code"
    BRANCH_CODE = "branch_code"
    COST_CENTER = "cost_center"
    COMPONENT_TYPE = "component_type"


class DormantAccountTreatment(StrEnum):
    INCLUDE = "include"
    EXCLUDE = "exclude"
    REVIEW = "review"


class ComponentTreatment(StrEnum):
    EXCLUDED = "excluded"
    INCLUDED_BY_AMOUNT_DEFINITION = "included_by_amount_definition"
    SEPARATE_COMPONENT = "separate_component"


class DepositAmountDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    components: tuple[DepositAmountField, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_components(self) -> DepositAmountDefinition:
        if len(set(self.components)) != len(self.components):
            raise ValueError("deposit amount components cannot contain duplicates")
        if DepositAmountField.TOTAL_BOOK_BALANCE in self.components and len(self.components) > 1:
            raise ValueError("total_book_balance cannot be combined with components")
        return self


class C31Sources(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    deposit_subledger: SourceBatch
    general_ledger_deposit_balances: SourceBatch
    deposit_account_mapping: SourceBatch

    @model_validator(mode="after")
    def validate_names(self) -> C31Sources:
        expected = {
            "deposit_subledger": self.deposit_subledger.name,
            "general_ledger_deposit_balances": self.general_ledger_deposit_balances.name,
            "deposit_account_mapping": self.deposit_account_mapping.name,
        }
        for name, supplied in expected.items():
            if name != supplied:
                raise ValueError(f"expected source name {name!r}, received {supplied!r}")
        return self


class C31Configuration(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    cutoff_at: datetime
    timezone: str
    maximum_source_age_days: int = Field(ge=0)
    reconciliation_dimensions: tuple[DepositReconciliationDimension, ...]
    deposit_amount_definition: DepositAmountDefinition
    ledger_amount_definition: LedgerAmountDefinition
    liability_sign_convention: SignConvention
    absolute_tolerance: Decimal = Field(ge=0)
    relative_tolerance: Decimal | None = Field(default=None, ge=0)
    tolerance_mode: ToleranceMode
    tolerance_rules: tuple[ToleranceRule, ...] = ()
    currency_rules: tuple[CurrencyRule, ...] = Field(min_length=1)
    mapping_precedence: tuple[DepositMappingDimension, ...]
    included_products: tuple[str, ...]
    excluded_products: tuple[str, ...]
    included_account_statuses: tuple[str, ...]
    excluded_account_statuses: tuple[str, ...]
    treatment_of_dormant_accounts: DormantAccountTreatment
    treatment_of_blocked_balances: ComponentTreatment
    treatment_of_accrued_interest: ComponentTreatment
    include_zero_balances: bool
    decimal_precision: int = Field(ge=1, le=38)
    decimal_scale: int = Field(ge=0, le=12)
    quality_rules: tuple[str, ...]
    evidence_fields: tuple[str, ...]
    masked_fields: tuple[str, ...]
    severity_suggestions: dict[str, str]
    max_quality_references: int = Field(default=20, ge=0, le=100)

    @model_validator(mode="after")
    def validate_configuration(self) -> C31Configuration:
        if self.cutoff_at.tzinfo is None:
            raise ValueError("cutoff_at must include a timezone")
        try:
            ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"unknown timezone: {self.timezone}") from exc
        if self.decimal_scale > self.decimal_precision:
            raise ValueError("decimal_scale cannot exceed decimal_precision")
        if len(set(self.reconciliation_dimensions)) != len(self.reconciliation_dimensions):
            raise ValueError("reconciliation_dimensions cannot contain duplicates")
        if len(set(self.mapping_precedence)) != len(self.mapping_precedence):
            raise ValueError("mapping_precedence cannot contain duplicates")
        validate_currency_rules(self.currency_rules)
        validate_tolerance_rules(self.tolerance_rules)
        if (
            len(self.currency_rules) > 1
            and DepositReconciliationDimension.CURRENCY_CODE not in self.reconciliation_dimensions
        ):
            raise ValueError("currency_code is required when multiple currencies exist")
        if (
            self.relative_tolerance is None
            and self.tolerance_mode is not ToleranceMode.ABSOLUTE_ONLY
        ):
            raise ValueError("relative_tolerance is required for either/both modes")
        _validate_vocabularies(
            self.included_products,
            self.excluded_products,
            "products",
        )
        _validate_vocabularies(
            self.included_account_statuses,
            self.excluded_account_statuses,
            "account statuses",
        )
        components = set(self.deposit_amount_definition.components)
        if (
            self.treatment_of_blocked_balances is ComponentTreatment.EXCLUDED
            and DepositAmountField.BLOCKED_BALANCE in components
        ):
            raise ValueError("blocked_balance cannot be selected when treatment is excluded")
        if (
            self.treatment_of_accrued_interest is ComponentTreatment.EXCLUDED
            and DepositAmountField.ACCRUED_INTEREST_PAYABLE in components
        ):
            raise ValueError(
                "accrued_interest_payable cannot be selected when treatment is excluded"
            )
        if not set(self.masked_fields).issubset(self.evidence_fields):
            raise ValueError("masked_fields must be included in evidence_fields")
        return self

    @property
    def cutoff_date(self) -> date:
        return self.cutoff_at.astimezone(ZoneInfo(self.timezone)).date()


def _validate_vocabularies(
    included: tuple[str, ...],
    excluded: tuple[str, ...],
    label: str,
) -> None:
    normalized_included = {normalize_text(value) for value in included}
    normalized_excluded = {normalize_text(value) for value in excluded}
    if None in normalized_included or None in normalized_excluded:
        raise ValueError(f"{label} cannot contain empty values")
    overlap = normalized_included & normalized_excluded
    if overlap:
        values = sorted(value for value in overlap if value is not None)
        raise ValueError(f"included and excluded {label} overlap: {values}")
