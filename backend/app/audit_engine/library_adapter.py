"""Adapter between mapped Parquet sources and backend-neutral audit rules."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib import resources
from typing import Any

import duckdb
from pydantic import BaseModel

from app.audit_engine.base import BaseAuditTest
from app.audit_engine.models import (
    AuditTestRun,
    ExecutionArtifacts,
    FindingDraft,
    ResolvedFileSource,
    TestExecutionContext,
)
from audit_rules.c16_terminated_ad import C16Configuration, C16Sources, run_c16
from audit_rules.c30_portfolio_gl import C30Configuration, C30Sources, run_c30
from audit_rules.c31_deposits_gl import C31Configuration, C31Sources, run_c31
from audit_rules.c32_core_accounting import C32Configuration, C32Sources, run_c32
from audit_rules.common.contracts import ExecutionContext, SourceBatch

RuleRunner = Callable[[Any, Any, ExecutionContext], BaseModel]


@dataclass(frozen=True, slots=True)
class SourceBinding:
    """One backend-neutral source and its accepted official source types."""

    name: str
    source_types: tuple[str, ...]
    required: bool = True
    field_aliases: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RuleAdapterSpec:
    """Static integration contract for one audit rule."""

    code: str
    configuration_model: type[BaseModel]
    sources_model: type[BaseModel]
    runner: RuleRunner
    sources: tuple[SourceBinding, ...]
    sql_package: str


RULE_SPECS: dict[str, RuleAdapterSpec] = {
    "C-16": RuleAdapterSpec(
        code="C-16",
        configuration_model=C16Configuration,
        sources_model=C16Sources,
        runner=run_c16,
        sources=(
            SourceBinding(
                "rrhh_desvinculados",
                ("rrhh_desvinculados", "terminated_employees"),
                field_aliases={"employee_identifier": "employee_id"},
            ),
            SourceBinding(
                "ad_accounts_snapshot",
                ("ad_accounts_snapshot", "active_directory"),
                field_aliases={
                    "ad_username": "username",
                    "ad_employee_identifier": "employee_id",
                    "ad_enabled": "enabled",
                    "ad_last_login": "last_logon_at",
                },
            ),
            SourceBinding(
                "ad_authentication_events",
                ("ad_authentication_events",),
                required=False,
            ),
        ),
        sql_package="audit_rules.c16_terminated_ad",
    ),
    "C-30": RuleAdapterSpec(
        code="C-30",
        configuration_model=C30Configuration,
        sources_model=C30Sources,
        runner=run_c30,
        sources=(
            SourceBinding("loan_portfolio_subledger", ("loan_portfolio_subledger",)),
            SourceBinding("general_ledger_balances", ("general_ledger_balances",)),
            SourceBinding("account_mapping", ("account_mapping",)),
        ),
        sql_package="audit_rules.c30_portfolio_gl",
    ),
    "C-31": RuleAdapterSpec(
        code="C-31",
        configuration_model=C31Configuration,
        sources_model=C31Sources,
        runner=run_c31,
        sources=(
            SourceBinding("deposit_subledger", ("deposit_subledger", "auxiliar_captaciones")),
            SourceBinding(
                "general_ledger_deposit_balances",
                ("general_ledger_deposit_balances", "mayor_captacion"),
            ),
            SourceBinding("deposit_account_mapping", ("deposit_account_mapping",)),
        ),
        sql_package="audit_rules.c31_deposits_gl",
    ),
    "C-32": RuleAdapterSpec(
        code="C-32",
        configuration_model=C32Configuration,
        sources_model=C32Sources,
        runner=run_c32,
        sources=(
            SourceBinding("core_balances", ("core_balances", "saldos_core")),
            SourceBinding(
                "accounting_system_balances",
                ("accounting_system_balances", "saldos_contables"),
            ),
            SourceBinding(
                "core_accounting_mapping",
                ("core_accounting_mapping", "mapa_cuentas"),
            ),
        ),
        sql_package="audit_rules.c32_core_accounting",
    ),
}


class LibraryBackedAuditTest(BaseAuditTest):
    """Registered engine test that delegates its domain logic to ``audit_rules``."""

    def __init__(self, spec: RuleAdapterSpec) -> None:
        self.spec = spec
        self.code = spec.code

    def build_sql(self, context: TestExecutionContext) -> ExecutionArtifacts:
        raise NotImplementedError("Library-backed tests execute through the rule adapter")

    def build_findings(
        self,
        rows: list[dict[str, object]],
        artifacts: ExecutionArtifacts,
    ) -> list[FindingDraft]:
        raise NotImplementedError("Library-backed tests translate normalized rule findings")

    def execute(
        self,
        connection: duckdb.DuckDBPyConnection,
        context: TestExecutionContext,
    ) -> AuditTestRun:
        return execute_library_rule(connection, context, self.spec)


def has_rule_configuration(context: TestExecutionContext) -> bool:
    """Return whether the caller selected the validated rule contract."""
    return "rule_configuration" in context.parameters


def execute_library_rule(
    connection: duckdb.DuckDBPyConnection,
    context: TestExecutionContext,
    spec: RuleAdapterSpec,
) -> AuditTestRun:
    """Load mapped records, validate contracts, run the rule, and adapt its output."""
    if context.test_code != spec.code:
        raise ValueError(f"Adapter {spec.code} cannot execute {context.test_code}.")

    configuration_data = _mapping_parameter(context.parameters, "rule_configuration")
    configuration = spec.configuration_model.model_validate(configuration_data)
    metadata = _optional_mapping_parameter(context.parameters, "source_metadata")
    resolved = BaseAuditTest.resolve_sources(LibraryBackedAuditTest(spec), context)

    source_values: dict[str, SourceBatch | None] = {}
    source_file_ids: list[str] = []
    for binding in spec.sources:
        candidates = sorted(
            (source for source in resolved.values() if source.source_type in binding.source_types),
            key=lambda source: source.file_id,
        )
        if not candidates:
            if binding.required:
                aliases = ", ".join(binding.source_types)
                raise ValueError(f"Missing required source {binding.name!r} ({aliases}).")
            source_values[binding.name] = None
            continue

        records: list[dict[str, Any]] = []
        for source in candidates:
            records.extend(_read_mapped_records(connection, source, binding.field_aliases))
            source_file_ids.append(source.file_id)
        source_values[binding.name] = _source_batch(
            binding,
            candidates,
            records,
            metadata,
            configuration_data,
        )

    sources = spec.sources_model.model_validate(source_values)
    now = _aware_utc(context.started_at)
    execution_context = ExecutionContext(
        execution_id=context.execution_id or f"{context.project_id}:{context.test_code}",
        started_at=now,
        completed_at=now,
        actor=_optional_text(context.parameters.get("actor")),
    )
    result = spec.runner(sources, configuration, execution_context)
    payload = result.model_dump(mode="json")
    findings = [_finding_draft(item, source_file_ids) for item in getattr(result, "findings", ())]
    return AuditTestRun(
        records_analyzed=int(getattr(result, "records_evaluated", 0)),
        findings=findings,
        executed_sql=_load_rule_sql(spec.sql_package),
        execution_status=str(getattr(result, "execution_status", "completed")),
        result_payload=payload,
    )


def _read_mapped_records(
    connection: duckdb.DuckDBPyConnection,
    source: ResolvedFileSource,
    field_aliases: Mapping[str, str],
) -> list[dict[str, Any]]:
    if not source.field_map:
        return []
    projections = [
        f"{_quote_identifier(mapping.source_column)} AS {_quote_identifier(canonical)}"
        for canonical, mapping in sorted(source.field_map.items())
    ]
    query = (
        "SELECT "
        + ", ".join(projections)
        + ", row_number() OVER () AS __adapter_row_number "
        + "FROM read_parquet(?)"
    )
    cursor = connection.execute(query, [str(source.normalized_path)])
    columns = [item[0] for item in cursor.description]
    output: list[dict[str, Any]] = []
    for values in cursor.fetchall():
        record = dict(zip(columns, values, strict=True))
        row_number = record.pop("__adapter_row_number")
        for official_name, rule_name in field_aliases.items():
            if official_name in record and rule_name not in record:
                record[rule_name] = record[official_name]
        reference = record.get("source_record_reference")
        if reference is None:
            reference = record.get("record_reference")
        if reference is None:
            reference = f"{source.file_id}:{row_number}"
        record.setdefault("source_record_reference", reference)
        record.setdefault("record_reference", reference)
        output.append(record)
    return output


def _source_batch(
    binding: SourceBinding,
    sources: list[ResolvedFileSource],
    records: list[dict[str, Any]],
    metadata: Mapping[str, Any],
    configuration: Mapping[str, Any],
) -> SourceBatch:
    raw = metadata.get(binding.name, {})
    if not isinstance(raw, Mapping):
        raise ValueError(f"source_metadata.{binding.name} must be an object.")
    timezone = raw.get("source_timezone") or configuration.get("timezone") or "UTC"
    return SourceBatch(
        name=binding.name,
        records=tuple(records),
        source_as_of=raw.get("source_as_of"),
        extracted_at=raw.get("extracted_at"),
        source_system=str(raw.get("source_system") or sources[0].source_type),
        source_timezone=str(timezone),
        schema_version=str(raw.get("schema_version") or "1.0"),
    )


def _finding_draft(finding: BaseModel, source_file_ids: list[str]) -> FindingDraft:
    payload = finding.model_dump(mode="json")
    observed_values = payload.get("observed_values", {})
    expected_values = payload.get("expected_values", {})
    difference = payload.get("difference_amount")
    record_key = _bounded_record_key(
        f"{payload.get('rule_code', 'rule')}:{payload.get('entity_reference', 'unknown')}"
    )
    return FindingDraft(
        record_key=record_key,
        title=str(payload.get("title") or payload.get("finding_type") or "Hallazgo de auditoría"),
        reason=str(
            payload.get("neutral_description")
            or payload.get("description")
            or "Resultado determinístico sujeto a revisión del auditor."
        ),
        observed_value=(
            str(difference) if difference is not None else _compact_json(observed_values)
        ),
        expected_value=_compact_json(expected_values) if expected_values else None,
        severity=str(payload.get("severity_suggestion") or "unclassified"),
        confidence=str(payload.get("evidence_strength") or "unclassified"),
        source_file_ids=sorted(set(source_file_ids)),
        evidence=payload,
    )


def _mapping_parameter(parameters: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    value = parameters.get(key)
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{key} must contain a valid JSON object.") from exc
    if not isinstance(value, Mapping):
        raise ValueError(f"{key} is required and must be an object.")
    return value


def _optional_mapping_parameter(
    parameters: Mapping[str, Any],
    key: str,
) -> Mapping[str, Any]:
    if key not in parameters:
        return {}
    return _mapping_parameter(parameters, key)


def _quote_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _load_rule_sql(package: str) -> str:
    return resources.files(package).joinpath("rule.sql").read_text(encoding="utf-8")


def _aware_utc(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(UTC)
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _optional_text(value: object) -> str | None:
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned or None


def _compact_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _bounded_record_key(value: str) -> str:
    if len(value) <= 255:
        return value
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]
    return f"{value[:238]}:{digest}"
