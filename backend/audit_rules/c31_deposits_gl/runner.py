"""Execute C-31 using ephemeral DuckDB state."""

from __future__ import annotations

from datetime import UTC
from decimal import Decimal
from typing import Any

import duckdb

from audit_rules.c31_deposits_gl.contracts import (
    C31Configuration,
    C31Sources,
    DormantAccountTreatment,
)
from audit_rules.c31_deposits_gl.definition import (
    IMPLEMENTATION_VERSION,
    RULE_AMBIGUOUS,
    RULE_CUTOFF,
    RULE_DIFFERENCE,
    RULE_GL_WITHOUT_SOURCE,
    RULE_INVALID,
    RULE_SOURCE_WITHOUT_GL,
    RULE_UNMAPPED,
    TEST_CODE,
    TEST_NAME,
)
from audit_rules.c31_deposits_gl.normalization import prepare_c31_sources
from audit_rules.c31_deposits_gl.results import (
    C31AuditTestResult,
    C31ReconciliationSummary,
)
from audit_rules.common.contracts import ExecutionContext
from audit_rules.common.exceptions import RuleExecutionError
from audit_rules.common.reconciliation.contracts import SignConvention
from audit_rules.common.reconciliation.quality import FinancialQualityCollector
from audit_rules.common.reconciliation.results import (
    FinancialEvidenceStrength,
    FinancialFinding,
    ToleranceApplied,
)
from audit_rules.common.reconciliation.runtime import (
    EngineSettings,
    collect_sql_quality,
    execute_sql,
    fetch_dicts,
    initialize_engine,
    source_counts,
)
from audit_rules.common.results import ExecutionStatus

_ZERO = Decimal(0)


def run_c31(
    sources: C31Sources,
    configuration: C31Configuration,
    execution_context: ExecutionContext,
) -> C31AuditTestResult:
    """Execute C-31 deterministically with no external side effects."""
    collector = FinancialQualityCollector(
        frozenset(configuration.quality_rules),
        configuration.max_quality_references,
    )
    prepared = prepare_c31_sources(sources, configuration, collector)
    settings = _settings(configuration)
    excluded_statuses = configuration.excluded_account_statuses
    if configuration.treatment_of_dormant_accounts is DormantAccountTreatment.EXCLUDE:
        excluded_statuses = (*excluded_statuses, "DORMANT")

    try:
        with duckdb.connect(":memory:") as connection:
            initialize_engine(
                connection,
                source=prepared[0],
                accounting=prepared[1],
                mapping=prepared[2],
                settings=settings,
                currency_rules=configuration.currency_rules,
                dimensions=tuple(item.value for item in configuration.reconciliation_dimensions),
                mapping_precedence=tuple(item.value for item in configuration.mapping_precedence),
                included_products=configuration.included_products,
                excluded_products=configuration.excluded_products,
                included_statuses=configuration.included_account_statuses,
                excluded_statuses=excluded_statuses,
                included_modules=(),
                excluded_modules=(),
                included_balance_types=(),
                allowed_sign_multipliers=(Decimal(1),),
                tolerance_rules=configuration.tolerance_rules,
            )
            execute_sql(connection, rule_package="audit_rules.c31_deposits_gl")
            collect_sql_quality(connection, collector)
            counts = source_counts(
                connection,
                (
                    "deposit_subledger",
                    "general_ledger_deposit_balances",
                    "deposit_account_mapping",
                ),
            )
            summaries = tuple(batch.summary(*counts[batch.name]) for batch in prepared)
            summary = _summary(connection, configuration)
            group_rows = fetch_dicts(
                connection,
                "SELECT * FROM reconciliation_groups WHERE classification <> 'RECONCILED'",
            )
            mapping_rows = fetch_dicts(
                connection,
                """
                SELECT * FROM mapping_resolution
                WHERE mapping_status IN ('UNMAPPED', 'AMBIGUOUS')
                ORDER BY row_ref
                """,
            )
            evaluated_row = connection.execute(
                """
                SELECT
                    (SELECT count(*) FROM mapping_resolution
                        WHERE mapping_status = 'MAPPED')
                    + (SELECT count(*) FROM scoped_accounting)
                """
            ).fetchone()
            evaluated = int(evaluated_row[0]) if evaluated_row is not None else 0
    except duckdb.Error as exc:
        raise RuleExecutionError("DuckDB could not execute the C-31 rule") from exc

    issues = collector.issues()
    if collector.has_blocking():
        status = ExecutionStatus.BLOCKED
        findings: tuple[FinancialFinding, ...] = ()
        evaluated = 0
        summary = _blocked_summary(summary)
    else:
        status = ExecutionStatus.COMPLETED
        findings = tuple(
            sorted(
                (
                    *(_group_finding(row, configuration) for row in group_rows),
                    *(_mapping_finding(row, configuration) for row in mapping_rows),
                    *(_quality_findings(issues, configuration)),
                ),
                key=lambda item: (
                    item.finding_type,
                    item.entity_reference,
                    item.source_record_references,
                ),
            )
        )
    return C31AuditTestResult(
        test_code=TEST_CODE,
        test_name=TEST_NAME,
        execution_id=execution_context.execution_id,
        execution_status=status,
        started_at=execution_context.started_at,
        completed_at=execution_context.completed_at,
        cutoff_at=configuration.cutoff_at,
        records_received=sum(batch.records_received for batch in prepared),
        records_accepted=sum(item.records_accepted for item in summaries),
        records_rejected=sum(item.records_rejected for item in summaries),
        records_evaluated=evaluated,
        findings_count=len(findings),
        findings=findings,
        data_quality_issues=issues,
        warnings=_warnings(configuration),
        parameters_used=_parameters(configuration),
        source_summaries=summaries,
        implementation_version=IMPLEMENTATION_VERSION,
        reconciliation_summary=summary,
        classification_counts=_classification_counts(summary, findings, collector),
    )


