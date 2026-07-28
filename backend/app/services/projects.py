from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import AuditProject
from app.repositories.projects import AuditProjectRepository
from app.schemas.project import ProjectCreate, ProjectUpdate
from app.services.audit_logs import AuditLogService


class ProjectService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = AuditProjectRepository(session)
        self.audit_logs = AuditLogService(session)

    async def create_project(self, payload: ProjectCreate) -> AuditProject:
        project = AuditProject(**payload.model_dump())
        await self.repository.create(project)
        await self.audit_logs.record("project.created", "audit_project", project.id, payload.model_dump())
        await self.session.commit()
        return await self.repository.get(project.id) or project

    async def list_projects(self) -> list[AuditProject]:
        return await self.repository.list()

    async def get_project(self, project_id: str) -> AuditProject | None:
        return await self.repository.get(project_id)

    async def update_project(self, project_id: str, payload: ProjectUpdate) -> AuditProject | None:
        project = await self.repository.get(project_id)
        if project is None:
            return None

        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(project, field, value)

        await self.audit_logs.record("project.updated", "audit_project", project.id, payload.model_dump())
        await self.session.commit()
        return await self.repository.get(project_id)
