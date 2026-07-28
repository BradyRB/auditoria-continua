"""Boundary preparation for C-32."""

from __future__ import annotations

from typing import Any

from audit_rules.c32_core_accounting.contracts import C32Configuration, C32Sources
from audit_rules.common.contracts import SourceBatch
from audit_rules.common.reconciliation.quality import FinancialQualityCollector
from audit_rules.common.reconciliation.runtime import (
    PreparedBatch,
    RawAccountingRow,
    RawMappingRow,
    RawSourceComponent,
    prepare_batch,
    raw_text,
    row_reference,
    source_reference,
    type_name,
    validate_homogeneous_sources,
)


def prepare_c32_sources(
    sources: C32Sources,
    configuration: C32Configuration,
    collector: FinancialQualityCollector,
) -> tuple[PreparedBatch, PreparedBatch, PreparedBatch]:
    """Prepare three immutable C-32 source projections."""

    def build_core(
        record: dict[str, Any],
        batch: SourceBatch,
        position: int,
    ) -> tuple[RawSourceComponent, ...]:
        row_ref = row_reference(batch.name, position)
        field = configuration.core_amount_definition.field.value
        return (
            RawSourceComponent(
                component_row_ref=f"{row_ref}:{field}",
                row_ref=row_ref,
                source_record_reference=source_reference(record, row_ref),
                record_id=raw_text(record.get("record_id")),
                source_account=raw_text(record.get("core_account_code")),
                source_account_type=type_name(record.get("core_account_code")),
                module_code=raw_text(record.get("module_code")),
                product_code=raw_text(record.get("product_code")),
                source_type=None,
                balance_type=raw_text(record.get("balance_type")),
                currency_code=raw_text(record.get("currency_code")),
                branch_code=raw_text(record.get("branch_code")),
                cost_center=raw_text(record.get("cost_center")),
                business_unit=raw_text(record.get("business_unit")),
                component_type=raw_text(record.get("component_type")),
                account_status=None,
                as_of_date=raw_text(record.get("as_of_date")),
                component_field=field,
                raw_amount=raw_text(record.get(field)),
                raw_amount_type=type_name(record.get(field)),
                source_system=batch.source_system,
            ),
        )

    def build_accounting(
        record: dict[str, Any],
        batch: SourceBatch,
        position: int,
    ) -> tuple[RawAccountingRow, ...]:
        row_ref = row_reference(batch.name, position)
        return (
            RawAccountingRow(
                row_ref=row_ref,
                source_record_reference=source_reference(record, row_ref),
                record_id=raw_text(record.get("record_id")),
                accounting_account=raw_text(record.get("accounting_account")),
                accounting_account_type=type_name(record.get("accounting_account")),
                module_code=raw_text(record.get("module_code")),
                product_code=raw_text(record.get("product_code")),
                source_type=None,
                balance_type=raw_text(record.get("balance_type")),
                currency_code=raw_text(record.get("currency_code")),
                branch_code=raw_text(record.get("branch_code")),
                cost_center=raw_text(record.get("cost_center")),
                business_unit=raw_text(record.get("business_unit")),
                component_type=raw_text(record.get("component_type")),
                as_of_date=raw_text(record.get("as_of_date")),
                raw_amount=raw_text(record.get("ending_balance")),
                raw_amount_type=type_name(record.get("ending_balance")),
                source_system=batch.source_system,
            ),
        )

    def build_mapping(
        record: dict[str, Any],
        batch: SourceBatch,
        position: int,
    ) -> tuple[RawMappingRow, ...]:
        row_ref = row_reference(batch.name, position)
        return (
            RawMappingRow(
                row_ref=row_ref,
                source_record_reference=source_reference(record, row_ref),
                mapping_id=raw_text(record.get("mapping_id")),
                source_account=raw_text(record.get("core_account_code")),
                source_account_type=type_name(record.get("core_account_code")),
                module_code=raw_text(record.get("module_code")),
                product_code=raw_text(record.get("product_code")),
                source_type=None,
                balance_type=raw_text(record.get("balance_type")),
                currency_code=raw_text(record.get("currency_code")),
                branch_code=raw_text(record.get("branch_code")),
                cost_center=raw_text(record.get("cost_center")),
                business_unit=raw_text(record.get("business_unit")),
                component_type=raw_text(record.get("component_type")),
                target_accounting_account=raw_text(record.get("target_accounting_account")),
                target_account_type=type_name(record.get("target_accounting_account")),
                sign_multiplier=raw_text(record.get("sign_multiplier")),
                sign_multiplier_type=type_name(record.get("sign_multiplier")),
                effective_from=raw_text(record.get("effective_from")),
                effective_to=raw_text(record.get("effective_to")),
                enabled=raw_text(record.get("enabled")),
                priority=raw_text(record.get("priority")),
                mapping_version=raw_text(record.get("mapping_version")),
                source_system=batch.source_system,
            ),
        )

    core = prepare_batch(
        sources.core_balances,
        cutoff_at=configuration.cutoff_at,
        cutoff_date=configuration.cutoff_date,
        maximum_source_age_days=configuration.maximum_source_age_days,
        collector=collector,
        required_columns={
            "module_code",
            "balance_type",
            "currency_code",
            "balance_amount",
            "as_of_date",
        },
        row_builder=build_core,
    )
    accounting = prepare_batch(
        sources.accounting_system_balances,
        cutoff_at=configuration.cutoff_at,
        cutoff_date=configuration.cutoff_date,
        maximum_source_age_days=configuration.maximum_source_age_days,
        collector=collector,
        required_columns={
            "accounting_account",
            "currency_code",
            "ending_balance",
            "as_of_date",
        },
        row_builder=build_accounting,
    )
    mapping = prepare_batch(
        sources.core_accounting_mapping,
        cutoff_at=configuration.cutoff_at,
        cutoff_date=configuration.cutoff_date,
        maximum_source_age_days=configuration.maximum_source_age_days,
        collector=collector,
        required_columns={
            "mapping_id",
            "module_code",
            "target_accounting_account",
            "enabled",
            "mapping_version",
        },
        row_builder=build_mapping,
    )
    validate_homogeneous_sources(
        core,
        accounting,
        timezone=configuration.timezone,
        collector=collector,
    )
    return core, accounting, mapping
