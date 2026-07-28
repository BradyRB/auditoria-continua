from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import DataSource
from app.repositories.projects import AuditProjectRepository
from app.repositories.sources import DataSourceRepository
from app.schemas.source import DataSourceCreate
from app.services.audit_logs import AuditLogService


class DataSourceService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.projects = AuditProjectRepository(session)
        self.repository = DataSourceRepository(session)
        self.audit_logs = AuditLogService(session)

    async def create_source(self, project_id: str, payload: DataSourceCreate) -> DataSource:
        project = await self.projects.get(project_id)
        if project is None:
            raise ValueError("Project not found.")

        source = DataSource(project_id=project_id, **payload.model_dump())
        await self.repository.create(source)
        await self.audit_logs.record("source.created", "data_source", source.id, payload.model_dump())
        await self.session.commit()
        return source

    async def list_sources(self, project_id: str) -> list[DataSource]:
        return await self.repository.list_by_project(project_id)
