from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import TestConfiguration


class TestConfigurationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, project_id: str, test_code: str) -> TestConfiguration | None:
        return await self.session.scalar(
            select(TestConfiguration).where(
                TestConfiguration.project_id == project_id,
                TestConfiguration.test_code == test_code,
            )
        )

    async def list_by_project(self, project_id: str) -> list[TestConfiguration]:
        result = await self.session.scalars(
            select(TestConfiguration)
            .where(TestConfiguration.project_id == project_id)
            .order_by(TestConfiguration.test_code.asc())
        )
        return list(result.all())

    async def add(self, configuration: TestConfiguration) -> TestConfiguration:
        self.session.add(configuration)
        await self.session.flush()
        await self.session.refresh(configuration)
        return configuration
