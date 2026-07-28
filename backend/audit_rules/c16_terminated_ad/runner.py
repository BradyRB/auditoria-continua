"""Application service for executing C-16 in an ephemeral DuckDB database."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import astuple
from datetime import UTC
from importlib import resources
from typing import Any

import duckdb

from audit_rules.c16_terminated_ad.contracts import C16Configuration, C16Sources, LinkKey
from audit_rules.c16_terminated_ad.definition import (
    IMPLEMENTATION_VERSION,
    RULE_ACTIVITY,
    RULE_ENABLED,
    TEST_CODE,
    TEST_NAME,
)
from audit_rules.c16_terminated_ad.normalization import (
    NormalizedAdRow,
    NormalizedAuthEvent,
    NormalizedHrRow,
    NormalizedSource,
    masked_identifier,
    normalize_ad_snapshot,
    normalize_auth_events,
    normalize_rrhh,
)
from audit_rules.common.contracts import ExecutionContext
from audit_rules.common.exceptions import RuleExecutionError
from audit_rules.common.normalization import mask_value
from audit_rules.common.quality import QualityCollector
from audit_rules.common.results import (
    AuditFinding,
    AuditTestResult,
    EvidenceStrength,
    ExecutionStatus,
)

_DDL = """
CREATE TABLE hr_rows (
    row_ref VARCHAR PRIMARY KEY,
    employee_id VARCHAR,
    national_id VARCHAR,
    username VARCHAR,
    full_name VARCHAR,
    termination_at TIMESTAMPTZ NOT NULL,
    termination_date DATE NOT NULL,
    termination_precision VARCHAR NOT NULL,
    source_system VARCHAR NOT NULL
);

CREATE TABLE ad_rows (
    row_ref VARCHAR PRIMARY KEY,
    username VARCHAR,
    employee_id VARCHAR,
    national_id VARCHAR,
    display_name VARCHAR,
    enabled BOOLEAN NOT NULL,
    account_status VARCHAR,
    created_at TIMESTAMPTZ,
    last_logon_at TIMESTAMPTZ,
    last_logon_source VARCHAR,
    distinguished_name VARCHAR,
    source_as_of TIMESTAMPTZ NOT NULL,
    source_as_of_date DATE NOT NULL,
    source_system VARCHAR NOT NULL
);

CREATE TABLE auth_events (
    row_ref VARCHAR PRIMARY KEY,
    username VARCHAR,
    employee_id VARCHAR,
    national_id VARCHAR,
    event_at TIMESTAMPTZ NOT NULL,
    event_local_date DATE NOT NULL,
    event_type VARCHAR,
    authentication_success BOOLEAN NOT NULL,
    source_system VARCHAR NOT NULL
);