def _settings(configuration: C31Configuration) -> EngineSettings:
    source_multiplier = (
        Decimal(-1)
        if (configuration.liability_sign_convention is SignConvention.INVERT_SOURCE)
        else Decimal(1)
    )
    accounting_multiplier = (
        Decimal(-1)
        if (configuration.liability_sign_convention is SignConvention.INVERT_ACCOUNTING)
        else Decimal(1)
    )
    return EngineSettings(
        cutoff_at=configuration.cutoff_at.astimezone(UTC),
        cutoff_date=configuration.cutoff_date,
        decimal_precision=configuration.decimal_precision,
        decimal_scale=configuration.decimal_scale,
        source_multiplier=source_multiplier,
        accounting_multiplier=accounting_multiplier,
        include_zero_balances=configuration.include_zero_balances,
        selected_component_count=len(configuration.deposit_amount_definition.components),
        absolute_tolerance=configuration.absolute_tolerance,
        relative_tolerance=configuration.relative_tolerance,
        tolerance_mode=configuration.tolerance_mode.value,
    )


def _summary(
    connection: duckdb.DuckDBPyConnection,
    configuration: C31Configuration,
) -> C31ReconciliationSummary:
    row = fetch_dicts(
        connection,
        """
        SELECT
            coalesce((SELECT sum(amount) FROM normalized_source
                WHERE amount IS NOT NULL), 0)::DECIMAL(38,12) AS received,
            coalesce((SELECT sum(amount) FROM valid_source), 0)::DECIMAL(38,12)
                AS accepted,
            coalesce((SELECT sum(amount * mapping_sign_multiplier)
                FROM mapping_resolution WHERE mapping_status = 'MAPPED'), 0)
                ::DECIMAL(38,12) AS mapped,
            coalesce((SELECT sum(amount) FROM mapping_resolution
                WHERE mapping_status = 'UNMAPPED'), 0)::DECIMAL(38,12) AS unmapped,
            coalesce((SELECT sum(amount) FROM scoped_accounting), 0)::DECIMAL(38,12)
                AS accounting,
            coalesce((SELECT sum(coalesce(source_balance, 0))
                FROM reconciliation_groups WHERE classification = 'RECONCILED'), 0)
                ::DECIMAL(38,12) AS reconciled,
            coalesce((SELECT sum(difference_amount) FROM reconciliation_groups), 0)
                ::DECIMAL(38,12) AS net_difference,
            coalesce((SELECT sum(abs(difference_amount)) FROM reconciliation_groups), 0)
                ::DECIMAL(38,12) AS absolute_difference,
            (SELECT count(*) FROM reconciliation_groups
                WHERE classification = 'RECONCILED') AS reconciled_count,
            (SELECT count(*) FROM reconciliation_groups
                WHERE classification <> 'RECONCILED') AS unreconciled_count,
            (SELECT count(*) FROM mapping_resolution
                WHERE mapping_status = 'UNMAPPED') AS unmapped_count,
            (SELECT count(*) FROM mapping_resolution
                WHERE mapping_status = 'AMBIGUOUS') AS ambiguous_count
        """,
    )[0]
    products = _distinct(connection, "product_code")
    currencies = _distinct(connection, "currency_code")
    return C31ReconciliationSummary(
        total_deposit_subledger_received=row["received"],
        total_deposit_subledger_accepted=row["accepted"],
        total_deposit_subledger_mapped=row["mapped"],
        total_deposit_subledger_unmapped=row["unmapped"],
        total_general_ledger=row["accounting"],
        total_reconciled=row["reconciled"],
        net_difference=row["net_difference"],
        absolute_difference=row["absolute_difference"],
        reconciled_group_count=int(row["reconciled_count"]),
        unreconciled_group_count=int(row["unreconciled_count"]),
        unmapped_record_count=int(row["unmapped_count"]),
        ambiguous_mapping_count=int(row["ambiguous_count"]),
        products_evaluated=products,
        currencies_evaluated=currencies,
        dimensions_used=tuple(item.value for item in configuration.reconciliation_dimensions),
    )


