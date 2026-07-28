from app.core.config import get_settings
from app.database.migrations import run_migrations
from app.database.session import SessionFactory
from app.tests_catalog.seed import sync_test_catalog


async def bootstrap_application() -> None:
    settings = get_settings()
    settings.ensure_directories()
    await run_migrations()

    async with SessionFactory() as session:
        await sync_test_catalog(session)
        await session.commit()
