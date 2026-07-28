"""Specific input and configuration contracts for C-32."""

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


class CoreBalanceRecord(TypedDict, total=False):
    """Canonical row supplied by the operational system."""

    record_id: object
    core_account_code: object
    module_code: object
    product_code: object
    balance_type: object
    currency_code: object
    branch_code: object
    cost_center: object
    business_unit: object
    component_type: object
    balance_amount: object
    as_of_date: object
    source_record_reference: object


class AccountingSystemBalanceRecord(TypedDict, total=False):
    """Canonical accounting-system balance row."""

    record_id: object
    accounting_account: object
    account_name: object
    module_code: object
    product_code: object
    balance_type: object
    currency_code: object
    branch_code: object
    cost_center: object
    business_unit: object
    component_type: object
    ending_balance: object
    as_of_date: object
    source_record_reference: object


class CoreAccountingMappingRecord(TypedDict, total=False):
    """Canonical deterministic bridge between core and accounting."""

    mapping_id: object
    module_code: object
    core_account_code: object
    product_code: object
    balance_type: object
    currency_code: object
    branch_code: object
    cost_center: object
    business_unit: object
    component_type: object
    target_accounting_account: object
    sign_multiplier: object
    effective_from: object
    effective_to: object
    enabled: object
    priority: object
    mapping_version: object
    source_record_reference: object


class CoreAmountField(StrEnum):
    BALANCE_AMOUNT = "balance_amount"


class CoreAmountDefinition(BaseModel):
    """Closed selection of the source amount; no arbitrary expression."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    field: CoreAmountField


class CoreReconciliationDimension(StrEnum):
    CURRENCY_CODE = "currency_code"
    BRANCH_CODE = "branch_code"
    COST_CENTER = "cost_center"
    BUSINESS_UNIT = "business_unit"
    MODULE_CODE = "module_code"
    PRODUCT_CODE = "product_code"
    BALANCE_TYPE = "balance_type"
    COMPONENT_TYPE = "component_type"


class CoreMappingDimension(StrEnum):
    CORE_ACCOUNT_CODE = "source_account"
    MODULE_CODE = "module_code"
    PRODUCT_CODE = "product_code"
    BALANCE_TYPE = "balance_type"
    CURRENCY_CODE = "currency_code"
    BRANCH_CODE = "branch_code"
    COST_CENTER = "cost_center"
    BUSINESS_UNIT = "business_unit"
    COMPONENT_TYPE = "component_type"


class UnmappedRecordTreatment(StrEnum):
    WARNING = "warning"
    BLOCK = "block"


class C32Sources(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    core_balances: SourceBatch
    accounting_system_balances: SourceBatch
    core_accounting_mapping: SourceBatch

    @model_validator(mode="after")
    def validate_names(self) -> C32Sources:
        expected = {
            "core_balances": self.core_balances.name,
            "accounting_system_balances": self.accounting_system_balances.name,
            "core_accounting_mapping": self.core_accounting_mapping.name,
        }
        for name, supplied in expected.items():
            if name != supplied:
                raise ValueError(f"expected source name {name!r}, received {supplied!r}")
        return self


class C32Configuration(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    cutoff_at: datetime
    timezone: str
    maximum_source_age_days: int = Field(ge=0)
    included_modules: tuple[str, ...]
    excluded_modules: tuple[str, ...]
    included_products: tuple[str, ...]
    included_balance_types: tuple[str, ...]
    reconciliation_dimensions: tuple[CoreReconciliationDimension, ...]
    core_amount_definition: CoreAmountDefinition
    accounting_amount_definition: LedgerAmountDefinition
    sign_convention: SignConvention
    allowed_sign_multipliers: tuple[Decimal, ...] = Field(min_length=1)
    absolute_tolerance: Decimal = Field(ge=0)
    relative_tolerance: Decimal | None = Field(default=None, ge=0)
    tolerance_mode: ToleranceMode
    tolerance_rules: tuple[ToleranceRule, ...] = ()
    currency_rules: tuple[CurrencyRule, ...] = Field(min_length=1)
    mapping_precedence: tuple[CoreMappingDimension, ...]
    treatment_of_unmapped_records: UnmappedRecordTreatment
    include_zero_balances: bool
    decimal_precision: int = Field(ge=1, le=38)
    decimal_scale: int = Field(ge=0, le=12)
    quality_rules: tuple[str, ...]
    evidence_fields: tuple[str, ...]
    masked_fields: tuple[str, ...]
    severity_suggestions: dict[str, str]
    max_quality_references: int = Field(default=20, ge=0, le=100)

    @model_validator(mode="after")
    def validate_configuration(self) -> C32Configuration:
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
        if len(set(self.allowed_sign_multipliers)) != len(self.allowed_sign_multipliers):
            raise ValueError("allowed_sign_multipliers cannot contain duplicates")
        if not set(self.allowed_sign_multipliers).issubset({Decimal("-1"), Decimal("1")}):
            raise ValueError("allowed_sign_multipliers are limited to -1 and 1")
        validate_currency_rules(self.currency_rules)
        validate_tolerance_rules(self.tolerance_rules)
        if (
            len(self.currency_rules) > 1
            and CoreReconciliationDimension.CURRENCY_CODE not in self.reconciliation_dimensions
        ):
            raise ValueError("currency_code is required when multiple currencies exist")
        if (
            self.relative_tolerance is None
            and self.tolerance_mode is not ToleranceMode.ABSOLUTE_ONLY
        ):
            raise ValueError("relative_tolerance is required for either/both modes")
        _validate_vocabularies(self.included_modules, self.excluded_modules, "modules")
        _validate_nonempty_vocabulary(self.included_products, "included products")
        _validate_nonempty_vocabulary(
            self.included_balance_types,
            "included balance types",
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
    _validate_nonempty_vocabulary(included, f"included {label}")
    _validate_nonempty_vocabulary(excluded, f"excluded {label}")
    normalized_included = {normalize_text(value) for value in included}
    normalized_excluded = {normalize_text(value) for value in excluded}
    overlap = normalized_included & normalized_excluded
    if overlap:
        values = sorted(value for value in overlap if value is not None)
        raise ValueError(f"included and excluded {label} overlap: {values}")


def _validate_nonempty_vocabulary(values: tuple[str, ...], label: str) -> None:
    normalized = [normalize_text(value) for value in values]
    if None in normalized:
        raise ValueError(f"{label} cannot contain empty values")
    if len(set(normalized)) != len(normalized):
        raise ValueError(f"{label} cannot contain duplicates")