def _distinct(connection: duckdb.DuckDBPyConnection, column: str) -> tuple[str, ...]:
    rows = connection.execute(
        f"""
        SELECT DISTINCT {column} FROM (
            SELECT {column} FROM valid_source
            UNION ALL
            SELECT {column} FROM valid_accounting
        )
        WHERE {column} IS NOT NULL ORDER BY {column}
        """
    ).fetchall()
    return tuple(str(row[0]) for row in rows)


def _blocked_summary(summary: C31ReconciliationSummary) -> C31ReconciliationSummary:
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
    configuration: C31Configuration,
) -> FinancialFinding:
    finding_type = str(row["classification"])
    rule, title, description, evidence = {
        "DIFFERENCE_ABOVE_TOLERANCE": (
            RULE_DIFFERENCE,
            "Diferencia de captaciones por encima de tolerancia",
            "El saldo agregado del auxiliar de captaciones difiere del saldo "
            "registrado en el mayor para las dimensiones indicadas.",
            FinancialEvidenceStrength.CONFIRMED_NUMERIC_DIFFERENCE,
        ),
        "GL_BALANCE_WITHOUT_DEPOSIT_SUBLEDGER": (
            RULE_GL_WITHOUT_SOURCE,
            "Saldo del mayor sin auxiliar de captaciones",
            "Existe saldo contable en alcance sin saldo correspondiente en el auxiliar.",
            FinancialEvidenceStrength.CONFIRMED_MISSING_COUNTERPART,
        ),
        "DEPOSIT_SUBLEDGER_WITHOUT_GL_BALANCE": (
            RULE_SOURCE_WITHOUT_GL,
            "Saldo de captaciones sin mayor",
            "Existe saldo mapeado del auxiliar sin contraparte en el mayor.",
            FinancialEvidenceStrength.CONFIRMED_MISSING_COUNTERPART,
        ),
    }[finding_type]
    dimensions = _dimensions(row)
    entity = _entity(dimensions)
    return FinancialFinding(
        test_code=TEST_CODE,
        rule_code=rule,
        finding_type=finding_type,
        entity_type="deposit_reconciliation_group",
        entity_reference=entity,
        title=title,
        neutral_description=description,
        severity_suggestion=configuration.severity_suggestions.get(finding_type, "unclassified"),
        evidence_strength=evidence,
        source_record_references=_split(
            row.get("source_references"), row.get("accounting_references")
        ),
        accounting_dimensions=dimensions,
        observed_values={
            "source_record_count": int(row.get("source_record_count") or 0),
            "accounting_record_count": int(row.get("accounting_record_count") or 0),
        },
        expected_values={"classification": "RECONCILED"},
        source_balance=row.get("source_balance"),
        accounting_balance=row.get("accounting_balance"),
        difference_amount=row.get("difference_amount"),
        difference_percentage=row.get("difference_percentage"),
        tolerance_used=_tolerance(row),
        cutoff_at=configuration.cutoff_at,
        source_systems=_split(row.get("source_systems"), row.get("accounting_source_systems")),
        mapping_reference=row.get("mapping_references"),
        review_required=True,
        deduplication_key_components={
            "test_code": TEST_CODE,
            "finding_type": finding_type,
            "entity_reference": entity,
            "cutoff_date": configuration.cutoff_date.isoformat(),
        },
    )