CREATE TABLE run_config (
    cutoff_at TIMESTAMPTZ NOT NULL,
    grace_period_days INTEGER NOT NULL,
    use_employee_id BOOLEAN NOT NULL,
    use_national_id BOOLEAN NOT NULL,
    use_username BOOLEAN NOT NULL,
    priority_employee_id INTEGER NOT NULL,
    priority_national_id INTEGER NOT NULL,
    priority_username INTEGER NOT NULL
);
"""


def run_c16(
    sources: C16Sources,
    configuration: C16Configuration,
    execution_context: ExecutionContext,
) -> AuditTestResult:
    """Execute C-16 and return a deterministic, JSON-serializable result."""
    collector = QualityCollector(
        blocking_codes=frozenset(configuration.blocking_quality_codes),
        max_references=configuration.max_quality_references,
    )
    rrhh = normalize_rrhh(
        sources.rrhh_desvinculados,
        configuration,
        collector,
    )
    ad_snapshot = normalize_ad_snapshot(
        sources.ad_accounts_snapshot,
        configuration,
        collector,
    )
    events = (
        normalize_auth_events(
            sources.ad_authentication_events,
            configuration,
            collector,
        )
        if sources.ad_authentication_events is not None
        else None
    )

    summaries = tuple(
        source.summary for source in (rrhh, ad_snapshot, events) if source is not None
    )
    warnings = _base_warnings(configuration, events is not None)
    if collector.has_blocking():
        return _build_result(
            configuration=configuration,
            context=execution_context,
            summaries=summaries,
            collector=collector,
            status=ExecutionStatus.BLOCKED,
            findings=(),
            evaluated=0,
            warnings=warnings,
            metrics=_empty_metrics(rrhh, ad_snapshot),
        )

    try:
        rows = _execute_rule(
            rrhh.rows,
            ad_snapshot.rows,
            events.rows if events is not None else (),
            configuration,
        )
    except duckdb.Error as exc:
        raise RuleExecutionError("DuckDB could not execute the C-16 rule") from exc

    _collect_sql_quality(rows, collector)
    findings = tuple(
        sorted(
            (
                finding
                for row in rows
                if (finding := _finding_from_row(row, configuration)) is not None
            ),
            key=lambda finding: (
                finding.finding_type,
                finding.entity_reference,
                finding.source_record_references,
            ),
        )
    )
    metrics = _metrics(rows, rrhh, ad_snapshot)
    evaluated = sum(1 for row in rows if row["match_status"] == "MATCHED")
    return _build_result(
        configuration=configuration,
        context=execution_context,
        summaries=summaries,
        collector=collector,
        status=ExecutionStatus.COMPLETED,
        findings=findings,
        evaluated=evaluated,
        warnings=warnings,
        metrics=metrics,
    )


def _execute_rule(
    hr_rows: tuple[Any, ...],
    ad_rows: tuple[Any, ...],
    event_rows: tuple[Any, ...],
    configuration: C16Configuration,
) -> list[dict[str, Any]]:
    connection = duckdb.connect(":memory:")
    try:
        connection.execute(_DDL)
        _insert_rows(connection, "hr_rows", hr_rows, NormalizedHrRow)
        _insert_rows(connection, "ad_rows", ad_rows, NormalizedAdRow)
        _insert_rows(connection, "auth_events", event_rows, NormalizedAuthEvent)
        enabled_keys = set(configuration.enabled_match_keys)
        fallback_priority = len(configuration.key_priority) + 100
        connection.execute(
            """
            INSERT INTO run_config VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                configuration.cutoff_at.astimezone(UTC),
                configuration.grace_period_days,
                LinkKey.EMPLOYEE_ID in enabled_keys,
                LinkKey.NATIONAL_ID in enabled_keys,
                LinkKey.USERNAME in enabled_keys,
                _priority(configuration, LinkKey.EMPLOYEE_ID, fallback_priority),
                _priority(configuration, LinkKey.NATIONAL_ID, fallback_priority),
                _priority(configuration, LinkKey.USERNAME, fallback_priority),
            ),
        )
        sql = (
            resources.files("audit_rules.c16_terminated_ad")
            .joinpath("rule.sql")
            .read_text(encoding="utf-8")
        )
        cursor = connection.execute(sql)
        columns = [item[0] for item in cursor.description]
        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]
    finally:
        connection.close()


def _insert_rows(
    connection: duckdb.DuckDBPyConnection,
    table_name: str,
    rows: tuple[Any, ...],
    expected_type: type[Any],
) -> None:
    if not rows:
        return
    if not all(isinstance(row, expected_type) for row in rows):
        raise TypeError(f"unexpected normalized row type for {table_name}")
    placeholders = ", ".join("?" for _ in astuple(rows[0]))
    statement = f"INSERT INTO {table_name} VALUES ({placeholders})"
    connection.executemany(statement, [astuple(row) for row in rows])


def _priority(
    configuration: C16Configuration,
    key: LinkKey,
    fallback: int,
) -> int:
    return configuration.priority_for(key) if key in configuration.key_priority else fallback


def _collect_sql_quality(
    rows: Iterable[dict[str, Any]],
    collector: QualityCollector,
) -> None:
    for row in rows:
        if row["match_status"] == "AMBIGUOUS":
            collector.add(
                code="AD_ACCOUNT_MATCHES_MULTIPLE_EMPLOYEES",
                category="cardinality",
                description=(
                    "One AD account produced reliable-key candidates for more than one "
                    "terminated employee."
                ),
                source="ad_accounts_snapshot",
                record_reference=row["ad_ref"],
            )
        if row["classification"] == "STALE_OR_INCONSISTENT_SOURCE":
            collector.add(
                code="AD_SNAPSHOT_BEFORE_TERMINATION",
                category="temporal",
                description=(
                    "The AD snapshot does not represent a usable moment on or after "
                    "the employee termination."
                ),
                source="ad_accounts_snapshot",
                record_reference=row["ad_ref"],
            )


