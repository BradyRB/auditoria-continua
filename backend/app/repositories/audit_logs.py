from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import AuditLog


class AuditLogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, log_entry: AuditLog) -> AuditLog:
        self.session.add(log_entry)
        await self.session.flush()
        return log_entry
