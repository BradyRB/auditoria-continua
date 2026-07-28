from __future__ import annotations

from datetime import datetime
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit_engine import get_audit_test
from app.audit_engine.base import BaseAuditTest
from app.audit_engine.models import AuditTestRun, ResolvedMapping, TestExecutionContext
from app.ingestion.duckdb_service import DuckDBService
from app.models.entities import AuditExecution, Finding
from app.repositories.executions import AuditExecutionRepository, FindingRepository
from app.repositories.files import UploadedFileRepository
from app.repositories.mappings import FieldMappingRepository
from app.repositories.projects import AuditProjectRepository
from app.repositories.test_configurations import TestConfigurationRepository
from app.repositories.tests_catalog import AuditTestDefinitionRepository
from app.schemas.execution import (
    AuditExecutionDetail,
    AuditExecutionRead,
    AuditExecutionRequest,
    FindingRead,
)
from app.services.audit_logs import AuditLogService
from app.services.test_configurations import TestConfigurationService


class ExecutionService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.projects = AuditProjectRepository(session)
        self.tests = AuditTestDefinitionRepository(session)
        self.files = UploadedFileRepository(session)
        self.mappings = FieldMappingRepository(session)
        self.executions = AuditExecutionRepository(session)
        self.findings = FindingRepository(session)
        self.configurations = TestConfigurationRepository(session)
        self.configuration_service = TestConfigurationService(session)
        self.audit_logs = AuditLogService(session)

    async def execute_test(
        self, project_id: str, payload: AuditExecutionRequest
    ) -> AuditExecutionDetail:
        project = await self.projects.get(project_id)
        if project is None:
            raise FileNotFoundError("Project not found.")

        test_definition = await self.tests.get_by_code(payload.test_code)
        if test_definition is None or not test_definition.enabled:
            raise ValueError("Test is not available.")

        audit_test = get_audit_test(payload.test_code)
        if audit_test is None:
            raise ValueError("Deterministic execution is not implemented for the selected test.")

        # Cuando la prueba fue definida con el asistente, su verificación de
        # alistamiento manda: no se ejecuta nada que el wizard declare no listo.
        configuration = await self.configurations.get(project_id, payload.test_code)
        if configuration is not None:
            readiness = await self.configuration_service.get_readiness(
                project_id, payload.test_code
            )
            if not readiness.is_ready:
                raise ValueError(
                    "The test is not ready to run: " + " ".join(readiness.blocking_reasons)
                )

        mapping_entities = [
            item
            for item in await self.mappings.list_for_project_test(project_id, payload.test_code)
            if item.confirmed
        ]
        if not mapping_entities:
            raise ValueError("No mappings were confirmed for the selected test.")

        files = {item.id: item for item in await self.files.list_by_project(project_id)}
        resolved_mappings: list[ResolvedMapping] = []
        for mapping in mapping_entities:
            uploaded = files.get(mapping.uploaded_file_id)
            if uploaded is None or uploaded.data_source is None or uploaded.normalized_path is None:
                raise ValueError("Mappings reference files that are not fully processed.")
            resolved_mappings.append(
                ResolvedMapping(
                    file_id=uploaded.id,
                    source_type=uploaded.data_source.source_type,
                    relation_name=f"uploaded_file_{uploaded.id.replace('-', '_')}",
                    normalized_path=Path(uploaded.normalized_path),
                    canonical_field=mapping.canonical_field,
                    source_column=mapping.source_column,
                    transformation=mapping.transformation,
                )
            )

        # Los parámetros del paso 4 son la base; la solicitud puede sobreescribirlos.
        effective_parameters = {
            **(configuration.parameters if configuration else {}),
            **payload.parameters,
        }

        execution = AuditExecution(
            project_id=project_id,
            test_code=payload.test_code,
            status="running",
            parameters=effective_parameters,
            started_at=datetime.utcnow(),
        )
        await self.executions.create(execution)
        await self.session.flush()

        context = TestExecutionContext(
            project_id=project_id,
            test_code=payload.test_code,
            required_fields=test_definition.required_fields,
            required_sources=test_definition.required_sources,
            mappings=resolved_mappings,
            parameters=effective_parameters,
            execution_id=execution.id,
            started_at=execution.started_at,
        )

        try:
            run = self._run_test(project_id, audit_test, context)
            execution.records_analyzed = run.records_analyzed
            execution.exceptions_found = len(run.findings)
            execution.status = run.execution_status
            execution.completed_at = datetime.utcnow()
            execution.parameters = {
                **effective_parameters,
                "executed_sql": run.executed_sql,
                "rule_result": run.result_payload,
            }

            findings = [
                Finding(
                    execution_id=execution.id,
                    project_id=project_id,
                    test_code=payload.test_code,
                    record_key=item.record_key,
                    title=item.title,
                    reason=item.reason,
                    observed_value=item.observed_value,
                    expected_value=item.expected_value,
                    severity=item.severity,
                    confidence=item.confidence,
                    source_file_ids=item.source_file_ids,
                    evidence=item.evidence,
                    review_status="pending_review",
                )
                for item in run.findings
            ]
            await self.findings.create_many(findings)
            if run.execution_status == "completed":
                await self.configuration_service.mark_executed(project_id, payload.test_code)
            await self.audit_logs.record(
                f"execution.{run.execution_status}",
                "audit_execution",
                execution.id,
                {
                    "project_id": project_id,
                    "test_code": payload.test_code,
                    "records_analyzed": run.records_analyzed,
                    "exceptions_found": len(run.findings),
                },
            )
        except Exception as exc:
            execution.status = "failed"
            execution.error_message = str(exc)
            execution.completed_at = datetime.utcnow()
            await self.audit_logs.record(
                "execution.failed",
                "audit_execution",
                execution.id,
                {"project_id": project_id, "test_code": payload.test_code, "error": str(exc)},
            )
            raise
        finally:
            await self.session.commit()

        detail = await self.get_execution_detail(execution.id)
        if detail is None:
            raise ValueError("Execution could not be loaded after completion.")
        return detail

    def _run_test(
        self,
        project_id: str,
        audit_test: BaseAuditTest,
        context: TestExecutionContext,
    ) -> AuditTestRun:
        service = DuckDBService(project_id)
        with service.connect() as connection:
            return audit_test.execute(connection, context)

    async def list_project_executions(self, project_id: str) -> list[AuditExecution]:
        return await self.executions.list_by_project(project_id)

    async def get_execution_detail(self, execution_id: str) -> AuditExecutionDetail | None:
        execution = await self.executions.get(execution_id)
        if execution is None:
            return None
        return AuditExecutionDetail(
            **AuditExecutionRead.model_validate(execution).model_dump(),
            findings=[FindingRead.model_validate(item) for item in execution.findings],
        )

    async def list_execution_findings(self, execution_id: str) -> list[Finding]:
        return await self.findings.list_by_execution(execution_id)
