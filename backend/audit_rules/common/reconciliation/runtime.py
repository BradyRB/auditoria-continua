"""Shared in-memory runtime for C-31 and C-32."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import astuple, dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from importlib import resources
from typing import Any
from zoneinfo import ZoneInfo

import duckdb

from audit_rules.common.contracts import SourceBatch
from audit_rules.common.normalization import normalize_timestamp
from audit_rules.common.reconciliation.contracts import (
    CurrencyRule,
    ToleranceMode,
    ToleranceRule,
)
from audit_rules.common.reconciliation.quality import FinancialQualityCollector
from audit_rules.common.results import SourceSummary


@dataclass(frozen=True, slots=True)
class RawSourceComponent:
    component_row_ref: str
    row_ref: str
    source_record_reference: str
    record_id: str | None
    source_account: str | None
    source_account_type: str
    module_code: str | None
    product_code: str | None
    source_type: str | None
    balance_type: str | None
    currency_code: str | None
    branch_code: str | None
    cost_center: str | None
    business_unit: str | None
    component_type: str | None
    account_status: str | None
    as_of_date: str | None
    component_field: str
    raw_amount: str | None
    raw_amount_type: str
    source_system: str


@dataclass(frozen=True, slots=True)
class RawAccountingRow:
    row_ref: str
    source_record_reference: str
    record_id: str | None
    accounting_account: str | None
    accounting_account_type: str
    module_code: str | None
    product_code: str | None
    source_type: str | None
    balance_type: str | None
    currency_code: str | None
    branch_code: str | None
    cost_center: str | None
    business_unit: str | None
    component_type: str | None
    as_of_date: str | None
    raw_amount: str | None
    raw_amount_type: str
    source_system: str


@dataclass(frozen=True, slots=True)
class RawMappingRow:
    row_ref: str
    source_record_reference: str
    mapping_id: str | None
    source_account: str | None
    source_account_type: str
    module_code: str | None
    product_code: str | None
    source_type: str | None
    balance_type: str | None
    currency_code: str | None
    branch_code: str | None
    cost_center: str | None
    business_unit: str | None
    component_type: str | None
    target_accounting_account: str | None
    target_account_type: str
    sign_multiplier: str | None
    sign_multiplier_type: str
    effective_from: str | None
    effective_to: str | None
    enabled: str | None
    priority: str | None
    mapping_version: str | None
    source_system: str


@dataclass(frozen=True, slots=True)
class PreparedBatch:
    """Batch lineage plus raw rows for parameterized insertion."""

    name: str
    source_system: str
    schema_version: str
    source_timezone: str
    source_as_of: datetime | None
    extracted_at: datetime | None
    records_received: int
    rows: tuple[Any, ...]

    def summary(self, accepted: int, rejected: int) -> SourceSummary:
        """Build a shared source summary after SQL validation."""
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
class EngineSettings:
    """Validated values required by the shared SQL runtime."""

    cutoff_at: datetime
    cutoff_date: date
    decimal_precision: int
    decimal_scale: int
    source_multiplier: Decimal
    accounting_multiplier: Decimal
    include_zero_balances: bool
    selected_component_count: int
    absolute_tolerance: Decimal
    relative_tolerance: Decimal | None
    tolerance_mode: str


COMMON_DDL = """
CREATE TABLE raw_source_components (
    component_row_ref VARCHAR PRIMARY KEY,
    row_ref VARCHAR NOT NULL,
    source_record_reference VARCHAR NOT NULL,
    record_id VARCHAR,
    source_account VARCHAR,
    source_account_type VARCHAR NOT NULL,
    module_code VARCHAR,
    product_code VARCHAR,
    source_type VARCHAR,
    balance_type VARCHAR,
    currency_code VARCHAR,
    branch_code VARCHAR,
    cost_center VARCHAR,
    business_unit VARCHAR,
    component_type VARCHAR,
    account_status VARCHAR,
    as_of_date VARCHAR,
    component_field VARCHAR NOT NULL,
    raw_amount VARCHAR,
    raw_amount_type VARCHAR NOT NULL,
    source_system VARCHAR NOT NULL
);
CREATE TABLE raw_accounting (
    row_ref VARCHAR PRIMARY KEY,
    source_record_reference VARCHAR NOT NULL,
    record_id VARCHAR,
    accounting_account VARCHAR,
    accounting_account_type VARCHAR NOT NULL,
    module_code VARCHAR,
    product_code VARCHAR,
    source_type VARCHAR,
    balance_type VARCHAR,
    currency_code VARCHAR,
    branch_code VARCHAR,
    cost_center VARCHAR,
    business_unit VARCHAR,
    component_type VARCHAR,
    as_of_date VARCHAR,
    raw_amount VARCHAR,
    raw_amount_type VARCHAR NOT NULL,
    source_system VARCHAR NOT NULL
);
CREATE TABLE raw_mapping (
    row_ref VARCHAR PRIMARY KEY,
    source_record_reference VARCHAR NOT NULL,
    mapping_id VARCHAR,
    source_account VARCHAR,
    source_account_type VARCHAR NOT NULL,
    module_code VARCHAR,
    product_code VARCHAR,
    source_type VARCHAR,
    balance_type VARCHAR,
    currency_code VARCHAR,
    branch_code VARCHAR,
    cost_center VARCHAR,
    business_unit VARCHAR,
    component_type VARCHAR,
    target_accounting_account VARCHAR,
    target_account_type VARCHAR NOT NULL,
    sign_multiplier VARCHAR,
    sign_multiplier_type VARCHAR NOT NULL,
    effective_from VARCHAR,
    effective_to VARCHAR,
    enabled VARCHAR,
    priority VARCHAR,
    mapping_version VARCHAR,
    source_system VARCHAR NOT NULL
);
CREATE TABLE run_config (
    cutoff_at TIMESTAMPTZ NOT NULL,
    cutoff_date DATE NOT NULL,
    decimal_precision INTEGER NOT NULL,
    decimal_scale INTEGER NOT NULL,
    source_multiplier DECIMAL(38,12) NOT NULL,
    accounting_multiplier DECIMAL(38,12) NOT NULL,
    include_zero_balances BOOLEAN NOT NULL,
    selected_component_count INTEGER NOT NULL
);
CREATE TABLE currency_rules (
    currency_code VARCHAR PRIMARY KEY,
    decimal_separator VARCHAR NOT NULL,
    thousands_separator VARCHAR,
    expected_sign VARCHAR NOT NULL
);
CREATE TABLE reconciliation_dimensions (dimension_name VARCHAR PRIMARY KEY);
CREATE TABLE mapping_precedence (
    dimension_name VARCHAR PRIMARY KEY,
    precedence_rank INTEGER NOT NULL
);
CREATE TABLE included_products (value VARCHAR PRIMARY KEY);
CREATE TABLE excluded_products (value VARCHAR PRIMARY KEY);
CREATE TABLE included_statuses (value VARCHAR PRIMARY KEY);
CREATE TABLE excluded_statuses (value VARCHAR PRIMARY KEY);
CREATE TABLE included_modules (value VARCHAR PRIMARY KEY);
CREATE TABLE excluded_modules (value VARCHAR PRIMARY KEY);
CREATE TABLE included_balance_types (value VARCHAR PRIMARY KEY);
CREATE TABLE allowed_sign_multipliers (value DECIMAL(38,12) PRIMARY KEY);
CREATE TABLE tolerance_rules (
    rule_id VARCHAR PRIMARY KEY,
    accounting_account VARCHAR,
    currency_code VARCHAR,
    product_code VARCHAR,
    module_code VARCHAR,
    balance_type VARCHAR,
    branch_code VARCHAR,
    cost_center VARCHAR,
    business_unit VARCHAR,
    absolute_tolerance DECIMAL(38,12) NOT NULL,
    relative_tolerance DECIMAL(38,12),
    tolerance_mode VARCHAR NOT NULL,
    priority INTEGER NOT NULL
);
"""


def prepare_batch(
    batch: SourceBatch,
    *,
    cutoff_at: datetime,
    cutoff_date: date,
    maximum_source_age_days: int,
    collector: FinancialQualityCollector,
    required_columns: set[str],
    row_builder: Callable[[dict[str, Any], SourceBatch, int], tuple[Any, ...]],
) -> PreparedBatch:
    """Validate batch metadata/schema and build immutable raw rows."""
    source_as_of = _metadata_timestamp(batch, "source_as_of", batch.source_as_of, collector)
    extracted_at = _metadata_timestamp(batch, "extracted_at", batch.extracted_at, collector)
    if source_as_of is not None:
        if source_as_of > cutoff_at.astimezone(UTC):
            collector.add(
                code="SOURCE_AFTER_CUTOFF",
                category="temporal",
                source=batch.name,
                description="La fuente declara una vigencia posterior al corte.",
                recommended_review="Confirmar el período representado por el extracto.",
            )
        if (cutoff_date - source_as_of.date()).days > maximum_source_age_days:
            collector.add(
                code="STALE_SOURCE",
                category="temporal",
                source=batch.name,
                description="La fuente supera la antigüedad máxima configurada.",
                recommended_review="Obtener un extracto vigente o aprobar su uso.",
            )
    if source_as_of is not None and extracted_at is not None and extracted_at < source_as_of:
        collector.add(
            code="EXTRACTED_BEFORE_SOURCE_AS_OF",
            category="lineage",
            source=batch.name,
            description="La extracción fue declarada antes de la vigencia del contenido.",
            recommended_review="Corregir los metadatos de linaje.",
        )
    if not batch.records:
        collector.add(
            code="EMPTY_REQUIRED_SOURCE",
            category="completeness",
            source=batch.name,
            description="La fuente requerida está vacía.",
            recommended_review="Suministrar el extracto completo al corte.",
        )
    else:
        available = {key for record in batch.records for key in record}
        for column in sorted(required_columns - available):
            collector.add(
                code="MISSING_REQUIRED_COLUMN",
                category="schema",
                source=batch.name,
                description=f"Falta la columna canónica requerida {column!r}.",
                recommended_review="Mapear la columna al contrato canónico.",
            )
    rows = tuple(
        row
        for position, record in enumerate(batch.records, start=1)
        for row in row_builder(record, batch, position)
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


def validate_homogeneous_sources(
    left: PreparedBatch,
    right: PreparedBatch,
    *,
    timezone: str,
    collector: FinancialQualityCollector,
) -> None:
    """Report different source-level balance dates."""
    if left.source_as_of is None or right.source_as_of is None:
        return
    zone = ZoneInfo(timezone)
    if left.source_as_of.astimezone(zone).date() != right.source_as_of.astimezone(zone).date():
        collector.add(
            code="SOURCE_AS_OF_MISMATCH",
            category="temporal",
            source=f"{left.name}|{right.name}",
            description="Las fuentes declaran fechas de vigencia diferentes.",
            recommended_review="Obtener extractos homogéneos al corte.",
        )


def initialize_engine(
    connection: duckdb.DuckDBPyConnection,
    *,
    source: PreparedBatch,
    accounting: PreparedBatch,
    mapping: PreparedBatch,
    settings: EngineSettings,
    currency_rules: tuple[CurrencyRule, ...],
    dimensions: tuple[str, ...],
    mapping_precedence: tuple[str, ...],
    included_products: tuple[str, ...],
    excluded_products: tuple[str, ...],
    included_statuses: tuple[str, ...],
    excluded_statuses: tuple[str, ...],
    included_modules: tuple[str, ...],
    excluded_modules: tuple[str, ...],
    included_balance_types: tuple[str, ...],
    allowed_sign_multipliers: tuple[Decimal, ...],
    tolerance_rules: tuple[ToleranceRule, ...],
) -> None:
    """Create tables and insert only parameterized caller values."""
    connection.execute(COMMON_DDL)
    _insert_dataclasses(connection, "raw_source_components", source.rows, RawSourceComponent)
    _insert_dataclasses(connection, "raw_accounting", accounting.rows, RawAccountingRow)
    _insert_dataclasses(connection, "raw_mapping", mapping.rows, RawMappingRow)
    connection.execute(
        "INSERT INTO run_config VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            settings.cutoff_at.astimezone(UTC),
            settings.cutoff_date,
            settings.decimal_precision,
            settings.decimal_scale,
            settings.source_multiplier,
            settings.accounting_multiplier,
            settings.include_zero_balances,
            settings.selected_component_count,
        ),
    )
    _insert_values(
        connection,
        "currency_rules",
        (
            (
                rule.currency_code,
                rule.decimal_separator,
                rule.thousands_separator,
                rule.expected_sign.value,
            )
            for rule in currency_rules
        ),
        4,
    )
    _insert_values(connection, "reconciliation_dimensions", ((v,) for v in dimensions), 1)
    _insert_values(
        connection,
        "mapping_precedence",
        ((value, rank) for rank, value in enumerate(mapping_precedence, start=1)),
        2,
    )
    for table, values in (
        ("included_products", included_products),
        ("excluded_products", excluded_products),
        ("included_statuses", included_statuses),
        ("excluded_statuses", excluded_statuses),
        ("included_modules", included_modules),
        ("excluded_modules", excluded_modules),
        ("included_balance_types", included_balance_types),
    ):
        _insert_values(connection, table, ((value.strip().upper(),) for value in values), 1)
    _insert_values(
        connection,
        "allowed_sign_multipliers",
        ((value,) for value in allowed_sign_multipliers),
        1,
    )
    all_tolerances = (
        ToleranceRule(
            rule_id="__global__",
            absolute_tolerance=settings.absolute_tolerance,
            relative_tolerance=settings.relative_tolerance,
            mode=ToleranceMode(settings.tolerance_mode),
            priority=2_147_483_647,
        ),
        *tolerance_rules,
    )
    _insert_values(
        connection,
        "tolerance_rules",
        (
            (
                rule.rule_id,
                rule.accounting_account,
                rule.currency_code,
                rule.product_code,
                rule.module_code,
                rule.balance_type,
                rule.branch_code,
                rule.cost_center,
                rule.business_unit,
                rule.absolute_tolerance,
                rule.relative_tolerance,
                rule.mode.value,
                rule.priority,
            )
            for rule in all_tolerances
        ),
        13,
    )


def execute_sql(
    connection: duckdb.DuckDBPyConnection,
    *,
    rule_package: str,
) -> None:
    """Execute the shared analytical base and one rule-specific SQL resource."""
    common_sql = (
        resources.files("audit_rules.common.reconciliation")
        .joinpath("base.sql")
        .read_text(encoding="utf-8")
    )
    rule_sql = resources.files(rule_package).joinpath("rule.sql").read_text(encoding="utf-8")
    connection.execute(common_sql)
    connection.execute(rule_sql)


def collect_sql_quality(
    connection: duckdb.DuckDBPyConnection,
    collector: FinancialQualityCollector,
) -> None:
    """Transfer SQL quality aggregates into the typed collector."""
    for row in fetch_dicts(
        connection,
        "SELECT * FROM rule_quality_issues ORDER BY code, category, source",
    ):
        collector.add(
            code=str(row["code"]),
            category=str(row["category"]),
            source=str(row["source"]),
            description=str(row["description"]),
            recommended_review=str(row["recommended_review"]),
            count=int(row["affected_count"]),
            affected_amount=row["affected_amount"],
            record_reference=row["example_reference"],
        )


def source_counts(
    connection: duckdb.DuckDBPyConnection,
    names: tuple[str, str, str],
) -> dict[str, tuple[int, int]]:
    """Return accepted/rejected counts for source, accounting and map."""
    rows = connection.execute(
        """
        SELECT count(*) FILTER (WHERE record_valid),
               count(*) FILTER (WHERE record_valid IS NOT TRUE)
        FROM normalized_source
        UNION ALL
        SELECT count(*) FILTER (WHERE record_valid),
               count(*) FILTER (WHERE record_valid IS NOT TRUE)
        FROM normalized_accounting
        UNION ALL
        SELECT count(*) FILTER (WHERE mapping_valid),
               count(*) FILTER (WHERE mapping_valid IS NOT TRUE)
        FROM normalized_mapping
        """
    ).fetchall()
    return {name: (int(row[0]), int(row[1])) for name, row in zip(names, rows, strict=True)}


def fetch_dicts(
    connection: duckdb.DuckDBPyConnection,
    query: str,
) -> list[dict[str, Any]]:
    """Fetch deterministic rows as dictionaries."""
    cursor = connection.execute(query)
    columns = [description[0] for description in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def raw_text(value: object) -> str | None:
    """Preserve the caller value as text without numeric interpretation."""
    return None if value is None else str(value)


def type_name(value: object) -> str:
    """Return the original Python type for quality checks."""
    return type(value).__name__


def source_reference(record: dict[str, Any], fallback: str) -> str:
    """Resolve a stable caller reference or deterministic row fallback."""
    value = record.get("source_record_reference", record.get("record_id"))
    text = raw_text(value)
    return text.strip() if text and text.strip() else fallback


def row_reference(source_name: str, position: int) -> str:
    """Build a deterministic internal row reference."""
    return f"{source_name}:{position:010d}"


def _metadata_timestamp(
    batch: SourceBatch,
    field: str,
    value: object,
    collector: FinancialQualityCollector,
) -> datetime | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        collector.add(
            code=f"MISSING_{field.upper()}",
            category="lineage",
            source=batch.name,
            description=f"Falta el metadato requerido {field}.",
            recommended_review="Completar el linaje antes de concluir.",
        )
        return None
    try:
        result = normalize_timestamp(
            value,
            timezone_name=batch.source_timezone,
            allow_date_only=True,
        )
    except (TypeError, ValueError):
        collector.add(
            code=f"INVALID_{field.upper()}",
            category="lineage",
            source=batch.name,
            description=f"El metadato {field} no es una fecha válida.",
            recommended_review="Corregir el linaje y volver a ejecutar.",
        )
        return None
    return result.value if result is not None else None


def _insert_dataclasses(
    connection: duckdb.DuckDBPyConnection,
    table: str,
    rows: Iterable[Any],
    row_type: type[Any],
) -> None:
    values = [astuple(row) for row in rows]
    if not values:
        return
    placeholders = ", ".join("?" for _ in row_type.__dataclass_fields__)
    connection.executemany(f"INSERT INTO {table} VALUES ({placeholders})", values)


def _insert_values(
    connection: duckdb.DuckDBPyConnection,
    table: str,
    rows: Iterable[tuple[Any, ...]],
    column_count: int,
) -> None:
    values = list(rows)
    if not values:
        return
    placeholders = ", ".join("?" for _ in range(column_count))
    connection.executemany(f"INSERT INTO {table} VALUES ({placeholders})", values)