def _mapping_finding(
    row: dict[str, Any],
    configuration: C31Configuration,
) -> FinancialFinding:
    ambiguous = row["mapping_status"] == "AMBIGUOUS"
    finding_type = "AMBIGUOUS_DEPOSIT_MAPPING" if ambiguous else "UNMAPPED_DEPOSIT_RECORDS"
    reference = str(row["source_record_reference"])
    return FinancialFinding(
        test_code=TEST_CODE,
        rule_code=RULE_AMBIGUOUS if ambiguous else RULE_UNMAPPED,
        finding_type=finding_type,
        entity_type="deposit_subledger_record",
        entity_reference=reference,
        title="Mapeo de captaciones ambiguo" if ambiguous else "Captación sin mapeo",
        neutral_description=(
            "Las mejores reglas conducen a cuentas o signos distintos; no se eligió "
            "una regla arbitraria."
            if ambiguous
            else "El registro no encontró una regla de mapeo vigente."
        ),
        severity_suggestion=configuration.severity_suggestions.get(finding_type, "unclassified"),
        evidence_strength=(
            FinancialEvidenceStrength.AMBIGUOUS_MAPPING
            if ambiguous
            else FinancialEvidenceStrength.CONFIRMED_UNMAPPED_BALANCE
        ),
        source_record_references=(reference,),
        accounting_dimensions=_dimensions(row),
        observed_values={
            "top_candidate_count": int(row["top_candidate_count"]),
            "target_account_count": int(row["target_account_count"]),
        },
        expected_values={"mapping_status": "MAPPED"},
        source_balance=row["amount"],
        accounting_balance=None,
        difference_amount=None,
        difference_percentage=None,
        tolerance_used=_global_tolerance(configuration),
        cutoff_at=configuration.cutoff_at,
        source_systems=(str(row["source_system"]),),
        mapping_reference=row.get("mapping_reference"),
        review_required=True,
        deduplication_key_components={
            "test_code": TEST_CODE,
            "finding_type": finding_type,
            "source_record_reference": reference,
            "cutoff_date": configuration.cutoff_date.isoformat(),
        },
    )