def _finding_from_row(
    row: dict[str, Any],
    configuration: C16Configuration,
) -> AuditFinding | None:
    finding_type = row["classification"]
    if finding_type not in {
        "ENABLED_AFTER_TERMINATION",
        "ACTIVITY_AFTER_TERMINATION",
    }:
        return None

    activity = finding_type == "ACTIVITY_AFTER_TERMINATION"
    observed = _observed_values(row, configuration)
    event_refs = tuple(row["event_refs"] or ())
    source_references = (row["hr_ref"], row["ad_ref"], *event_refs)
    entity_reference = _entity_reference(row)
    source_systems = {
        row["hr_source_system"],
        row["ad_source_system"],
        *(row["event_systems"] or ()),
    }
    if activity:
        title = "Actividad de AD posterior a la desvinculación"
        description = (
            "Se identificó al menos un evento exitoso de autenticación posterior a la "
            "fecha de desvinculación y no posterior a la fecha de corte."
        )
        rule_code = RULE_ACTIVITY
        evidence_strength = EvidenceStrength.CONFIRMED_POST_TERMINATION_ACTIVITY
    else:
        title = "Cuenta de AD habilitada después de la desvinculación"
        description = (
            "La cuenta de Active Directory permanecía habilitada en un extracto que "
            "representa una fecha no anterior a la desvinculación. Esta condición no "
            "demuestra que la cuenta haya sido utilizada."
        )
        rule_code = RULE_ENABLED
        evidence_strength = EvidenceStrength.EXPOSURE_ONLY

    return AuditFinding(
        test_code=TEST_CODE,
        rule_code=rule_code,
        finding_type=finding_type,
        entity_type="terminated_employee_ad_account",
        entity_reference=entity_reference,
        title=title,
        description=description,
        severity_suggestion=configuration.severity_suggestions.get(
            finding_type,
            "unclassified",
        ),
        evidence_strength=evidence_strength,
        match_key_used=row["match_key"],
        source_record_references=source_references,
        observed_values=observed,
        relevant_dates={
            "termination_at": _iso(row["termination_at"]),
            "ad_source_as_of": _iso(row["source_as_of"]),
            "last_logon_at": _iso(row["last_logon_at"]),
            "last_post_termination_event_at": _iso(row["last_post_event_at"]),
        },
        source_systems=tuple(sorted(source_systems)),
        review_required=True,
        deduplication_key_components={
            "test_code": TEST_CODE,
            "rule_code": rule_code,
            "hr_record_reference": row["hr_ref"],
            "ad_record_reference": row["ad_ref"],
            "match_key": row["match_key"],
        },
    )


def _observed_values(
    row: dict[str, Any],
    configuration: C16Configuration,
) -> dict[str, Any]:
    values: dict[str, Any] = {
        "employee_id": row["employee_id"],
        "national_id": row["national_id"],
        "username": row["ad_username"],
        "account_enabled": row["enabled"],
        "account_status": row["account_status"],
        "last_logon_at": _iso(row["last_logon_at"]),
        "last_logon_source": row["last_logon_source"],
        "post_termination_event_count": row["post_event_count"],
        "last_post_termination_event_at": _iso(row["last_post_event_at"]),
    }
    allowed = set(configuration.evidence_allowed_fields)
    masked = set(configuration.evidence_mask_fields)
    output: dict[str, Any] = {}
    for key in sorted(allowed):
        if key not in values:
            continue
        value = values[key]
        if key in masked and isinstance(value, str):
            value = mask_value(value)
        output[key] = value
    return output


