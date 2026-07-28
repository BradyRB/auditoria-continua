from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.entities import AuditExecution, AuditReport, Finding
from app.repositories.executions import AuditExecutionRepository, FindingRepository
from app.repositories.projects import AuditProjectRepository
from app.repositories.reports import AuditReportRepository
from app.repositories.test_configurations import TestConfigurationRepository
from app.repositories.tests_catalog import AuditTestDefinitionRepository
from app.schemas.report import AuditReportRead, ReportRequest
from app.services.audit_logs import AuditLogService

_CLASSIFICATION_LABELS = {
    "confirmed_exception": "Excepción confirmada",
    "false_positive": "Falso positivo",
    "needs_more_information": "Requiere más información",
    "not_applicable": "No aplica",
    None: "Sin clasificar",
}

_DISMISSED_CLASSIFICATIONS = {"false_positive", "not_applicable"}


class ReportService:
    """Genera el informe consolidado de una ejecución revisada."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()
        self.projects = AuditProjectRepository(session)
        self.executions = AuditExecutionRepository(session)
        self.findings = FindingRepository(session)
        self.definitions = AuditTestDefinitionRepository(session)
        self.configurations = TestConfigurationRepository(session)
        self.repository = AuditReportRepository(session)
        self.audit_logs = AuditLogService(session)

    async def list_reports(self, project_id: str) -> list[AuditReportRead]:
        reports = await self.repository.list_by_project(project_id)
        return [AuditReportRead.model_validate(item) for item in reports]

    async def get_report(self, report_id: str) -> AuditReport | None:
        return await self.repository.get(report_id)

    async def generate(self, execution_id: str, payload: ReportRequest) -> AuditReportRead:
        execution = await self.executions.get(execution_id)
        if execution is None:
            raise FileNotFoundError("Execution not found.")

        project = await self.projects.get(execution.project_id)
        if project is None:
            raise FileNotFoundError("Project not found.")

        definition = await self.definitions.get_by_code(execution.test_code)
        configuration = await self.configurations.get(execution.project_id, execution.test_code)
        findings = await self.findings.list_by_execution(execution_id)

        reportable = (
            findings
            if payload.include_dismissed
            else [
                item
                for item in findings
                if item.classification not in _DISMISSED_CLASSIFICATIONS
            ]
        )

        summary = self._build_summary(execution, findings, reportable)
        title = payload.title or (
            f"Informe {execution.test_code} — {project.name}"
        )
        document = self._render_markdown(
            title=title,
            project_name=project.name,
            organization=project.organization,
            period=self._format_period(project.period_start, project.period_end),
            test_name=definition.name if definition else execution.test_code,
            objective=(configuration.objective if configuration else None)
            or (definition.objective if definition else ""),
            scope=configuration.scope if configuration else None,
            exception_criteria=configuration.exception_criteria if configuration else None,
            periodicity=configuration.periodicity if configuration else "on_demand",
            execution=execution,
            summary=summary,
            findings=reportable,
        )

        generated_at = datetime.utcnow()
        target_dir = self.settings.reports_dir / project.id
        target_dir.mkdir(parents=True, exist_ok=True)
        stored_path = target_dir / (
            f"{execution.test_code}_{generated_at.strftime('%Y%m%d%H%M%S')}_{execution_id[:8]}.md"
        )
        stored_path.write_text(document, encoding="utf-8")

        report = AuditReport(
            project_id=project.id,
            execution_id=execution_id,
            test_code=execution.test_code,
            title=title,
            summary=summary,
            stored_path=str(stored_path),
            generated_at=generated_at,
        )
        await self.repository.add(report)
        await self.audit_logs.record(
            "report.generated",
            "audit_report",
            report.id,
            {
                "project_id": project.id,
                "execution_id": execution_id,
                "test_code": execution.test_code,
                "findings_included": len(reportable),
            },
        )
        await self.session.commit()
        await self.session.refresh(report)
        return AuditReportRead.model_validate(report)

    def _build_summary(
        self,
        execution: AuditExecution,
        findings: list[Finding],
        reportable: list[Finding],
    ) -> dict[str, Any]:
        by_severity = Counter(item.severity for item in reportable)
        by_classification = Counter(
            _CLASSIFICATION_LABELS.get(item.classification, item.classification or "Sin clasificar")
            for item in findings
        )
        by_review_status = Counter(item.review_status for item in findings)
        pending = [item for item in findings if item.classification is None]

        return {
            "test_code": execution.test_code,
            "execution_status": execution.status,
            "records_analyzed": execution.records_analyzed,
            "exceptions_found": execution.exceptions_found,
            "findings_total": len(findings),
            "findings_reported": len(reportable),
            "findings_pending_classification": len(pending),
            "evidences_attached": sum(len(item.evidences) for item in findings),
            "by_severity": dict(by_severity),
            "by_classification": dict(by_classification),
            "by_review_status": dict(by_review_status),
            "requires_human_review": bool(pending),
        }

    def _render_markdown(
        self,
        *,
        title: str,
        project_name: str,
        organization: str | None,
        period: str,
        test_name: str,
        objective: str,
        scope: str | None,
        exception_criteria: str | None,
        periodicity: str,
        execution: AuditExecution,
        summary: dict[str, Any],
        findings: list[Finding],
    ) -> str:
        analyzed = summary["records_analyzed"]
        analyzed_label = "No disponible" if analyzed is None else analyzed

        lines: list[str] = [
            f"# {title}",
            "",
            "## 1. Identificación",
            f"- Proyecto: {project_name}",
            f"- Organización: {organization or 'No declarada'}",
            f"- Período analizado: {period}",
            f"- Prueba: {execution.test_code} — {test_name}",
            f"- Periodicidad configurada: {periodicity}",
            f"- Ejecución: {execution.id}",
            f"- Estado de la ejecución: {execution.status}",
            "",
            "## 2. Encargo",
            f"- Objetivo: {objective or 'No declarado'}",
            f"- Alcance: {scope or 'No declarado'}",
            f"- Criterio de excepción: {exception_criteria or 'No declarado'}",
            "",
            "## 3. Resumen de ejecución",
            f"- Registros analizados: {analyzed_label}",
            f"- Excepciones detectadas: {summary['findings_total']}",
            f"- Excepciones incluidas en este informe: {summary['findings_reported']}",
            f"- Excepciones sin clasificar: {summary['findings_pending_classification']}",
            f"- Evidencias adjuntas: {summary['evidences_attached']}",
            "",
            "### Distribución por severidad",
        ]

        if summary["by_severity"]:
            lines.extend(
                f"- {key}: {value}" for key, value in sorted(summary["by_severity"].items())
            )
        else:
            lines.append("- Sin excepciones reportables.")

        lines.extend(["", "### Distribución por clasificación"])
        if summary["by_classification"]:
            lines.extend(
                f"- {key}: {value}" for key, value in sorted(summary["by_classification"].items())
            )
        else:
            lines.append("- Sin excepciones registradas.")

        lines.extend(["", "## 4. Detalle de excepciones"])
        if not findings:
            lines.append("No hay excepciones reportables bajo los criterios seleccionados.")
        for index, finding in enumerate(findings, start=1):
            lines.extend(
                [
                    "",
                    f"### {index}. {finding.title}",
                    f"- Registro afectado: {finding.record_key}",
                    f"- Regla incumplida: {finding.reason}",
                    f"- Valor observado: {finding.observed_value or 'No disponible'}",
                    f"- Valor esperado: {finding.expected_value or 'No disponible'}",
                    f"- Severidad preliminar: {finding.severity}",
                    f"- Nivel de confianza: {finding.confidence}",
                    f"- Clasificación del auditor: "
                    f"{_CLASSIFICATION_LABELS.get(finding.classification, 'Sin clasificar')}",
                    f"- Estado de revisión: {finding.review_status}",
                    f"- Nota del revisor: {finding.reviewer_note or 'Sin nota'}",
                    f"- Evidencias adjuntas: {len(finding.evidences)}",
                ]
            )
            for evidence in finding.evidences:
                lines.append(f"  - {evidence.original_name} (SHA-256 {evidence.sha256})")

        lines.extend(
            [
                "",
                "## 5. Limitaciones y siguiente paso",
                "- Las excepciones son indicios sujetos a validación humana; "
                "no constituyen fraude confirmado.",
                "- La trazabilidad se conserva hasta los archivos de origen "
                "registrados en el proyecto.",
            ]
        )
        if summary["requires_human_review"]:
            lines.append(
                "- Quedan excepciones sin clasificar: el informe no debe considerarse concluido."
            )

        lines.append("")
        return "\n".join(lines)

    def _format_period(self, period_start, period_end) -> str:
        if period_start and period_end:
            return f"{period_start.isoformat()} a {period_end.isoformat()}"
        if period_start:
            return f"Desde {period_start.isoformat()}"
        if period_end:
            return f"Hasta {period_end.isoformat()}"
        return "No declarado"
