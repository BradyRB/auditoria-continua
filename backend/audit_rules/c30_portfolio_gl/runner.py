"""Application service for executing C-30 in an ephemeral DuckDB database."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import astuple
from datetime import UTC
from decimal import Decimal
from importlib import resources
from typing import Any

import duckdb

from audit_rules.c30_portfolio_gl.contracts import (
    C30Configuration,
    C30Sources,
    SignConvention,
)
from audit_rules.c30_portfolio_gl.definition import (
    IMPLEMENTATION_VERSION,
    RULE_AMBIGUOUS_MAPPING,
    RULE_CUTOFF,
    RULE_DIFFERENCE,
    RULE_GL_WITHOUT_SUBLEDGER,
    RULE_INVALID_DATA,
    RULE_SUBLEDGER_WITHOUT_GL,
    RULE_UNMAPPED,
    TEST_CODE,
    TEST_NAME,
)
from audit_rules.c30_portfolio_gl.normalization import (
    PreparedBatch,
    RawLedgerRow,
    RawMappingRow,
    RawSubledgerRow,
    prepare_sources,
)
from audit_rules.c30_portfolio_gl.quality import C30QualityCollector
from audit_rules.c30_portfolio_gl.results import (
    C30AuditTestResult,
    C30EvidenceStrength,
    C30Finding,
    ReconciliationSummary,
    ToleranceUsed,
)
from audit_rules.common.contracts import ExecutionContext
from audit_rules.common.exceptions import RuleExecutionError
from audit_rules.common.results import ExecutionStatus

_ZERO = Decimal("0")

_DDL = """
CREATE TABLE raw_subledger (
    row_ref VARCHAR PRIMARY KEY,
    source_record_reference VARCHAR NOT NULL,
    record_id VARCHAR,
    loan_id VARCHAR,
    borrower_id VARCHAR,
    accounting_account VARCHAR,
    accounting_account_type VARCHAR NOT NULL,
    product_code VARCHAR,
    portfolio_type VARCHAR,
    currency_code VARCHAR,
    branch_code VARCHAR,
    cost_center VARCHAR,
    component_type VARCHAR,
    principal_balance VARCHAR,
    principal_balance_type VARCHAR NOT NULL,
    accrued_interest_balance VARCHAR,
    accrued_interest_balance_type VARCHAR NOT NULL,
    other_balance VARCHAR,
    other_balance_type VARCHAR NOT NULL,
    total_book_balance VARCHAR,
    total_book_balance_type VARCHAR NOT NULL,
    loan_status VARCHAR,
    origination_date VARCHAR,
    maturity_date VARCHAR,
    as_of_date VARCHAR,
    source_system VARCHAR NOT NULL,
    source_as_of TIMESTAMPTZ
);

CREATE TABLE raw_ledger (
    row_ref VARCHAR PRIMARY KEY,
    source_record_reference VARCHAR NOT NULL,
    record_id VARCHAR,
    accounting_account VARCHAR,
    accounting_account_type VARCHAR NOT NULL,
    account_name VARCHAR,
    product_code VARCHAR,
    portfolio_type VARCHAR,
    currency_code VARCHAR,
    branch_code VARCHAR,
    cost_center VARCHAR,
    component_type VARCHAR,
    opening_balance VARCHAR,
    opening_balance_type VARCHAR NOT NULL,
    debit_amount VARCHAR,
    debit_amount_type VARCHAR NOT NULL,
    credit_amount VARCHAR,
    credit_amount_type VARCHAR NOT NULL,
    ending_balance VARCHAR,
    ending_balance_type VARCHAR NOT NULL,
    as_of_date VARCHAR,
    source_system VARCHAR NOT NULL,
    source_as_of TIMESTAMPTZ
);

