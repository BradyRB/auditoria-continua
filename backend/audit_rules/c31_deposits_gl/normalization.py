"""Boundary preparation for C-31."""

from __future__ import annotations

from typing import Any

from audit_rules.c31_deposits_gl.contracts import C31Configuration, C31Sources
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


def prepare_c31_sources(
    sources: C31Sources,
    configuration: C31Configuration,
    collector: FinancialQualityCollector,
) -> tuple[PreparedBatch, PreparedBatch, PreparedBatch]:
    """Prepare the three C-31 sources without mutating caller records."""
    components = configuration.deposit_amount_definition.components

    def build_source(
        record: dict[str, Any],
        batch: SourceBatch,
        position: int,
    ) -> tuple[RawSourceComponent, ...]:
        row_ref = row_reference(batch.name, position)
        reference = source_reference(record, row_ref)
        return tuple(
            RawSourceComponent(
                component_row_ref=f"{row_ref}:{component.value}",
                row_ref=row_ref,
                source_record_reference=reference,
                record_id=raw_text(record.get("record_id")),
                source_account=raw_text(record.get("accounting_account")),
                source_account_type=type_name(record.get("accounting_account")),
                module_code=None,
                product_code=raw_text(record.get("product_code")),
                source_type=raw_text(record.get("deposit_type")),
                balance_type=None,
                currency_code=raw_text(record.get("currency_code")),
                branch_code=raw_text(record.get("branch_code")),
                cost_center=raw_text(record.get("cost_center")),
                business_unit=None,
                component_type=raw_text(record.get("component_type")) or component.value,
                account_status=raw_text(record.get("account_status")),
                as_of_date=raw_text(record.get("as_of_date")),
                component_field=component.value,
                raw_amount=raw_text(record.get(component.value)),
                raw_amount_type=type_name(record.get(component.value)),
                source_system=batch.source_system,
            )
            for component in components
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
                module_code=None,
                product_code=raw_text(record.get("product_code")),
                source_type=raw_text(record.get("deposit_type")),
                balance_type=None,
                currency_code=raw_text(record.get("currency_code")),
                branch_code=raw_text(record.get("branch_code")),
                cost_center=raw_text(record.get("cost_center")),
                business_unit=None,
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
                source_account=raw_text(record.get("source_account")),
                source_account_type=type_name(record.get("source_account")),
                module_code=None,
                product_code=raw_text(record.get("product_code")),
                source_type=raw_text(record.get("deposit_type")),
                balance_type=None,
                currency_code=raw_text(record.get("currency_code")),
                branch_code=raw_text(record.get("branch_code")),
                cost_center=raw_text(record.get("cost_center")),
                business_unit=None,
                component_type=raw_text(record.get("component_type")),
                target_accounting_account=raw_text(record.get("target_gl_account")),
                target_account_type=type_name(record.get("target_gl_account")),
                sign_multiplier=None,
                sign_multiplier_type="NoneType",
                effective_from=raw_text(record.get("effective_from")),
                effective_to=raw_text(record.get("effective_to")),
                enabled=raw_text(record.get("enabled")),
                priority=raw_text(record.get("priority")),
                mapping_version=raw_text(record.get("mapping_version")),
                source_system=batch.source_system,
            ),
        )

    source = prepare_batch(
        sources.deposit_subledger,
        cutoff_at=configuration.cutoff_at,
        cutoff_date=configuration.cutoff_date,
        maximum_source_age_days=configuration.maximum_source_age_days,
        collector=collector,
        required_columns={
            "currency_code",
            "account_status",
            "as_of_date",
            *(component.value for component in components),
        },
        row_builder=build_source,
    )
    accounting = prepare_batch(
        sources.general_ledger_deposit_balances,
        cutoff_at=configuration.cutoff_at,
        cutoff_date=configuration.cutoff_date,
        maximum_source_age_days=configuration.maximum_source_age_days,
        collector=collector,
        required_columns={"accounting_account", "currency_code", "ending_balance", "as_of_date"},
        row_builder=build_accounting,
    )
    mapping = prepare_batch(
        sources.deposit_account_mapping,
        cutoff_at=configuration.cutoff_at,
        cutoff_date=configuration.cutoff_date,
        maximum_source_age_days=configuration.maximum_source_age_days,
        collector=collector,
        required_columns={"mapping_id", "target_gl_account", "enabled", "mapping_version"},
        row_builder=build_mapping,
    )
    validate_homogeneous_sources(
        source,
        accounting,
        timezone=configuration.timezone,
        collector=collector,
    )
    return source, accounting, mapping
