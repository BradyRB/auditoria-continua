"""C-16 source contracts, aliases and row normalization."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from audit_rules.c16_terminated_ad.contracts import C16Configuration, LinkKey
from audit_rules.common.contracts import SourceBatch
from audit_rules.common.normalization import (
    mask_value,
    normalize_identifier,
    normalize_text,
    normalize_timestamp,
    normalize_username,
)
from audit_rules.common.quality import QualityCollector
from audit_rules.common.results import SourceSummary

RRHH_ALIASES: dict[str, tuple[str, ...]] = {
    "record_reference": ("record_reference", "_record_reference", "source_record_id"),
    "employee_id": ("employee_id", "id_empleado", "codigo_empleado", "legajo"),
    "national_id": ("national_id", "cedula", "cédula", "documento_identidad"),
    "username": ("username", "usuario", "user_name"),
    "full_name": ("full_name", "nombre_completo", "nombre"),
    "termination_date": (
        "termination_date",
        "fecha_baja",
        "fecha_desvinculacion",
        "fecha_desvinculación",
    ),
    "department": ("department", "departamento", "area", "área"),
    "position": ("position", "puesto", "cargo"),
    "employment_status": ("employment_status", "estado_laboral"),
}

AD_ALIASES: dict[str, tuple[str, ...]] = {
    "record_reference": ("record_reference", "_record_reference", "source_record_id"),
    "username": ("username", "samaccountname", "user_principal_name", "usuario"),
    "employee_id": ("employee_id", "employeeid", "id_empleado", "codigo_empleado"),
    "national_id": ("national_id", "cedula", "cédula", "documento_identidad"),
    "display_name": ("display_name", "displayname", "nombre_mostrado"),
    "enabled": ("enabled", "habilitada", "is_enabled"),
    "account_status": ("account_status", "estado_cuenta", "status"),
    "created_at": ("created_at", "whencreated", "fecha_creacion"),
    "last_logon_at": (
        "last_logon_at",
        "lastlogon",
        "lastlogontimestamp",
        "ultimo_acceso",
        "último_acceso",
    ),
    "last_logon_source": (
        "last_logon_source",
        "atributo_ultimo_acceso",
        "atributo_último_acceso",
    ),
    "distinguished_name": ("distinguished_name", "distinguishedname", "dn"),
}

EVENT_ALIASES: dict[str, tuple[str, ...]] = {
    "record_reference": ("record_reference", "_record_reference", "source_record_id"),
    "username": ("username", "usuario", "user_name"),
    "employee_id": ("employee_id", "id_empleado", "codigo_empleado"),
    "national_id": ("national_id", "cedula", "cédula", "documento_identidad"),
    "event_at": ("event_at", "fecha_evento", "timestamp", "occurred_at"),
    "event_type": ("event_type", "tipo_evento"),
    "authentication_success": (
        "authentication_success",
        "autenticacion_exitosa",
        "autenticación_exitosa",
        "success",
    ),
    "source_host": ("source_host", "host_origen"),
    "source_ip": ("source_ip", "ip_origen"),
}


@dataclass(frozen=True, slots=True)
class NormalizedBatchMetadata:
    """Validated batch-level lineage metadata."""

    source_as_of: datetime | None
    source_as_of_date: date | None
    extracted_at: datetime | None


@dataclass(frozen=True, slots=True)
class NormalizedHrRow:
    """Canonical terminated-employee row."""

    row_ref: str
    employee_id: str | None
    national_id: str | None
    username: str | None
    full_name: str | None
    termination_at: datetime
    termination_date: date
    termination_precision: str
    source_system: str


@dataclass(frozen=True, slots=True)
class NormalizedAdRow:
    """Canonical Active Directory account snapshot row."""

    row_ref: str
    username: str | None
    employee_id: str | None
    national_id: str | None
    display_name: str | None
    enabled: bool
    account_status: str | None
    created_at: datetime | None
    last_logon_at: datetime | None
    last_logon_source: str | None
    distinguished_name: str | None
    source_as_of: datetime
    source_as_of_date: date
    source_system: str


@dataclass(frozen=True, slots=True)
class NormalizedAuthEvent:
    """Canonical AD authentication event."""

    row_ref: str
    username: str | None
    employee_id: str | None
    national_id: str | None
    event_at: datetime
    event_local_date: date
    event_type: str | None
    authentication_success: bool
    source_system: str


@dataclass(frozen=True, slots=True)
class NormalizedSource:
    """A normalized source plus its output summary."""

    rows: tuple[Any, ...]
    summary: SourceSummary


def _record_reference(
    record: Mapping[str, object],
    aliases: Mapping[str, tuple[str, ...]],
    *,
    source_name: str,
    row_number: int,
) -> str:
    supplied = _value(record, aliases["record_reference"])
    if supplied is None:
        return f"{source_name}:{row_number}"
    text = str(supplied).strip()
    if not text or len(text) > 128:
        return f"{source_name}:{row_number}"
    return text


def _value(record: Mapping[str, object], aliases: tuple[str, ...]) -> object | None:
    for alias in aliases:
        if alias in record:
            value = record[alias]
            if value is not None and (not isinstance(value, str) or value.strip()):
                return value
    return None


def _has_column(records: tuple[dict[str, Any], ...], aliases: tuple[str, ...]) -> bool:
    return any(any(alias in row for alias in aliases) for row in records)


def _normalize_id(
    value: object | None,
    *,
    national: bool,
    collector: QualityCollector,
    source: str,
    row_ref: str,
    field_name: str,
) -> str | None:
    if isinstance(value, (int, float)):
        collector.add(
            code="NUMERIC_IDENTIFIER_INPUT",
            category="normalization",
            description=(
                f"{field_name} arrived as a numeric value; leading zeros may have been lost."
            ),
            source=source,
            record_reference=row_ref,
        )
    try:
        return normalize_identifier(value, national=national)
    except ValueError:
        collector.add(
            code="INVALID_IDENTIFIER_TYPE",
            category="normalization",
            description=f"{field_name} cannot be a floating-point value.",
            source=source,
            record_reference=row_ref,
        )
        return None


def _linkable(
    *,
    employee_id: str | None,
    national_id: str | None,
    username: str | None,
    configuration: C16Configuration,
) -> bool:
    values = {
        LinkKey.EMPLOYEE_ID: employee_id,
        LinkKey.NATIONAL_ID: national_id,
        LinkKey.USERNAME: username,
    }
    return any(values[key] is not None for key in configuration.enabled_match_keys)


def _event_linkable(
    *,
    employee_id: str | None,
    national_id: str | None,
    username: str | None,
    configuration: C16Configuration,
) -> bool:
    """Allow username to associate an event with an already identified AD account."""
    return username is not None or _linkable(
        employee_id=employee_id,
        national_id=national_id,
        username=None,
        configuration=configuration,
    )


def _normalize_source_metadata(
    batch: SourceBatch,
    configuration: C16Configuration,
    collector: QualityCollector,
    *,
    required: bool,
) -> NormalizedBatchMetadata:
    if not batch.records:
        collector.add(
            code="EMPTY_REQUIRED_SOURCE" if required else "EMPTY_OPTIONAL_SOURCE",
            category="completeness",
            description="The supplied source contains no records.",
            source=batch.name,
        )
    if batch.source_as_of is None:
        collector.add(
            code="MISSING_SOURCE_AS_OF",
            category="temporal",
            description="The source does not declare the date represented by its extract.",
            source=batch.name,
        )
        source_as_of = None
    else:
        try:
            source_as_of = normalize_timestamp(
                batch.source_as_of,
                timezone_name=batch.source_timezone,
            )
        except (ValueError, TypeError):
            collector.add(
                code="INVALID_SOURCE_AS_OF",
                category="temporal",
                description="The source_as_of value or source timezone is invalid.",
                source=batch.name,
            )
            source_as_of = None

    extracted_at = None
    if batch.extracted_at is None:
        collector.add(
            code="MISSING_EXTRACTED_AT",
            category="lineage",
            description="The source does not declare when the extract was produced or received.",
            source=batch.name,
        )
    else:
        try:
            extracted_at = normalize_timestamp(
                batch.extracted_at,
                timezone_name=batch.source_timezone,
            )
        except (ValueError, TypeError):
            collector.add(
                code="INVALID_EXTRACTED_AT",
                category="temporal",
                description="The extracted_at value or source timezone is invalid.",
                source=batch.name,
            )

    if source_as_of is None:
        return NormalizedBatchMetadata(
            source_as_of=None,
            source_as_of_date=None,
            extracted_at=extracted_at.value if extracted_at else None,
        )

    cutoff = configuration.cutoff_at.astimezone(UTC)
    if source_as_of.value > cutoff:
        collector.add(
            code="SOURCE_AFTER_CUTOFF",
            category="temporal",
            description="The source represents a point in time after the audit cutoff.",
            source=batch.name,
        )
    age_days = (cutoff - source_as_of.value).total_seconds() / 86_400
    if age_days > configuration.maximum_source_age_days:
        collector.add(
            code="STALE_SOURCE",
            category="temporal",
            description="The source exceeds the configured maximum source age.",
            source=batch.name,
        )
    if extracted_at and extracted_at.value < source_as_of.value:
        collector.add(
            code="EXTRACTED_BEFORE_SOURCE_AS_OF",
            category="temporal",
            description="extracted_at occurs before the moment represented by the source.",
            source=batch.name,
        )
    return NormalizedBatchMetadata(
        source_as_of=source_as_of.value,
        source_as_of_date=source_as_of.calendar_date,
        extracted_at=extracted_at.value if extracted_at else None,
    )


def _account_enabled(
    enabled_value: object | None,
    account_status: object | None,
    configuration: C16Configuration,
) -> tuple[bool | None, str | None]:
    raw = enabled_value if enabled_value is not None else account_status
    if isinstance(raw, bool):
        return raw, str(raw).casefold()
    normalized = normalize_text(raw)
    if normalized is None:
        return None, None
    enabled_states = {normalize_text(value) for value in configuration.enabled_values}
    disabled_states = {normalize_text(value) for value in configuration.disabled_values}
    if normalized in enabled_states:
        return True, normalized
    if normalized in disabled_states:
        return False, normalized
    return None, normalized


def _authentication_success(value: object | None) -> bool | None:
    if isinstance(value, bool):
        return value
    normalized = normalize_text(value)
    if normalized in {"true", "1", "yes", "si", "sí", "success", "successful", "exitoso"}:
        return True
    if normalized in {"false", "0", "no", "failed", "failure", "fallido"}:
        return False
    return None


def normalize_rrhh(
    batch: SourceBatch,
    configuration: C16Configuration,
    collector: QualityCollector,
) -> NormalizedSource:
    """Normalize terminated employees and emit row-level quality issues."""
    metadata = _normalize_source_metadata(batch, configuration, collector, required=True)
    if batch.records and not _has_column(batch.records, RRHH_ALIASES["termination_date"]):
        collector.add(
            code="MISSING_REQUIRED_COLUMN",
            category="schema",
            description="No accepted alias for termination_date is present.",
            source=batch.name,
        )

    rows: list[NormalizedHrRow] = []
    rejected = 0
    for index, record in enumerate(batch.records, start=1):
        row_ref = _record_reference(
            record,
            RRHH_ALIASES,
            source_name=batch.name,
            row_number=index,
        )
        employee_id = _normalize_id(
            _value(record, RRHH_ALIASES["employee_id"]),
            national=False,
            collector=collector,
            source=batch.name,
            row_ref=row_ref,
            field_name="employee_id",
        )
        national_id = _normalize_id(
            _value(record, RRHH_ALIASES["national_id"]),
            national=True,
            collector=collector,
            source=batch.name,
            row_ref=row_ref,
            field_name="national_id",
        )
        username = normalize_username(_value(record, RRHH_ALIASES["username"]))
        if not _linkable(
            employee_id=employee_id,
            national_id=national_id,
            username=username,
            configuration=configuration,
        ):
            collector.add(
                code="INSUFFICIENT_LINKAGE_DATA",
                category="linkage",
                description="The row contains no configured reliable linkage key.",
                source=batch.name,
                record_reference=row_ref,
            )
            rejected += 1
            continue

        try:
            termination = normalize_timestamp(
                _value(record, RRHH_ALIASES["termination_date"]),
                timezone_name=batch.source_timezone,
            )
        except (ValueError, TypeError):
            termination = None
        if termination is None:
            collector.add(
                code="INVALID_TERMINATION_DATE",
                category="temporal",
                description="termination_date is missing or invalid.",
                source=batch.name,
                record_reference=row_ref,
            )
            rejected += 1
            continue
        if termination.value > configuration.cutoff_at.astimezone(UTC):
            collector.add(
                code="TERMINATION_AFTER_CUTOFF",
                category="temporal",
                description="The termination occurs after the configured audit cutoff.",
                source=batch.name,
                record_reference=row_ref,
            )

        rows.append(
            NormalizedHrRow(
                row_ref=row_ref,
                employee_id=employee_id,
                national_id=national_id,
                username=username,
                full_name=normalize_text(_value(record, RRHH_ALIASES["full_name"])),
                termination_at=termination.value,
                termination_date=termination.calendar_date,
                termination_precision=termination.precision,
                source_system=batch.source_system,
            )
        )

    _report_hr_duplicates(rows, collector, batch.name)
    return NormalizedSource(
        rows=tuple(rows),
        summary=SourceSummary(
            source_name=batch.name,
            source_system=batch.source_system,
            schema_version=batch.schema_version,
            source_as_of=metadata.source_as_of,
            extracted_at=metadata.extracted_at,
            source_timezone=batch.source_timezone,
            records_received=len(batch.records),
            records_accepted=len(rows),
            records_rejected=rejected,
        ),
    )


def normalize_ad_snapshot(
    batch: SourceBatch,
    configuration: C16Configuration,
    collector: QualityCollector,
) -> NormalizedSource:
    """Normalize an AD account snapshot and its state vocabulary."""
    metadata = _normalize_source_metadata(batch, configuration, collector, required=True)
    if batch.records and not (
        _has_column(batch.records, AD_ALIASES["enabled"])
        or _has_column(batch.records, AD_ALIASES["account_status"])
    ):
        collector.add(
            code="MISSING_REQUIRED_COLUMN",
            category="schema",
            description="No accepted enabled/account_status column alias is present.",
            source=batch.name,
        )

    rows: list[NormalizedAdRow] = []
    rejected = 0
    for index, record in enumerate(batch.records, start=1):
        row_ref = _record_reference(
            record,
            AD_ALIASES,
            source_name=batch.name,
            row_number=index,
        )
        employee_id = _normalize_id(
            _value(record, AD_ALIASES["employee_id"]),
            national=False,
            collector=collector,
            source=batch.name,
            row_ref=row_ref,
            field_name="employee_id",
        )
        national_id = _normalize_id(
            _value(record, AD_ALIASES["national_id"]),
            national=True,
            collector=collector,
            source=batch.name,
            row_ref=row_ref,
            field_name="national_id",
        )
        username = normalize_username(_value(record, AD_ALIASES["username"]))
        if not _linkable(
            employee_id=employee_id,
            national_id=national_id,
            username=username,
            configuration=configuration,
        ):
            collector.add(
                code="INSUFFICIENT_LINKAGE_DATA",
                category="linkage",
                description="The row contains no configured reliable linkage key.",
                source=batch.name,
                record_reference=row_ref,
            )
            rejected += 1
            continue

        enabled, account_status = _account_enabled(
            _value(record, AD_ALIASES["enabled"]),
            _value(record, AD_ALIASES["account_status"]),
            configuration,
        )
        if enabled is None:
            collector.add(
                code="UNKNOWN_ACCOUNT_STATE",
                category="domain",
                description="The account state is absent or outside the configured vocabulary.",
                source=batch.name,
                record_reference=row_ref,
            )
            rejected += 1
            continue
        if metadata.source_as_of is None or metadata.source_as_of_date is None:
            rejected += 1
            continue

        created_at = _optional_timestamp(
            _value(record, AD_ALIASES["created_at"]),
            batch.source_timezone,
            collector,
            batch.name,
            row_ref,
            "INVALID_CREATED_AT",
        )
        last_logon_at = _optional_timestamp(
            _value(record, AD_ALIASES["last_logon_at"]),
            batch.source_timezone,
            collector,
            batch.name,
            row_ref,
            "INVALID_LAST_LOGON_AT",
        )
        last_logon_source = normalize_text(_value(record, AD_ALIASES["last_logon_source"]))
        if last_logon_at is not None and last_logon_source is None:
            collector.add(
                code="MISSING_LAST_LOGON_SOURCE",
                category="lineage",
                description=(
                    "A last-logon value is present without identifying the AD attribute "
                    "that produced it."
                ),
                source=batch.name,
                record_reference=row_ref,
            )
        rows.append(
            NormalizedAdRow(
                row_ref=row_ref,
                username=username,
                employee_id=employee_id,
                national_id=national_id,
                display_name=normalize_text(_value(record, AD_ALIASES["display_name"])),
                enabled=enabled,
                account_status=account_status,
                created_at=created_at,
                last_logon_at=last_logon_at,
                last_logon_source=last_logon_source,
                distinguished_name=normalize_text(_value(record, AD_ALIASES["distinguished_name"])),
                source_as_of=metadata.source_as_of,
                source_as_of_date=metadata.source_as_of_date,
                source_system=batch.source_system,
            )
        )

    _report_ad_duplicates(rows, collector, batch.name)
    return NormalizedSource(
        rows=tuple(rows),
        summary=SourceSummary(
            source_name=batch.name,
            source_system=batch.source_system,
            schema_version=batch.schema_version,
            source_as_of=metadata.source_as_of,
            extracted_at=metadata.extracted_at,
            source_timezone=batch.source_timezone,
            records_received=len(batch.records),
            records_accepted=len(rows),
            records_rejected=rejected,
        ),
    )


def normalize_auth_events(
    batch: SourceBatch,
    configuration: C16Configuration,
    collector: QualityCollector,
) -> NormalizedSource:
    """Normalize optional AD authentication events."""
    metadata = _normalize_source_metadata(batch, configuration, collector, required=False)
    for required_field in ("event_at", "authentication_success"):
        if batch.records and not _has_column(batch.records, EVENT_ALIASES[required_field]):
            collector.add(
                code="MISSING_REQUIRED_COLUMN",
                category="schema",
                description=f"No accepted alias for {required_field} is present.",
                source=batch.name,
            )

    rows: list[NormalizedAuthEvent] = []
    rejected = 0
    config_timezone = ZoneInfo(configuration.timezone)
    for index, record in enumerate(batch.records, start=1):
        row_ref = _record_reference(
            record,
            EVENT_ALIASES,
            source_name=batch.name,
            row_number=index,
        )
        employee_id = _normalize_id(
            _value(record, EVENT_ALIASES["employee_id"]),
            national=False,
            collector=collector,
            source=batch.name,
            row_ref=row_ref,
            field_name="employee_id",
        )
        national_id = _normalize_id(
            _value(record, EVENT_ALIASES["national_id"]),
            national=True,
            collector=collector,
            source=batch.name,
            row_ref=row_ref,
            field_name="national_id",
        )
        username = normalize_username(_value(record, EVENT_ALIASES["username"]))
        if not _event_linkable(
            employee_id=employee_id,
            national_id=national_id,
            username=username,
            configuration=configuration,
        ):
            collector.add(
                code="INSUFFICIENT_LINKAGE_DATA",
                category="linkage",
                description="The event contains no configured reliable linkage key.",
                source=batch.name,
                record_reference=row_ref,
            )
            rejected += 1
            continue

        try:
            event_at = normalize_timestamp(
                _value(record, EVENT_ALIASES["event_at"]),
                timezone_name=batch.source_timezone,
                allow_date_only=False,
            )
        except (ValueError, TypeError):
            event_at = None
        if event_at is None:
            collector.add(
                code="INVALID_EVENT_AT",
                category="temporal",
                description="event_at is missing, date-only, or invalid.",
                source=batch.name,
                record_reference=row_ref,
            )
            rejected += 1
            continue
        success = _authentication_success(_value(record, EVENT_ALIASES["authentication_success"]))
        if success is None:
            collector.add(
                code="UNKNOWN_AUTHENTICATION_RESULT",
                category="domain",
                description="authentication_success is outside the accepted boolean vocabulary.",
                source=batch.name,
                record_reference=row_ref,
            )
            rejected += 1
            continue
        if event_at.value > configuration.cutoff_at.astimezone(UTC):
            collector.add(
                code="EVENT_AFTER_CUTOFF",
                category="temporal",
                description="The authentication event occurs after the audit cutoff.",
                source=batch.name,
                record_reference=row_ref,
            )

        rows.append(
            NormalizedAuthEvent(
                row_ref=row_ref,
                username=username,
                employee_id=employee_id,
                national_id=national_id,
                event_at=event_at.value,
                event_local_date=event_at.value.astimezone(config_timezone).date(),
                event_type=normalize_text(_value(record, EVENT_ALIASES["event_type"])),
                authentication_success=success,
                source_system=batch.source_system,
            )
        )

    return NormalizedSource(
        rows=tuple(rows),
        summary=SourceSummary(
            source_name=batch.name,
            source_system=batch.source_system,
            schema_version=batch.schema_version,
            source_as_of=metadata.source_as_of,
            extracted_at=metadata.extracted_at,
            source_timezone=batch.source_timezone,
            records_received=len(batch.records),
            records_accepted=len(rows),
            records_rejected=rejected,
        ),
    )


def _optional_timestamp(
    value: object | None,
    timezone_name: str,
    collector: QualityCollector,
    source: str,
    row_ref: str,
    issue_code: str,
) -> datetime | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        normalized = normalize_timestamp(value, timezone_name=timezone_name)
    except (ValueError, TypeError):
        normalized = None
    if normalized is None:
        collector.add(
            code=issue_code,
            category="temporal",
            description="An optional timestamp is invalid and was omitted from evidence.",
            source=source,
            record_reference=row_ref,
        )
        return None
    return normalized.value


def _report_hr_duplicates(
    rows: list[NormalizedHrRow],
    collector: QualityCollector,
    source: str,
) -> None:
    for field in ("employee_id", "national_id", "username"):
        counts = Counter(getattr(row, field) for row in rows if getattr(row, field))
        duplicates = {value for value, count in counts.items() if count > 1}
        for row in rows:
            if getattr(row, field) in duplicates:
                collector.add(
                    code="DUPLICATE_HR_LINK_KEY",
                    category="cardinality",
                    description=f"The RRHH linkage key {field} is duplicated.",
                    source=source,
                    record_reference=row.row_ref,
                )


def _report_ad_duplicates(
    rows: list[NormalizedAdRow],
    collector: QualityCollector,
    source: str,
) -> None:
    usernames = Counter(row.username for row in rows if row.username)
    duplicate_usernames = {value for value, count in usernames.items() if count > 1}
    for row in rows:
        if row.username in duplicate_usernames:
            collector.add(
                code="DUPLICATE_AD_USERNAME",
                category="cardinality",
                description="The normalized AD username appears in more than one row.",
                source=source,
                record_reference=row.row_ref,
            )

    for field in ("employee_id", "national_id"):
        accounts_by_key: dict[str, set[str]] = {}
        for row in rows:
            value = getattr(row, field)
            if value:
                accounts_by_key.setdefault(value, set()).add(row.row_ref)
        repeated = {value for value, refs in accounts_by_key.items() if len(refs) > 1}
        for row in rows:
            if getattr(row, field) in repeated:
                collector.add(
                    code="MULTIPLE_AD_ACCOUNTS_PER_EMPLOYEE",
                    category="cardinality",
                    description=(f"More than one AD account shares the normalized {field} value."),
                    source=source,
                    record_reference=row.row_ref,
                )


def masked_identifier(value: str | None) -> str | None:
    """Expose a reconciliable but non-complete identifier."""
    return mask_value(value)