def _entity_reference(row: dict[str, Any]) -> str:
    if row["employee_id"]:
        return f"employee_id:{row['employee_id']}"
    if row["national_id"]:
        return f"national_id:{masked_identifier(row['national_id'])}"
    if row["ad_username"]:
        return f"username:{row['ad_username']}"
    return f"hr_record:{row['hr_ref']}"


def _iso(value: Any) -> str | None:
    return value.isoformat() if value is not None else None


def _base_warnings(
    configuration: C16Configuration,
    events_provided: bool,
) -> tuple[str, ...]:
    warnings: list[str] = []
    if not events_provided:
        warnings.append(
            "No se suministró ad_authentication_events; la ejecución solo puede "
            "identificar exposición, no actividad posterior."
        )
    if not configuration.grace_period_approved:
        warnings.append(
            "El período de gracia no está aprobado por el negocio; se utilizó el valor "
            "sintético configurado."
        )
    return tuple(warnings)


def _metrics(
    rows: list[dict[str, Any]],
    rrhh: NormalizedSource,
    ad_snapshot: NormalizedSource,
) -> dict[str, int]:
    matched_hr = {row["hr_ref"] for row in rows if row["match_status"] == "MATCHED"}
    matched_ad = {row["ad_ref"] for row in rows if row["match_status"] == "MATCHED"}
    classifications = {
        name: sum(1 for row in rows if row["classification"] == name)
        for name in (
            "ENABLED_AFTER_TERMINATION",
            "ACTIVITY_AFTER_TERMINATION",
            "DISABLED_AS_EXPECTED",
            "INSUFFICIENT_LINKAGE_DATA",
            "STALE_OR_INCONSISTENT_SOURCE",
            "NO_FINDING",
        )
    }
    classifications.update(
        {
            "terminated_employees_without_ad_match": max(
                0,
                len(rrhh.rows) - len(matched_hr),
            ),
            "ad_accounts_without_terminated_match": max(
                0,
                len(ad_snapshot.rows) - len(matched_ad),
            ),
            "employees_with_multiple_ad_accounts": len(
                {
                    row["hr_ref"]
                    for row in rows
                    if row["match_status"] == "MATCHED" and row["account_count"] > 1
                }
            ),
        }
    )
    return dict(sorted(classifications.items()))


def _empty_metrics(
    rrhh: NormalizedSource,
    ad_snapshot: NormalizedSource,
) -> dict[str, int]:
    metrics = {
        "ACTIVITY_AFTER_TERMINATION": 0,
        "DISABLED_AS_EXPECTED": 0,
        "ENABLED_AFTER_TERMINATION": 0,
        "INSUFFICIENT_LINKAGE_DATA": 0,
        "NO_FINDING": 0,
        "STALE_OR_INCONSISTENT_SOURCE": 0,
        "ad_accounts_without_terminated_match": len(ad_snapshot.rows),
        "employees_with_multiple_ad_accounts": 0,
        "terminated_employees_without_ad_match": len(rrhh.rows),
    }
    return dict(sorted(metrics.items()))


def _build_result(
    *,
    configuration: C16Configuration,
    context: ExecutionContext,
    summaries: tuple[Any, ...],
    collector: QualityCollector,
    status: ExecutionStatus,
    findings: tuple[AuditFinding, ...],
    evaluated: int,
    warnings: tuple[str, ...],
    metrics: dict[str, int],
) -> AuditTestResult:
    received = sum(summary.records_received for summary in summaries)
    accepted = sum(summary.records_accepted for summary in summaries)
    rejected = sum(summary.records_rejected for summary in summaries)
    return AuditTestResult(
        test_code=TEST_CODE,
        test_name=TEST_NAME,
        execution_id=context.execution_id,
        execution_status=status,
        started_at=context.started_at,
        completed_at=context.completed_at,
        cutoff_at=configuration.cutoff_at,
        source_summaries=summaries,
        records_received=received,
        records_accepted=accepted,
        records_rejected=rejected,
        records_evaluated=evaluated,
        findings_count=len(findings),
        findings=findings,
        data_quality_issues=collector.issues(),
        warnings=warnings,
        control_metrics=metrics,
        parameters_used=configuration.model_dump(mode="json"),
        implementation_version=IMPLEMENTATION_VERSION,
    )