CREATE TABLE raw_mapping (
    row_ref VARCHAR PRIMARY KEY,
    source_record_reference VARCHAR NOT NULL,
    mapping_id VARCHAR,
    source_account VARCHAR,
    source_account_type VARCHAR NOT NULL,
    product_code VARCHAR,
    portfolio_type VARCHAR,
    currency_code VARCHAR,
    branch_code VARCHAR,
    cost_center VARCHAR,
    component_type VARCHAR,
    target_gl_account VARCHAR,
    target_gl_account_type VARCHAR NOT NULL,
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
    maximum_source_age_days INTEGER NOT NULL,
    absolute_tolerance DECIMAL(38,12) NOT NULL,
    relative_tolerance DECIMAL(38,12),
    tolerance_mode VARCHAR NOT NULL,
    decimal_precision INTEGER NOT NULL,
    decimal_scale INTEGER NOT NULL,
    auxiliary_multiplier DECIMAL(38,12) NOT NULL,
    ledger_multiplier DECIMAL(38,12) NOT NULL,
    include_zero_balances BOOLEAN NOT NULL
);

CREATE TABLE auxiliary_amount_components (field_name VARCHAR PRIMARY KEY);
CREATE TABLE reconciliation_dimensions (dimension_name VARCHAR PRIMARY KEY);
CREATE TABLE mapping_precedence (
    dimension_name VARCHAR PRIMARY KEY,
    precedence_rank INTEGER NOT NULL
);
CREATE TABLE currency_rules (
    currency_code VARCHAR PRIMARY KEY,
    decimal_separator VARCHAR NOT NULL,
    thousands_separator VARCHAR,
    expected_sign VARCHAR NOT NULL
);
CREATE TABLE allowed_statuses (status_value VARCHAR PRIMARY KEY);
CREATE TABLE excluded_statuses (status_value VARCHAR PRIMARY KEY);
"""


def run_c30(
    sources: C30Sources,
    configuration: C30Configuration,
    execution_context: ExecutionContext,
) -> C30AuditTestResult:
    """Execute C-30 without external I/O or implicit time/randomness."""
    collector = C30QualityCollector(
        blocking_codes=frozenset(configuration.blocking_quality_rules),
        max_references=configuration.max_quality_references,
    )
    prepared = prepare_sources(sources, configuration, collector)

    try:
        with duckdb.connect(":memory:") as connection:
            _initialize(connection, prepared, configuration)
            _run_sql(connection)
            _collect_sql_quality(connection, collector)
            counts = _source_counts(connection)
            source_summaries = tuple(
                batch.summary(
                    accepted=counts[batch.name]["accepted"],
                    rejected=counts[batch.name]["rejected"],
                )
                for batch in prepared
            )
            summary = _summary(connection, configuration)
            group_rows = _fetch_dicts(
                connection,
                """
                SELECT * FROM reconciliation_groups
                WHERE classification <> 'RECONCILED'
                """,
            )
            mapping_rows = _fetch_dicts(
                connection,
                """
                SELECT * FROM mapping_resolution
                WHERE mapping_status IN ('UNMAPPED', 'AMBIGUOUS')
                ORDER BY row_ref
                """,
            )
            evaluated = _scalar_int(
                connection,
                """
                SELECT
                    (SELECT count(*) FROM mapping_resolution
                        WHERE mapping_status = 'MAPPED')
                    + (SELECT count(*) FROM scoped_ledger)
                """,
            )
    except duckdb.Error as exc:
        raise RuleExecutionError("DuckDB could not execute the C-30 rule") from exc

    quality_issues = collector.issues()
    received = sum(batch.records_received for batch in prepared)
    accepted = sum(item.records_accepted for item in source_summaries)
    rejected = sum(item.records_rejected for item in source_summaries)
    warnings = _warnings(configuration)

    if collector.has_blocking():
        findings: tuple[C30Finding, ...] = ()
        status = ExecutionStatus.BLOCKED
        summary = _blocked_summary(summary)
        evaluated = 0
    else:
        findings = tuple(
            sorted(
                (
                    *(_group_finding(row, configuration) for row in group_rows),
                    *(_mapping_finding(row, configuration) for row in mapping_rows),
                    *(_quality_findings(quality_issues, configuration)),
                ),
                key=lambda finding: (
                    finding.finding_type,
                    finding.entity_reference,
                    finding.source_record_references,
                ),
            )
        )
        status = ExecutionStatus.COMPLETED

    return C30AuditTestResult(
        test_code=TEST_CODE,
        test_name=TEST_NAME,
        execution_id=execution_context.execution_id,
        execution_status=status,
        started_at=execution_context.started_at,
        completed_at=execution_context.completed_at,
        cutoff_at=configuration.cutoff_at,
        records_received=received,
        records_accepted=accepted,
        records_rejected=rejected,
        records_evaluated=evaluated,
        findings_count=len(findings),
        findings=findings,
        data_quality_issues=quality_issues,
        warnings=warnings,
        parameters_used=_parameters(configuration),
        source_summaries=source_summaries,
        implementation_version=IMPLEMENTATION_VERSION,
        reconciliation_summary=summary,
        classification_counts=_classification_counts(summary, findings, collector),
    )


def _initialize(
    connection: duckdb.DuckDBPyConnection,
    prepared: tuple[PreparedBatch, PreparedBatch, PreparedBatch],
    configuration: C30Configuration,
) -> None:
    connection.execute(_DDL)
    _insert_rows(connection, "raw_subledger", prepared[0].rows, RawSubledgerRow)
    _insert_rows(connection, "raw_ledger", prepared[1].rows, RawLedgerRow)
    _insert_rows(connection, "raw_mapping", prepared[2].rows, RawMappingRow)

    auxiliary_multiplier = (
        Decimal("-1")
        if configuration.sign_convention is SignConvention.INVERT_AUXILIARY
        else Decimal("1")
    )
    ledger_multiplier = (
        Decimal("-1")
        if configuration.sign_convention is SignConvention.INVERT_LEDGER
        else Decimal("1")
    )
    connection.execute(
        "INSERT INTO run_config VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            configuration.cutoff_at.astimezone(UTC),
            configuration.cutoff_date,
            configuration.maximum_source_age_days,
            configuration.absolute_tolerance,
            configuration.relative_tolerance,
            configuration.tolerance_mode.value,
            configuration.decimal_precision,
            configuration.decimal_scale,
            auxiliary_multiplier,
            ledger_multiplier,
            configuration.include_zero_balances,
        ),
    )
    connection.executemany(
        "INSERT INTO auxiliary_amount_components VALUES (?)",
        [(field.value,) for field in configuration.auxiliary_amount_definition.components],
    )
    if configuration.reconciliation_dimensions:
        connection.executemany(
            "INSERT INTO reconciliation_dimensions VALUES (?)",
            [(dimension.value,) for dimension in configuration.reconciliation_dimensions],
        )
    if configuration.mapping_precedence:
        connection.executemany(
            "INSERT INTO mapping_precedence VALUES (?, ?)",
            [
                (dimension.value, rank)
                for rank, dimension in enumerate(configuration.mapping_precedence, start=1)
            ],
        )
    connection.executemany(
        "INSERT INTO currency_rules VALUES (?, ?, ?, ?)",
        [
            (
                rule.currency_code,
                rule.decimal_separator,
                rule.thousands_separator,
                rule.expected_sign.value,
            )
            for rule in configuration.currency_rules
        ],
    )
    if configuration.allowed_statuses:
        connection.executemany(
            "INSERT INTO allowed_statuses VALUES (?)",
            [(value.strip().upper(),) for value in configuration.allowed_statuses],
        )
    if configuration.excluded_statuses:
        connection.executemany(
            "INSERT INTO excluded_statuses VALUES (?)",
            [(value.strip().upper(),) for value in configuration.excluded_statuses],
        )


def _run_sql(connection: duckdb.DuckDBPyConnection) -> None:
    sql = (
        resources.files("audit_rules.c30_portfolio_gl")
        .joinpath("rule.sql")
        .read_text(encoding="utf-8")
    )
    connection.execute(sql)


def _insert_rows(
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


def _collect_sql_quality(
    connection: duckdb.DuckDBPyConnection,
    collector: C30QualityCollector,
) -> None:
    for row in _fetch_dicts(
        connection,
        """
        SELECT * FROM c30_quality_issues
        UNION ALL
        SELECT * FROM c30_cross_source_quality
        ORDER BY code, category, source, example_reference
        """,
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


def _source_counts(
    connection: duckdb.DuckDBPyConnection,
) -> dict[str, dict[str, int]]:
    rows = _fetch_dicts(
        connection,
        """
        SELECT
            'loan_portfolio_subledger' AS source,
            count(*) FILTER (WHERE record_valid) AS accepted,
            count(*) FILTER (WHERE record_valid IS NOT TRUE) AS rejected
        FROM normalized_subledger
        UNION ALL
        SELECT
            'general_ledger_balances',
            count(*) FILTER (WHERE record_valid),
            count(*) FILTER (WHERE record_valid IS NOT TRUE)
        FROM normalized_ledger
        UNION ALL
        SELECT
            'account_mapping',
            count(*) FILTER (WHERE mapping_valid),
            count(*) FILTER (WHERE mapping_valid IS NOT TRUE)
        FROM normalized_mapping
        """,
    )
    return {
        str(row["source"]): {
            "accepted": int(row["accepted"]),
            "rejected": int(row["rejected"]),
        }
        for row in rows
    }


def _summary(
    connection: duckdb.DuckDBPyConnection,
    configuration: C30Configuration,
) -> ReconciliationSummary:
    row = _fetch_dicts(
        connection,
        """
        SELECT
            coalesce((
                SELECT sum(amount) FROM normalized_subledger WHERE amount IS NOT NULL
            ), 0)::DECIMAL(38,12) AS total_subledger_received,
            coalesce((
                SELECT sum(amount) FROM valid_subledger
            ), 0)::DECIMAL(38,12) AS total_subledger_accepted,
            coalesce((
                SELECT sum(amount) FROM mapping_resolution WHERE mapping_status = 'MAPPED'
            ), 0)::DECIMAL(38,12) AS total_subledger_mapped,
            coalesce((
                SELECT sum(amount) FROM mapping_resolution WHERE mapping_status = 'UNMAPPED'
            ), 0)::DECIMAL(38,12) AS total_subledger_unmapped,
            coalesce((
                SELECT sum(amount) FROM scoped_ledger
            ), 0)::DECIMAL(38,12) AS total_general_ledger,
            coalesce((
                SELECT sum(coalesce(auxiliary_balance, 0))
                FROM reconciliation_groups WHERE classification = 'RECONCILED'
            ), 0)::DECIMAL(38,12) AS total_reconciled,
            coalesce((
                SELECT sum(difference_amount) FROM reconciliation_groups
            ), 0)::DECIMAL(38,12) AS net_difference,
            coalesce((
                SELECT sum(abs(difference_amount)) FROM reconciliation_groups
            ), 0)::DECIMAL(38,12) AS absolute_difference,
            (SELECT count(*) FROM reconciliation_groups
                WHERE classification = 'RECONCILED') AS reconciled_group_count,
            (SELECT count(*) FROM reconciliation_groups
                WHERE classification <> 'RECONCILED') AS unreconciled_group_count,
            (SELECT count(*) FROM mapping_resolution
                WHERE mapping_status = 'UNMAPPED') AS unmapped_record_count,
            (SELECT count(*) FROM mapping_resolution
                WHERE mapping_status = 'AMBIGUOUS') AS ambiguous_mapping_count
        """,
    )[0]
    currencies = tuple(
        str(item["currency_code"])
        for item in _fetch_dicts(
            connection,
            """
            SELECT DISTINCT currency_code
            FROM (
                SELECT currency_code FROM valid_subledger
                UNION ALL
                SELECT currency_code FROM valid_ledger
            )
            WHERE currency_code IS NOT NULL
            ORDER BY currency_code
            """,
        )
    )
    return ReconciliationSummary(
        total_subledger_received=row["total_subledger_received"],
        total_subledger_accepted=row["total_subledger_accepted"],
        total_subledger_mapped=row["total_subledger_mapped"],
        total_subledger_unmapped=row["total_subledger_unmapped"],
        total_general_ledger=row["total_general_ledger"],
        total_reconciled=row["total_reconciled"],
        net_difference=row["net_difference"],
        absolute_difference=row["absolute_difference"],
        reconciled_group_count=int(row["reconciled_group_count"]),
        unreconciled_group_count=int(row["unreconciled_group_count"]),
        unmapped_record_count=int(row["unmapped_record_count"]),
        ambiguous_mapping_count=int(row["ambiguous_mapping_count"]),
        currencies_evaluated=currencies,
        dimensions_used=tuple(
            dimension.value for dimension in configuration.reconciliation_dimensions
        ),
    )


def _blocked_summary(summary: ReconciliationSummary) -> ReconciliationSummary:
    return summary.model_copy(
        update={
            "total_reconciled": _ZERO,
            "net_difference": _ZERO,
            "absolute_difference": _ZERO,
            "reconciled_group_count": 0,
            "unreconciled_group_count": 0,
        }
    )


def _group_finding(
    row: dict[str, Any],
    configuration: C30Configuration,
) -> C30Finding:
    finding_type = str(row["classification"])
    rule, title, description, evidence = {
        "DIFFERENCE_ABOVE_TOLERANCE": (
            RULE_DIFFERENCE,
            "Diferencia de conciliación por encima de tolerancia",
            "El saldo agregado del auxiliar difiere del saldo del mayor para las "
            "dimensiones indicadas, utilizando la tolerancia configurada.",
            C30EvidenceStrength.CONFIRMED_NUMERIC_DIFFERENCE,
        ),
        "GL_BALANCE_WITHOUT_SUBLEDGER": (
            RULE_GL_WITHOUT_SUBLEDGER,
            "Saldo del mayor sin auxiliar",
            "Existe saldo en una cuenta incluida en el alcance sin saldo "
            "correspondiente en el auxiliar.",
            C30EvidenceStrength.CONFIRMED_MISSING_COUNTERPART,
        ),
        "SUBLEDGER_BALANCE_WITHOUT_GL": (
            RULE_SUBLEDGER_WITHOUT_GL,
            "Saldo del auxiliar sin mayor",
            "Existe saldo mapeado en el auxiliar sin registro correspondiente en el mayor.",
            C30EvidenceStrength.CONFIRMED_MISSING_COUNTERPART,
        ),
    }[finding_type]
    dimensions = _dimensions(row)
    entity_reference = _entity_reference(dimensions)
    references = _split_references(
        row.get("auxiliary_references"),
        row.get("ledger_references"),
    )
    return C30Finding(
        test_code=TEST_CODE,
        rule_code=rule,
        finding_type=finding_type,
        entity_type="reconciliation_group",
        entity_reference=entity_reference,
        title=title,
        neutral_description=description,
        severity_suggestion=configuration.severity_suggestions.get(
            finding_type,
            "unclassified",
        ),
        evidence_strength=evidence,
        source_record_references=references,
        accounting_dimensions=dimensions,
        observed_values=_allowed_evidence(
            configuration,
            auxiliary_record_count=int(row.get("auxiliary_record_count") or 0),
            ledger_record_count=int(row.get("ledger_record_count") or 0),
        ),
        expected_values={"classification": "RECONCILED"},
        auxiliary_balance=row.get("auxiliary_balance"),
        ledger_balance=row.get("ledger_balance"),
        difference_amount=row.get("difference_amount"),
        difference_percentage=row.get("difference_percentage"),
        tolerance_used=_tolerance(configuration),
        cutoff_at=configuration.cutoff_at,
        source_systems=_split_references(
            row.get("auxiliary_source_systems"),
            row.get("ledger_source_systems"),
        ),
        mapping_reference=row.get("mapping_references"),
        review_required=True,
        deduplication_key_components={
            "test_code": TEST_CODE,
            "finding_type": finding_type,
            "entity_reference": entity_reference,
            "cutoff_date": configuration.cutoff_date.isoformat(),
        },
    )


def _mapping_finding(
    row: dict[str, Any],
    configuration: C30Configuration,
) -> C30Finding:
    ambiguous = row["mapping_status"] == "AMBIGUOUS"
    finding_type = "AMBIGUOUS_MAPPING" if ambiguous else "UNMAPPED_SUBLEDGER_RECORDS"
    dimensions = {
        "accounting_account": row.get("accounting_account"),
        "currency_code": row.get("currency_code"),
        "branch_code": row.get("branch_code"),
        "cost_center": row.get("cost_center"),
        "product_code": row.get("product_code"),
        "portfolio_type": row.get("portfolio_type"),
        "component_type": row.get("component_type"),
    }
    entity_reference = str(row["source_record_reference"])
    return C30Finding(
        test_code=TEST_CODE,
        rule_code=RULE_AMBIGUOUS_MAPPING if ambiguous else RULE_UNMAPPED,
        finding_type=finding_type,
        entity_type="subledger_record",
        entity_reference=entity_reference,
        title="Mapeo contable ambiguo" if ambiguous else "Registro del auxiliar sin mapeo",
        neutral_description=(
            "Más de una cuenta destino obtuvo la misma precedencia; no se seleccionó "
            "una regla arbitraria."
            if ambiguous
            else "El registro no pudo asociarse mediante una regla de mapeo vigente."
        ),
        severity_suggestion=configuration.severity_suggestions.get(
            finding_type,
            "unclassified",
        ),
        evidence_strength=(
            C30EvidenceStrength.AMBIGUOUS_MAPPING
            if ambiguous
            else C30EvidenceStrength.CONFIRMED_UNMAPPED_BALANCE
        ),
        source_record_references=(entity_reference,),
        accounting_dimensions=dimensions,
        observed_values=_allowed_evidence(
            configuration,
            top_candidate_count=int(row["top_candidate_count"]),
            target_account_count=int(row["target_account_count"]),
        ),
        expected_values={"mapping_status": "MAPPED"},
        auxiliary_balance=row["amount"],
        ledger_balance=None,
        difference_amount=None,
        difference_percentage=None,
        tolerance_used=_tolerance(configuration),
        cutoff_at=configuration.cutoff_at,
        source_systems=(str(row["source_system"]),),
        mapping_reference=row.get("mapping_reference"),
        review_required=True,
        deduplication_key_components={
            "test_code": TEST_CODE,
            "finding_type": finding_type,
            "source_record_reference": entity_reference,
            "cutoff_date": configuration.cutoff_date.isoformat(),
        },
    )


def _quality_findings(
    issues: tuple[Any, ...],
    configuration: C30Configuration,
) -> Iterable[C30Finding]:
    invalid_codes = {
        "INVALID_AMOUNT",
        "NULL_AMOUNT",
        "EMPTY_GL_ACCOUNT",
        "EMPTY_CURRENCY",
        "INVALID_CURRENCY",
        "INVALID_AS_OF_DATE",
        "DUPLICATE_RECORD",
        "NUMERIC_ACCOUNT_CODE",
    }
    for issue in issues:
        if issue.code == "CUTOFF_MISMATCH":
            finding_type = "CUTOFF_MISMATCH"
            evidence = C30EvidenceStrength.CUTOFF_INCOMPATIBLE
            rule = RULE_CUTOFF
            title = "Fecha de corte incompatible"
        elif issue.code in invalid_codes:
            finding_type = "INVALID_OR_INCOMPLETE_DATA"
            evidence = C30EvidenceStrength.DATA_QUALITY_EXCEPTION
            rule = RULE_INVALID_DATA
            title = "Datos inválidos o incompletos"
        else:
            continue
        entity_reference = f"{issue.source}:{issue.code}"
        yield C30Finding(
            test_code=TEST_CODE,
            rule_code=rule,
            finding_type=finding_type,
            entity_type="source_quality",
            entity_reference=entity_reference,
            title=title,
            neutral_description=issue.description,
            severity_suggestion=configuration.severity_suggestions.get(
                finding_type,
                "unclassified",
            ),
            evidence_strength=evidence,
            source_record_references=issue.masked_record_references,
            accounting_dimensions={},
            observed_values={"affected_count": issue.affected_count},
            expected_values={"quality_issue_absent": True},
            auxiliary_balance=None,
            ledger_balance=None,
            difference_amount=issue.affected_amount,
            difference_percentage=None,
            tolerance_used=_tolerance(configuration),
            cutoff_at=configuration.cutoff_at,
            source_systems=(issue.source,),
            mapping_reference=None,
            review_required=True,
            deduplication_key_components={
                "test_code": TEST_CODE,
                "finding_type": finding_type,
                "source": issue.source,
                "quality_code": issue.code,
                "cutoff_date": configuration.cutoff_date.isoformat(),
            },
        )


def _classification_counts(
    summary: ReconciliationSummary,
    findings: tuple[C30Finding, ...],
    collector: C30QualityCollector,
) -> dict[str, int]:
    keys = (
        "RECONCILED",
        "DIFFERENCE_ABOVE_TOLERANCE",
        "UNMAPPED_SUBLEDGER_RECORDS",
        "GL_BALANCE_WITHOUT_SUBLEDGER",
        "SUBLEDGER_BALANCE_WITHOUT_GL",
        "AMBIGUOUS_MAPPING",
        "CUTOFF_MISMATCH",
        "INVALID_OR_INCOMPLETE_DATA",
    )
    counts = dict.fromkeys(keys, 0)
    counts["RECONCILED"] = summary.reconciled_group_count
    for finding in findings:
        counts[finding.finding_type] += 1
    if not findings:
        counts["CUTOFF_MISMATCH"] = collector.count_for("CUTOFF_MISMATCH")
    return counts


def _parameters(configuration: C30Configuration) -> dict[str, Any]:
    return {
        "cutoff_at": configuration.cutoff_at.isoformat(),
        "timezone": configuration.timezone,
        "maximum_source_age_days": configuration.maximum_source_age_days,
        "reconciliation_dimensions": [
            dimension.value for dimension in configuration.reconciliation_dimensions
        ],
        "auxiliary_amount_definition": [
            component.value for component in configuration.auxiliary_amount_definition.components
        ],
        "ledger_amount_definition": configuration.ledger_amount_definition.field.value,
        "sign_convention": configuration.sign_convention.value,
        "absolute_tolerance": str(configuration.absolute_tolerance),
        "relative_tolerance": (
            str(configuration.relative_tolerance)
            if configuration.relative_tolerance is not None
            else None
        ),
        "tolerance_mode": configuration.tolerance_mode.value,
        "currencies": [rule.currency_code for rule in configuration.currency_rules],
        "mapping_precedence": [dimension.value for dimension in configuration.mapping_precedence],
        "include_zero_balances": configuration.include_zero_balances,
        "allowed_statuses": list(configuration.allowed_statuses),
        "excluded_statuses": list(configuration.excluded_statuses),
        "decimal_precision": configuration.decimal_precision,
        "decimal_scale": configuration.decimal_scale,
    }


def _warnings(configuration: C30Configuration) -> tuple[str, ...]:
    warnings = [
        "Las tolerancias, signos, componentes, dimensiones, estados y cuentas son "
        "parámetros suministrados por el caller; la biblioteca no los convierte en "
        "política institucional.",
        "No se aplican conversiones de moneda ni explicaciones automáticas de diferencias.",
        "Una excepción requiere revisión y no prueba fraude, faltante ni error "
        "contable definitivo.",
    ]
    if configuration.relative_tolerance is not None:
        warnings.append(
            "La tolerancia relativa usa el valor absoluto del saldo del mayor como base; "
            "cuando es cero se aplica únicamente la tolerancia absoluta."
        )
    return tuple(warnings)


def _tolerance(configuration: C30Configuration) -> ToleranceUsed:
    return ToleranceUsed(
        absolute=configuration.absolute_tolerance,
        relative=configuration.relative_tolerance,
        mode=configuration.tolerance_mode.value,
    )


def _dimensions(row: dict[str, Any]) -> dict[str, str | None]:
    return {
        "accounting_account": row.get("accounting_account"),
        "currency_code": row.get("currency_code"),
        "branch_code": row.get("branch_code"),
        "cost_center": row.get("cost_center"),
        "product_code": row.get("product_code"),
        "portfolio_type": row.get("portfolio_type"),
        "component_type": row.get("component_type"),
    }


def _entity_reference(dimensions: dict[str, str | None]) -> str:
    return "|".join(f"{key}={value or '<none>'}" for key, value in dimensions.items())


def _split_references(*values: object) -> tuple[str, ...]:
    output: set[str] = set()
    for value in values:
        if value is None:
            continue
        output.update(part for part in str(value).split("|") if part)
    return tuple(sorted(output))


def _allowed_evidence(
    configuration: C30Configuration,
    **values: Any,
) -> dict[str, Any]:
    allowed = set(configuration.evidence_fields)
    return {key: value for key, value in values.items() if key in allowed}


def _fetch_dicts(
    connection: duckdb.DuckDBPyConnection,
    query: str,
) -> list[dict[str, Any]]:
    cursor = connection.execute(query)
    columns = [description[0] for description in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def _scalar_int(connection: duckdb.DuckDBPyConnection, query: str) -> int:
    row = connection.execute(query).fetchone()
    return int(row[0]) if row else 0