def _quality_findings(
    issues: tuple[Any, ...],
    configuration: C31Configuration,
) -> tuple[FinancialFinding, ...]:
    output: list[FinancialFinding] = []
    invalid_codes = {
        "INVALID_AMOUNT",
        "NULL_AMOUNT",
        "FLOAT_AMOUNT_NOT_ALLOWED",
        "EXCESSIVE_DECIMAL_SCALE",
        "EXCESSIVE_DECIMAL_PRECISION",
        "EMPTY_ACCOUNT",
        "DUPLICATE_RECORD",
    }
    for issue in issues:
        if issue.code == "CUTOFF_MISMATCH":
            finding_type = "CUTOFF_MISMATCH"
            rule = RULE_CUTOFF
            evidence = FinancialEvidenceStrength.CUTOFF_INCOMPATIBLE
        elif issue.code in invalid_codes:
            finding_type = "INVALID_OR_INCOMPLETE_DATA"
            rule = RULE_INVALID
            evidence = FinancialEvidenceStrength.DATA_QUALITY_EXCEPTION
        else:
            continue
        entity = f"{issue.source}:{issue.code}"
        output.append(
            FinancialFinding(
                test_code=TEST_CODE,
                rule_code=rule,
                finding_type=finding_type,
                entity_type="source_quality",
                entity_reference=entity,
                title="Excepción de calidad de C-31",
                neutral_description=issue.description,
                severity_suggestion=configuration.severity_suggestions.get(
                    finding_type, "unclassified"
                ),
                evidence_strength=evidence,
                source_record_references=issue.masked_record_references,
                accounting_dimensions={},
                observed_values={"affected_count": issue.affected_count},
                expected_values={"quality_issue_absent": True},
                source_balance=None,
                accounting_balance=None,
                difference_amount=issue.affected_amount,
                difference_percentage=None,
                tolerance_used=_global_tolerance(configuration),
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
        )
    return tuple(output)


def _tolerance(row: dict[str, Any]) -> ToleranceApplied:
    return ToleranceApplied(
        absolute=row["absolute_tolerance"],
        relative=row["relative_tolerance"],
        mode=str(row["tolerance_mode"]),
        rule_reference=str(row["rule_id"]),
        relative_base_amount=row.get("accounting_balance"),
    )


def _global_tolerance(configuration: C31Configuration) -> ToleranceApplied:
    return ToleranceApplied(
        absolute=configuration.absolute_tolerance,
        relative=configuration.relative_tolerance,
        mode=configuration.tolerance_mode.value,
        rule_reference="__global__",
        relative_base_amount=None,
    )


def _dimensions(row: dict[str, Any]) -> dict[str, str | None]:
    return {
        "accounting_account": row.get("accounting_account", row.get("target_accounting_account")),
        "currency_code": row.get("currency_code"),
        "branch_code": row.get("branch_code"),
        "cost_center": row.get("cost_center"),
        "product_code": row.get("product_code"),
        "deposit_type": row.get("source_type"),
        "component_type": row.get("component_type"),
    }


def _entity(dimensions: dict[str, str | None]) -> str:
    return "|".join(f"{key}={value or '<none>'}" for key, value in dimensions.items())


def _split(*values: object) -> tuple[str, ...]:
    output: set[str] = set()
    for value in values:
        if value is not None:
            output.update(part for part in str(value).split("|") if part)
    return tuple(sorted(output))


def _warnings(configuration: C31Configuration) -> tuple[str, ...]:
    warnings = [
        "Los productos, estados, componentes, signos y tolerancias proceden de "
        "configuración aprobada por el caller; no son política institucional.",
        "C-31 detecta excepciones y no determina fraude, desvío ni responsabilidad.",
        "No se convierten monedas ni se explican automáticamente diferencias.",
    ]
    if configuration.treatment_of_dormant_accounts is DormantAccountTreatment.REVIEW:
        warnings.append("Las cuentas dormidas se incluyeron y requieren revisión.")
    return tuple(warnings)


def _parameters(configuration: C31Configuration) -> dict[str, Any]:
    return {
        "cutoff_at": configuration.cutoff_at.isoformat(),
        "timezone": configuration.timezone,
        "deposit_amount_definition": [
            item.value for item in configuration.deposit_amount_definition.components
        ],
        "ledger_amount_definition": configuration.ledger_amount_definition.field.value,
        "liability_sign_convention": configuration.liability_sign_convention.value,
        "absolute_tolerance": str(configuration.absolute_tolerance),
        "relative_tolerance": (
            str(configuration.relative_tolerance)
            if configuration.relative_tolerance is not None
            else None
        ),
        "tolerance_mode": configuration.tolerance_mode.value,
        "tolerance_rule_ids": [rule.rule_id for rule in configuration.tolerance_rules],
        "reconciliation_dimensions": [
            item.value for item in configuration.reconciliation_dimensions
        ],
        "mapping_precedence": [item.value for item in configuration.mapping_precedence],
        "included_products": list(configuration.included_products),
        "excluded_products": list(configuration.excluded_products),
        "included_account_statuses": list(configuration.included_account_statuses),
        "excluded_account_statuses": list(configuration.excluded_account_statuses),
        "treatment_of_dormant_accounts": (configuration.treatment_of_dormant_accounts.value),
        "treatment_of_blocked_balances": (configuration.treatment_of_blocked_balances.value),
        "treatment_of_accrued_interest": (configuration.treatment_of_accrued_interest.value),
        "decimal_precision": configuration.decimal_precision,
        "decimal_scale": configuration.decimal_scale,
    }


def _classification_counts(
    summary: C31ReconciliationSummary,
    findings: tuple[FinancialFinding, ...],
    collector: FinancialQualityCollector,
) -> dict[str, int]:
    keys = (
        "RECONCILED",
        "DIFFERENCE_ABOVE_TOLERANCE",
        "UNMAPPED_DEPOSIT_RECORDS",
        "GL_BALANCE_WITHOUT_DEPOSIT_SUBLEDGER",
        "DEPOSIT_SUBLEDGER_WITHOUT_GL_BALANCE",
        "AMBIGUOUS_DEPOSIT_MAPPING",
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
