from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import AuditProject


class AuditProjectRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, project: AuditProject) -> AuditProject:
        self.session.add(project)
        await self.session.flush()
        await self.session.refresh(project)
        return project

    async def list(self) -> list[AuditProject]:
        result = await self.session.scalars(
            select(AuditProject)
            .options(
                selectinload(AuditProject.data_sources),
                selectinload(AuditProject.uploaded_files),
            )
            .order_by(AuditProject.created_at.desc())
        )
        return list(result.all())

    async def get(self, project_id: str) -> AuditProject | None:
        result = await self.session.scalar(
            select(AuditProject)
            .where(AuditProject.id == project_id)
            .options(
                selectinload(AuditProject.data_sources),
                selectinload(AuditProject.uploaded_files),
            )
        )
        return result
