from __future__ import annotations

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Finding
from app.repositories.executions import FindingRepository
from app.repositories.projects import AuditProjectRepository
from app.schemas.execution import FindingRead, FindingReviewUpdate
from app.services.audit_logs import AuditLogService


class FindingService:
    """Revisión humana de excepciones. El sistema nunca cierra un hallazgo solo."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = FindingRepository(session)
        self.projects = AuditProjectRepository(session)
        self.audit_logs = AuditLogService(session)

    async def list_project_findings(
        self,
        project_id: str,
        *,
        test_code: str | None = None,
        review_status: str | None = None,
        classification: str | None = None,
        severity: str | None = None,
    ) -> list[FindingRead]:
        project = await self.projects.get(project_id)
        if project is None:
            raise ValueError("Project not found.")

        findings = await self.repository.list_by_project(
            project_id,
            test_code=test_code,
            review_status=review_status,
            classification=classification,
            severity=severity,
        )
        return [FindingRead.model_validate(item) for item in findings]

    async def get_finding(self, finding_id: str) -> Finding | None:
        return await self.repository.get(finding_id)

    async def review_finding(self, finding_id: str, payload: FindingReviewUpdate) -> FindingRead:
        finding = await self.repository.get(finding_id)
        if finding is None:
            raise FileNotFoundError("Finding not found.")

        if payload.classification is not None:
            finding.classification = payload.classification
            # Clasificar es, por definición, haber revisado.
            finding.review_status = payload.review_status or "classified"
        elif payload.review_status is not None:
            finding.review_status = payload.review_status

        if payload.reviewer_note is not None:
            finding.reviewer_note = payload.reviewer_note.strip() or None

        finding.reviewed_at = datetime.utcnow()

        await self.audit_logs.record(
            "finding.reviewed",
            "finding",
            finding.id,
            {
                "project_id": finding.project_id,
                "test_code": finding.test_code,
                "review_status": finding.review_status,
                "classification": finding.classification,
            },
        )
        await self.session.commit()

        refreshed = await self.repository.get(finding_id)
        if refreshed is None:
            raise FileNotFoundError("Finding not found after review.")
        return FindingRead.model_validate(refreshed)
