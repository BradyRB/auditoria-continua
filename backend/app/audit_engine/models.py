from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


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
    project_id: str
    test_code: str
    required_fields: list[str]
    required_sources: list[str]
    mappings: list[ResolvedMapping]
    parameters: dict[str, Any]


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
