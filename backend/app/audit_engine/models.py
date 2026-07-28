from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar


@dataclass(slots=True)
class ResolvedMapping:
    file_id: str
    source_type: str
    relation_name: str
    normalized_path: Path
    canonical_field: str
    source_column: str
    transformation: str | None


@dataclass(slots=True)
class ResolvedFileSource:
    file_id: str
    source_type: str
    relation_name: str
    normalized_path: Path
    field_map: dict[str, ResolvedMapping]


@dataclass(slots=True)
class TestExecutionContext:
    __test__: ClassVar[bool] = False

    project_id: str
    test_code: str
    required_fields: list[str]
    required_sources: list[str]
    mappings: list[ResolvedMapping]
    parameters: dict[str, Any]
    execution_id: str | None = None
    started_at: datetime | None = None


@dataclass(slots=True)
class ExecutionArtifacts:
    sql: str
    analyzed_count_sql: str
    source_file_ids: list[str]


@dataclass(slots=True)
class FindingDraft:
    record_key: str
    title: str
    reason: str
    observed_value: str | None
    expected_value: str | None
    severity: str
    confidence: str
    source_file_ids: list[str]
    evidence: dict[str, Any]


@dataclass(slots=True)
class AuditTestRun:
    """Normalized engine output with backwards-compatible tuple unpacking."""

    records_analyzed: int
    findings: list[FindingDraft]
    executed_sql: str
    execution_status: str = "completed"
    result_payload: dict[str, Any] | None = None

    def __iter__(self) -> Iterator[Any]:
        yield self.records_analyzed
        yield self.findings
        yield self.executed_sql
