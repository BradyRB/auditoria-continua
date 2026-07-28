from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import DataSource


class DataSourceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, source: DataSource) -> DataSource:
        self.session.add(source)
        await self.session.flush()
        await self.session.refresh(source)
        return source

    async def list_by_project(self, project_id: str) -> list[DataSource]:
        result = await self.session.scalars(
            select(DataSource)
            .where(DataSource.project_id == project_id)
            .order_by(DataSource.created_at.asc())
        )
        return list(result.all())

    async def get(self, source_id: str) -> DataSource | None:
        return await self.session.get(DataSource, source_id)
