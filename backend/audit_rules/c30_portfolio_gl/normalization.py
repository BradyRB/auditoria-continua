"""Boundary preparation and batch-level validation for C-30."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from audit_rules.c30_portfolio_gl.contracts import C30Configuration, C30Sources
from audit_rules.c30_portfolio_gl.quality import C30QualityCollector
from audit_rules.common.contracts import SourceBatch
from audit_rules.common.normalization import normalize_timestamp
from audit_rules.common.results import SourceSummary


@dataclass(frozen=True, slots=True)
class PreparedBatch:
    """Batch lineage plus raw rows prepared for parameterized insertion."""

    name: str
    source_system: str
    schema_version: str
    source_timezone: str
    source_as_of: datetime | None
    extracted_at: datetime | None
    records_received: int
    rows: tuple[Any, ...]

    def summary(self, *, accepted: int, rejected: int) -> SourceSummary:
        """Build the shared source summary after SQL validation."""
        return SourceSummary(
            source_name=self.name,
            source_system=self.source_system,
            schema_version=self.schema_version,
            source_as_of=self.source_as_of,
            extracted_at=self.extracted_at,
            source_timezone=self.source_timezone,
            records_received=self.records_received,
            records_accepted=accepted,
            records_rejected=rejected,
        )


@dataclass(frozen=True, slots=True)
class RawSubledgerRow:
    row_ref: str
    source_record_reference: str
    record_id: str | None
    loan_id: str | None
    borrower_id: str | None
    accounting_account: str | None
    accounting_account_type: str
    product_code: str | None
    portfolio_type: str | None
    currency_code: str | None
    branch_code: str | None
    cost_center: str | None
    component_type: str | None
    principal_balance: str | None
    principal_balance_type: str
    accrued_interest_balance: str | None
    accrued_interest_balance_type: str
    other_balance: str | None
    other_balance_type: str
    total_book_balance: str | None
    total_book_balance_type: str
    loan_status: str | None
    origination_date: str | None
    maturity_date: str | None
    as_of_date: str | None
    source_system: str
    source_as_of: datetime | None


@dataclass(frozen=True, slots=True)
class RawLedgerRow:
    row_ref: str
    source_record_reference: str
    record_id: str | None
    accounting_account: str | None
    accounting_account_type: str
    account_name: str | None
    product_code: str | None
    portfolio_type: str | None
    currency_code: str | None
    branch_code: str | None
    cost_center: str | None
    component_type: str | None
    opening_balance: str | None
    opening_balance_type: str
    debit_amount: str | None
    debit_amount_type: str
    credit_amount: str | None
    credit_amount_type: str
    ending_balance: str | None
    ending_balance_type: str
    as_of_date: str | None
    source_system: str
    source_as_of: datetime | None


@dataclass(frozen=True, slots=True)
class RawMappingRow:
    row_ref: str
    source_record_reference: str
    mapping_id: str | None
    source_account: str | None
    source_account_type: str
    product_code: str | None
    portfolio_type: str | None
    currency_code: str | None
    branch_code: str | None
    cost_center: str | None
    component_type: str | None
    target_gl_account: str | None
    target_gl_account_type: str
    effective_from: str | None
    effective_to: str | None
    enabled: str | None
    priority: str | None
    mapping_version: str | None
    source_system: str


def prepare_sources(
    sources: C30Sources,
    configuration: C30Configuration,
    collector: C30QualityCollector,
) -> tuple[PreparedBatch, PreparedBatch, PreparedBatch]:
    """Validate batch metadata and prepare raw, immutable row tuples."""
    subledger = _prepare_batch(
        sources.loan_portfolio_subledger,
        configuration,
        collector,
        required_columns={
            "currency_code",
            "loan_status",
            "as_of_date",
            *(
                component.value
                for component in configuration.auxiliary_amount_definition.components
            ),
        },
        row_factory=_subledger_row,
    )
    ledger = _prepare_batch(
        sources.general_ledger_balances,
        configuration,
        collector,
        required_columns={
            "accounting_account",
            "currency_code",
            configuration.ledger_amount_definition.field.value,
            "as_of_date",
        },
        row_factory=_ledger_row,
    )
    mapping = _prepare_batch(
        sources.account_mapping,
        configuration,
        collector,
        required_columns={
            "mapping_id",
            "target_gl_account",
            "enabled",
            "mapping_version",
        },
        row_factory=_mapping_row,
    )
    if subledger.source_as_of is not None and ledger.source_as_of is not None:
        timezone = ZoneInfo(configuration.timezone)
        subledger_date = subledger.source_as_of.astimezone(timezone).date()
        ledger_date = ledger.source_as_of.astimezone(timezone).date()
        if subledger_date != ledger_date:
            collector.add(
                code="SOURCE_AS_OF_MISMATCH",
                category="temporal",
                source="loan_portfolio_subledger|general_ledger_balances",
                description=("El auxiliar y el mayor declaran fechas de vigencia diferentes."),
                recommended_review=(
                    "Obtener extractos homogéneos o aprobar expresamente el tratamiento."
                ),
            )
    return subledger, ledger, mapping


def _prepare_batch(
    batch: SourceBatch,
    configuration: C30Configuration,
    collector: C30QualityCollector,
    *,
    required_columns: set[str],
    row_factory: Any,
) -> PreparedBatch:
    source_as_of = _metadata_timestamp(
        batch.source_as_of,
        batch=batch,
        field="source_as_of",
        required=True,
        collector=collector,
    )
    extracted_at = _metadata_timestamp(
        batch.extracted_at,
        batch=batch,
        field="extracted_at",
        required=True,
        collector=collector,
    )

    if source_as_of is not None:
        cutoff = configuration.cutoff_at.astimezone(UTC)
        if source_as_of > cutoff:
            collector.add(
                code="SOURCE_AFTER_CUTOFF",
                category="temporal",
                source=batch.name,
                description="La vigencia declarada de la fuente es posterior al corte.",
                recommended_review="Confirmar la fecha representada por el extracto.",
            )
        age_days = (configuration.cutoff_date - source_as_of.date()).days
        if age_days > configuration.maximum_source_age_days:
            collector.add(
                code="STALE_SOURCE",
                category="temporal",
                source=batch.name,
                description="La fuente supera la antigüedad máxima configurada.",
                recommended_review="Obtener un extracto vigente o aprobar expresamente su uso.",
            )
    if source_as_of is not None and extracted_at is not None and extracted_at < source_as_of:
        collector.add(
            code="EXTRACTED_BEFORE_SOURCE_AS_OF",
            category="lineage",
            source=batch.name,
            description="La extracción fue declarada antes de la vigencia de su contenido.",
            recommended_review="Corregir o confirmar los metadatos de linaje.",
        )

    if not batch.records:
        collector.add(
            code="EMPTY_REQUIRED_SOURCE",
            category="completeness",
            source=batch.name,
            description="La fuente requerida está vacía.",
            recommended_review="Suministrar el extracto completo para la fecha de corte.",
        )
    else:
        available = {key for record in batch.records for key in record}
        for column in sorted(required_columns - available):
            collector.add(
                code="MISSING_REQUIRED_COLUMN",
                category="schema",
                source=batch.name,
                description=f"Falta la columna canónica requerida {column!r}.",
                recommended_review="Mapear la columna de origen al contrato canónico.",
            )

    rows = tuple(
        row_factory(record, batch, position, source_as_of)
        for position, record in enumerate(batch.records, start=1)
    )
    return PreparedBatch(
        name=batch.name,
        source_system=batch.source_system,
        schema_version=batch.schema_version,
        source_timezone=batch.source_timezone,
        source_as_of=source_as_of,
        extracted_at=extracted_at,
        records_received=len(batch.records),
        rows=rows,
    )


def _metadata_timestamp(
    value: object,
    *,
    batch: SourceBatch,
    field: str,
    required: bool,
    collector: C30QualityCollector,
) -> datetime | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            collector.add(
                code=f"MISSING_{field.upper()}",
                category="lineage",
                source=batch.name,
                description=f"Falta el metadato requerido {field}.",
                recommended_review="Completar el metadato antes de concluir la conciliación.",
            )
        return None
    try:
        normalized = normalize_timestamp(
            value,
            timezone_name=batch.source_timezone,
            allow_date_only=True,
        )
    except (TypeError, ValueError):
        collector.add(
            code=f"INVALID_{field.upper()}",
            category="lineage",
            source=batch.name,
            description=f"El metadato {field} no contiene una fecha válida.",
            recommended_review="Corregir el metadato y volver a ejecutar.",
        )
        return None
    return normalized.value if normalized is not None else None


def _subledger_row(
    record: dict[str, Any],
    batch: SourceBatch,
    position: int,
    source_as_of: datetime | None,
) -> RawSubledgerRow:
    row_ref = _row_ref(batch.name, position)
    return RawSubledgerRow(
        row_ref=row_ref,
        source_record_reference=_reference(record, row_ref),
        record_id=_raw_text(record.get("record_id")),
        loan_id=_raw_text(record.get("loan_id")),
        borrower_id=_raw_text(record.get("borrower_id")),
        accounting_account=_raw_text(record.get("accounting_account")),
        accounting_account_type=_type_name(record.get("accounting_account")),
        product_code=_raw_text(record.get("product_code")),
        portfolio_type=_raw_text(record.get("portfolio_type")),
        currency_code=_raw_text(record.get("currency_code")),
        branch_code=_raw_text(record.get("branch_code")),
        cost_center=_raw_text(record.get("cost_center")),
        component_type=_raw_text(record.get("component_type")),
        principal_balance=_raw_text(record.get("principal_balance")),
        principal_balance_type=_type_name(record.get("principal_balance")),
        accrued_interest_balance=_raw_text(record.get("accrued_interest_balance")),
        accrued_interest_balance_type=_type_name(record.get("accrued_interest_balance")),
        other_balance=_raw_text(record.get("other_balance")),
        other_balance_type=_type_name(record.get("other_balance")),
        total_book_balance=_raw_text(record.get("total_book_balance")),
        total_book_balance_type=_type_name(record.get("total_book_balance")),
        loan_status=_raw_text(record.get("loan_status")),
        origination_date=_raw_text(record.get("origination_date")),
        maturity_date=_raw_text(record.get("maturity_date")),
        as_of_date=_raw_text(record.get("as_of_date")),
        source_system=batch.source_system,
        source_as_of=source_as_of,
    )


def _ledger_row(
    record: dict[str, Any],
    batch: SourceBatch,
    position: int,
    source_as_of: datetime | None,
) -> RawLedgerRow:
    row_ref = _row_ref(batch.name, position)
    return RawLedgerRow(
        row_ref=row_ref,
        source_record_reference=_reference(record, row_ref),
        record_id=_raw_text(record.get("record_id")),
        accounting_account=_raw_text(record.get("accounting_account")),
        accounting_account_type=_type_name(record.get("accounting_account")),
        account_name=_raw_text(record.get("account_name")),
        product_code=_raw_text(record.get("product_code")),
        portfolio_type=_raw_text(record.get("portfolio_type")),
        currency_code=_raw_text(record.get("currency_code")),
        branch_code=_raw_text(record.get("branch_code")),
        cost_center=_raw_text(record.get("cost_center")),
        component_type=_raw_text(record.get("component_type")),
        opening_balance=_raw_text(record.get("opening_balance")),
        opening_balance_type=_type_name(record.get("opening_balance")),
        debit_amount=_raw_text(record.get("debit_amount")),
        debit_amount_type=_type_name(record.get("debit_amount")),
        credit_amount=_raw_text(record.get("credit_amount")),
        credit_amount_type=_type_name(record.get("credit_amount")),
        ending_balance=_raw_text(record.get("ending_balance")),
        ending_balance_type=_type_name(record.get("ending_balance")),
        as_of_date=_raw_text(record.get("as_of_date")),
        source_system=batch.source_system,
        source_as_of=source_as_of,
    )


def _mapping_row(
    record: dict[str, Any],
    batch: SourceBatch,
    position: int,
    source_as_of: datetime | None,
) -> RawMappingRow:
    del source_as_of
    row_ref = _row_ref(batch.name, position)
    return RawMappingRow(
        row_ref=row_ref,
        source_record_reference=_reference(record, row_ref),
        mapping_id=_raw_text(record.get("mapping_id")),
        source_account=_raw_text(record.get("source_account")),
        source_account_type=_type_name(record.get("source_account")),
        product_code=_raw_text(record.get("product_code")),
        portfolio_type=_raw_text(record.get("portfolio_type")),
        currency_code=_raw_text(record.get("currency_code")),
        branch_code=_raw_text(record.get("branch_code")),
        cost_center=_raw_text(record.get("cost_center")),
        component_type=_raw_text(record.get("component_type")),
        target_gl_account=_raw_text(record.get("target_gl_account")),
        target_gl_account_type=_type_name(record.get("target_gl_account")),
        effective_from=_raw_text(record.get("effective_from")),
        effective_to=_raw_text(record.get("effective_to")),
        enabled=_raw_text(record.get("enabled")),
        priority=_raw_text(record.get("priority")),
        mapping_version=_raw_text(record.get("mapping_version")),
        source_system=batch.source_system,
    )


def _row_ref(source_name: str, position: int) -> str:
    return f"{source_name}:{position:010d}"


def _reference(record: dict[str, Any], fallback: str) -> str:
    value = record.get("source_record_reference")
    if value is None:
        value = record.get("record_id")
    text = _raw_text(value)
    return text.strip() if text and text.strip() else fallback


def _raw_text(value: object) -> str | None:
    if value is None:
        return None
    return str(value)


def _type_name(value: object) -> str:
    return type(value).__name__
