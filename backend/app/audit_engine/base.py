from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from pathlib import Path

import duckdb

from app.audit_engine.models import (
    AuditTestRun,
    ExecutionArtifacts,
    FindingDraft,
    ResolvedFileSource,
    ResolvedMapping,
    TestExecutionContext,
)


class BaseAuditTest(ABC):
    code: str

    def resolve_sources(self, context: TestExecutionContext) -> dict[str, ResolvedFileSource]:
        grouped: dict[str, dict[str, ResolvedMapping]] = defaultdict(dict)
        source_types: dict[str, str] = {}
        paths: dict[str, Path] = {}
        for mapping in context.mappings:
            grouped[mapping.file_id][mapping.canonical_field] = mapping
            source_types[mapping.file_id] = mapping.source_type
            paths[mapping.file_id] = mapping.normalized_path

        resolved: dict[str, ResolvedFileSource] = {}
        for file_id, fields in grouped.items():
            resolved[file_id] = ResolvedFileSource(
                file_id=file_id,
                source_type=source_types[file_id],
                relation_name=f"uploaded_file_{file_id.replace('-', '_')}",
                normalized_path=paths[file_id],
                field_map=fields,
            )
        return resolved

    def validate(self, context: TestExecutionContext) -> None:
        resolved = self.resolve_sources(context)
        confirmed_fields = {mapping.canonical_field for mapping in context.mappings}
        missing_fields = [
            field for field in context.required_fields if field not in confirmed_fields
        ]
        if missing_fields:
            raise ValueError(
                "Missing required canonical fields: " + ", ".join(sorted(missing_fields))
            )

        source_types = {source.source_type for source in resolved.values()}
        missing_sources = [
            source for source in context.required_sources if source not in source_types
        ]
        if missing_sources:
            raise ValueError("Missing required sources: " + ", ".join(sorted(missing_sources)))

    @abstractmethod
    def build_sql(self, context: TestExecutionContext) -> ExecutionArtifacts:
        raise NotImplementedError

    @abstractmethod
    def build_findings(
        self, rows: list[dict[str, object]], artifacts: ExecutionArtifacts
    ) -> list[FindingDraft]:
        raise NotImplementedError

    def execute(
        self, connection: duckdb.DuckDBPyConnection, context: TestExecutionContext
    ) -> AuditTestRun:
        self.validate(context)
        artifacts = self.build_sql(context)
        cursor = connection.execute(artifacts.sql)
        columns = [item[0] for item in cursor.description]
        rows = [dict(zip(columns, row, strict=False)) for row in cursor.fetchall()]
        analyzed_row = connection.execute(artifacts.analyzed_count_sql).fetchone()
        analyzed_count = analyzed_row[0] if analyzed_row is not None else 0
        findings = self.build_findings(rows, artifacts)
        return AuditTestRun(
            records_analyzed=int(analyzed_count or 0),
            findings=findings,
            executed_sql=artifacts.sql,
        )
