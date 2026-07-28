from typing import Any

from pydantic_core import to_jsonable_python
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import AuditLog
from app.repositories.audit_logs import AuditLogRepository


class AuditLogService:
    def __init__(self, session: AsyncSession) -> None:
        self.repository = AuditLogRepository(session)

    async def record(
        self, action: str, entity_type: str, entity_id: str, details: dict[str, Any] | None = None
    ) -> None:
        await self.repository.create(
            AuditLog(
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                # La bitácora recibe fechas, UUID y decimales desde varios servicios;
                # se normalizan aquí para que la columna JSON nunca rompa una operación.
                details=to_jsonable_python(details or {}, fallback=str),
            )
        )
