from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import AuditTestDefinition
from app.tests_catalog.catalog import AUDIT_TEST_CATALOG


async def sync_test_catalog(session: AsyncSession) -> None:
    result = await session.scalars(select(AuditTestDefinition))
    existing = {row.code: row for row in result.all()}
    for item in AUDIT_TEST_CATALOG:
        current = existing.get(item["code"])
        if current is None:
            session.add(AuditTestDefinition(**item))
            continue

        current.name = item["name"]
        current.category = item["category"]
        current.description = item["description"]
        current.objective = item["objective"]
        current.required_sources = item["required_sources"]
        current.required_fields = item["required_fields"]
        current.default_severity = item["default_severity"]
        current.enabled = True
