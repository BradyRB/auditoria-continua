"""Execute C-32 using ephemeral DuckDB state."""

from __future__ import annotations

from datetime import UTC
from decimal import Decimal
from typing import Any

import duckdb

from audit_rules.c32_core_accounting.contracts import (
    C32Configuration,
    C32Sources,
    UnmappedRecordTreatment,
)
from audit_rules.c32_core_accounting.definition import (
    IMPLEMENTATION_VERSION,
    RULE_ACCOUNTING_WITHOUT_CORE,
    RULE_AMBIGUOUS,
    RULE_CORE_WITHOUT_ACCOUNTING,
    RULE_CUTOFF,
    RULE_DIFFERENCE,
    RULE_DUPLICATE_MAPPING,
    RULE_INVALID,
    RULE_UNMAPPED,
    TEST_CODE,
    TEST_NAME,
)
from audit_rules.c32_core_accounting.normalization import prepare_c32_sources
from audit_rules.c32_core_accounting.results import (
    C32AuditTestResult,
    C32ReconciliationSummary,
)
from audit_rules.common.contracts import ExecutionContext
from audit_rules.common.exceptions import RuleExecutionError
from audit_rules.common.reconciliation.contracts import SignConvention
from audit_rules.common.reconciliation.quality import FinancialQualityCollector
from audit_rules.common.reconciliation.results import (
    FinancialEvidenceStrength,
    FinancialFinding,
    FinancialQualityIssue,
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


def run_c32(
    sources: C32Sources,
    configuration: C32Configuration,
    execution_context: ExecutionContext,
) -> C32AuditTestResult:
    """Execute C-32 deterministically with no external side effects."""
    blocking = set(configuration.quality_rules)
    if configuration.treatment_of_unmapped_records is UnmappedRecordTreatment.BLOCK:
        blocking.add("UNMAPPED_CORE_BALANCE")
    collector = FinancialQualityCollector(
        frozenset(blocking),
        configuration.max_quality_references,
    )
    prepared = prepare_c32_sources(sources, configuration, collector)
    try:
        with duckdb.connect(":memory:") as connection:
            initialize_engine(
                connection,
                source=prepared[0],
                accounting=prepared[1],
                mapping=prepared[2],
                settings=_settings(configuration),
                currency_rules=configuration.currency_rules,
                dimensions=tuple(item.value for item in configuration.reconciliation_dimensions),
                mapping_precedence=tuple(item.value for item in configuration.mapping_precedence),
                included_products=configuration.included_products,
                excluded_products=(),
                included_statuses=(),
                excluded_statuses=(),
                included_modules=configuration.included_modules,
                excluded_modules=configuration.excluded_modules,
                included_balance_types=configuration.included_balance_types,
                allowed_sign_multipliers=configuration.allowed_sign_multipliers,
                tolerance_rules=configuration.tolerance_rules,
            )
            execute_sql(connection, rule_package="audit_rules.c32_core_accounting")
            collect_sql_quality(connection, collector)
            counts = source_counts(
                connection,
                (
                    "core_balances",
                    "accounting_system_balances",
                    "core_accounting_mapping",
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
        raise RuleExecutionError("DuckDB could not execute the C-32 rule") from exc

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
    return C32AuditTestResult(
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
        warnings=_warnings(),
        parameters_used=_parameters(configuration),
        source_summaries=summaries,
        implementation_version=IMPLEMENTATION_VERSION,
        reconciliation_summary=summary,
        classification_counts=_classification_counts(summary, findings),
    )


def _settings(configuration: C32Configuration) -> EngineSettings:
    source_multiplier = (
        Decimal(-1)
        if (configuration.sign_convention is SignConvention.INVERT_SOURCE)
        else Decimal(1)
    )
    accounting_multiplier = (
        Decimal(-1)
        if (configuration.sign_convention is SignConvention.INVERT_ACCOUNTING)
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
        selected_component_count=1,
        absolute_tolerance=configuration.absolute_tolerance,
        relative_tolerance=configuration.relative_tolerance,
        tolerance_mode=configuration.tolerance_mode.value,
    )


def _summary(
    connection: duckdb.DuckDBPyConnection,
    configuration: C32Configuration,
) -> C32ReconciliationSummary:
    row = fetch_dicts(
        connection,
        """
        SELECT
            coalesce((SELECT sum(amount) FROM normalized_source
                WHERE amount IS NOT NULL), 0)::DECIMAL(38,12) AS core_received,
            coalesce((SELECT sum(amount) FROM valid_source), 0)::DECIMAL(38,12)
                AS core_accepted,
            coalesce((SELECT sum(amount * mapping_sign_multiplier)
                FROM mapping_resolution WHERE mapping_status = 'MAPPED'), 0)
                ::DECIMAL(38,12) AS core_mapped,
            coalesce((SELECT sum(amount) FROM mapping_resolution
                WHERE mapping_status = 'UNMAPPED'), 0)::DECIMAL(38,12)
                AS core_unmapped,
            coalesce((SELECT sum(amount) FROM normalized_accounting
                WHERE amount IS NOT NULL), 0)::DECIMAL(38,12)
                AS accounting_received,
            coalesce((SELECT sum(amount) FROM valid_accounting), 0)::DECIMAL(38,12)
                AS accounting_accepted,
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
                WHERE mapping_status = 'AMBIGUOUS') AS ambiguous_count,
            (SELECT count(*) FROM normalized_mapping
                WHERE duplicate_rule_count > 1) AS duplicate_count
        """,
    )[0]
    return C32ReconciliationSummary(
        total_core_received=row["core_received"],
        total_core_accepted=row["core_accepted"],
        total_core_mapped=row["core_mapped"],
        total_core_unmapped=row["core_unmapped"],
        total_accounting_received=row["accounting_received"],
        total_accounting_accepted=row["accounting_accepted"],
        total_reconciled=row["reconciled"],
        net_difference=row["net_difference"],
        absolute_difference=row["absolute_difference"],
        reconciled_group_count=int(row["reconciled_count"]),
        unreconciled_group_count=int(row["unreconciled_count"]),
        unmapped_record_count=int(row["unmapped_count"]),
        ambiguous_mapping_count=int(row["ambiguous_count"]),
        duplicate_mapping_count=int(row["duplicate_count"]),
        modules_evaluated=_distinct(connection, "module_code"),
        products_evaluated=_distinct(connection, "product_code"),
        balance_types_evaluated=_distinct(connection, "balance_type"),
        currencies_evaluated=_distinct(connection, "currency_code"),
        dimensions_used=tuple(item.value for item in configuration.reconciliation_dimensions),
    )


def _distinct(connection: duckdb.DuckDBPyConnection, column: str) -> tuple[str, ...]:
    allowed = {"module_code", "product_code", "balance_type", "currency_code"}
    if column not in allowed:
        raise ValueError("unsupported summary dimension")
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


def _blocked_summary(summary: C32ReconciliationSummary) -> C32ReconciliationSummary:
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
    configuration: C32Configuration,
) -> FinancialFinding:
    finding_type = str(row["classification"])
    rule, title, description, evidence = {
        "DIFFERENCE_ABOVE_TOLERANCE": (
            RULE_DIFFERENCE,
            "Diferencia entre core y sistema contable",
            "El saldo del core dentro del alcance configurado difiere del saldo "
            "equivalente registrado en el sistema contable.",
            FinancialEvidenceStrength.CONFIRMED_NUMERIC_DIFFERENCE,
        ),
        "ACCOUNTING_BALANCE_WITHOUT_CORE": (
            RULE_ACCOUNTING_WITHOUT_CORE,
            "Saldo contable sin contraparte del core",
            "Existe saldo contable en alcance sin saldo equivalente del core.",
            FinancialEvidenceStrength.CONFIRMED_MISSING_COUNTERPART,
        ),
        "CORE_BALANCE_WITHOUT_ACCOUNTING": (
            RULE_CORE_WITHOUT_ACCOUNTING,
            "Saldo del core sin contraparte contable",
            "Existe saldo mapeado del core sin contraparte en el sistema contable.",
            FinancialEvidenceStrength.CONFIRMED_MISSING_COUNTERPART,
        ),
    }[finding_type]
    dimensions = _dimensions(row)
    entity = _entity(dimensions)
    return FinancialFinding(
        test_code=TEST_CODE,
        rule_code=rule,
        finding_type=finding_type,
        entity_type="core_accounting_group",
        entity_reference=entity,
        title=title,
        neutral_description=description,
        severity_suggestion=configuration.severity_suggestions.get(
            finding_type,
            "unclassified",
        ),
        evidence_strength=evidence,
        source_record_references=_split(
            row.get("source_references"),
            row.get("accounting_references"),
        ),
        accounting_dimensions=dimensions,
        observed_values={
            "core_record_count": int(row.get("source_record_count") or 0),
            "accounting_record_count": int(row.get("accounting_record_count") or 0),
        },
        expected_values={"classification": "RECONCILED"},
        source_balance=row.get("source_balance"),
        accounting_balance=row.get("accounting_balance"),
        difference_amount=row.get("difference_amount"),
        difference_percentage=row.get("difference_percentage"),
        tolerance_used=_tolerance(row),
        cutoff_at=configuration.cutoff_at,
        source_systems=_split(
            row.get("source_systems"),
            row.get("accounting_source_systems"),
        ),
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
    configuration: C32Configuration,
) -> FinancialFinding:
    ambiguous = row["mapping_status"] == "AMBIGUOUS"
    finding_type = "AMBIGUOUS_CORE_MAPPING" if ambiguous else "UNMAPPED_CORE_BALANCE"
    reference = str(row["source_record_reference"])
    return FinancialFinding(
        test_code=TEST_CODE,
        rule_code=RULE_AMBIGUOUS if ambiguous else RULE_UNMAPPED,
        finding_type=finding_type,
        entity_type="core_balance_record",
        entity_reference=reference,
        title="Mapeo del core ambiguo" if ambiguous else "Saldo del core sin mapeo",
        neutral_description=(
            "Las reglas con mejor precedencia conducen a cuentas o signos distintos; "
            "no se seleccionó una regla arbitraria."
            if ambiguous
            else "El saldo del core no encontró una ruta de mapeo vigente."
        ),
        severity_suggestion=configuration.severity_suggestions.get(
            finding_type,
            "unclassified",
        ),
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
            "sign_multiplier_count": int(row["sign_multiplier_count"]),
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
    issues: tuple[FinancialQualityIssue, ...],
    configuration: C32Configuration,
) -> tuple[FinancialFinding, ...]:
    output: list[FinancialFinding] = []
    mapping_codes = {"DUPLICATE_OR_OVERLAPPING_MAPPING"}
    invalid_codes = {
        "INVALID_AMOUNT",
        "NULL_AMOUNT",
        "FLOAT_AMOUNT_NOT_ALLOWED",
        "EXCESSIVE_DECIMAL_SCALE",
        "EXCESSIVE_DECIMAL_PRECISION",
        "EMPTY_ACCOUNT",
        "DUPLICATE_RECORD",
        "INVALID_MAPPING",
        "INVALID_SIGN_MULTIPLIER",
    }
    for issue in issues:
        if issue.code == "CUTOFF_MISMATCH":
            finding_type = "CUTOFF_MISMATCH"
            rule = RULE_CUTOFF
            evidence = FinancialEvidenceStrength.CUTOFF_INCOMPATIBLE
        elif issue.code in mapping_codes:
            finding_type = "DUPLICATE_OR_OVERLAPPING_MAPPING"
            rule = RULE_DUPLICATE_MAPPING
            evidence = FinancialEvidenceStrength.DUPLICATE_OR_OVERLAPPING_MAPPING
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
                title="Excepción de calidad de C-32",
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


def _global_tolerance(configuration: C32Configuration) -> ToleranceApplied:
    return ToleranceApplied(
        absolute=configuration.absolute_tolerance,
        relative=configuration.relative_tolerance,
        mode=configuration.tolerance_mode.value,
        rule_reference="__global__",
        relative_base_amount=None,
    )


def _dimensions(row: dict[str, Any]) -> dict[str, str | None]:
    return {
        "accounting_account": row.get(
            "accounting_account",
            row.get("target_accounting_account"),
        ),
        "module_code": row.get("module_code"),
        "product_code": row.get("product_code"),
        "balance_type": row.get("balance_type"),
        "currency_code": row.get("currency_code"),
        "branch_code": row.get("branch_code"),
        "cost_center": row.get("cost_center"),
        "business_unit": row.get("business_unit"),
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


def _warnings() -> tuple[str, ...]:
    return (
        "El alcance, los mapas, signos y tolerancias proceden de configuración "
        "aprobada por el caller; no son política institucional.",
        "C-32 detecta excepciones y no determina error, fraude ni responsabilidad.",
        "No se convierten monedas, distribuyen saldos ni explican diferencias.",
    )


def _parameters(configuration: C32Configuration) -> dict[str, Any]:
    return {
        "cutoff_at": configuration.cutoff_at.isoformat(),
        "timezone": configuration.timezone,
        "included_modules": list(configuration.included_modules),
        "excluded_modules": list(configuration.excluded_modules),
        "included_products": list(configuration.included_products),
        "included_balance_types": list(configuration.included_balance_types),
        "core_amount_definition": configuration.core_amount_definition.field.value,
        "accounting_amount_definition": (configuration.accounting_amount_definition.field.value),
        "sign_convention": configuration.sign_convention.value,
        "allowed_sign_multipliers": [
            str(value) for value in configuration.allowed_sign_multipliers
        ],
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
        "treatment_of_unmapped_records": (configuration.treatment_of_unmapped_records.value),
        "decimal_precision": configuration.decimal_precision,
        "decimal_scale": configuration.decimal_scale,
    }


def _classification_counts(
    summary: C32ReconciliationSummary,
    findings: tuple[FinancialFinding, ...],
) -> dict[str, int]:
    keys = (
        "RECONCILED",
        "DIFFERENCE_ABOVE_TOLERANCE",
        "UNMAPPED_CORE_BALANCE",
        "ACCOUNTING_BALANCE_WITHOUT_CORE",
        "CORE_BALANCE_WITHOUT_ACCOUNTING",
        "AMBIGUOUS_CORE_MAPPING",
        "DUPLICATE_OR_OVERLAPPING_MAPPING",
        "CUTOFF_MISMATCH",
        "INVALID_OR_INCOMPLETE_DATA",
    )
    counts = dict.fromkeys(keys, 0)
    counts["RECONCILED"] = summary.reconciled_group_count
    for finding in findings:
        counts[finding.finding_type] += 1
    return counts
