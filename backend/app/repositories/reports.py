from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import AuditReport


class AuditReportRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, report: AuditReport) -> AuditReport:
        self.session.add(report)
        await self.session.flush()
        await self.session.refresh(report)
        return report

    async def get(self, report_id: str) -> AuditReport | None:
        return await self.session.scalar(select(AuditReport).where(AuditReport.id == report_id))

    async def list_by_project(self, project_id: str) -> list[AuditReport]:
        result = await self.session.scalars(
            select(AuditReport)
            .where(AuditReport.project_id == project_id)
            .order_by(AuditReport.generated_at.desc())
        )
        return list(result.all())
