from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import AuditTestDefinition


class AuditTestDefinitionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_enabled(self) -> list[AuditTestDefinition]:
        result = await self.session.scalars(
            select(AuditTestDefinition)
            .where(AuditTestDefinition.enabled.is_(True))
            .order_by(AuditTestDefinition.code.asc())
        )
        return list(result.all())

    async def get_by_code(self, code: str) -> AuditTestDefinition | None:
        return await self.session.scalar(
            select(AuditTestDefinition).where(AuditTestDefinition.code == code)
        )
