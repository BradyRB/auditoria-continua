from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import FieldMapping


class FieldMappingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_for_project_test(self, project_id: str, test_code: str) -> list[FieldMapping]:
        result = await self.session.scalars(
            select(FieldMapping)
            .where(FieldMapping.project_id == project_id, FieldMapping.test_code == test_code)
            .order_by(FieldMapping.canonical_field.asc(), FieldMapping.created_at.asc())
        )
        return list(result.all())

    async def replace_for_project_test(
        self, project_id: str, test_code: str, mappings: list[FieldMapping]
    ) -> list[FieldMapping]:
        await self.session.execute(
            delete(FieldMapping).where(
                FieldMapping.project_id == project_id, FieldMapping.test_code == test_code
            )
        )
        self.session.add_all(mappings)
        await self.session.flush()
        return mappings
