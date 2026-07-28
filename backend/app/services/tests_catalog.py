from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import AuditTestDefinition
from app.repositories.tests_catalog import AuditTestDefinitionRepository


class TestsCatalogService:
    def __init__(self, session: AsyncSession) -> None:
        self.repository = AuditTestDefinitionRepository(session)

    async def list_tests(self) -> list[AuditTestDefinition]:
        return await self.repository.list_enabled()

    async def get_test(self, code: str) -> AuditTestDefinition | None:
        return await self.repository.get_by_code(code)
