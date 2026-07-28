from __future__ import annotations

from asyncio import to_thread
from pathlib import Path

from alembic import command
from alembic.config import Config

from app.core.config import get_settings


def _build_alembic_config() -> Config:
    settings = get_settings()
    root_dir = Path(__file__).resolve().parents[2]
    config = Config(str(root_dir / "alembic.ini"))
    config.set_main_option("script_location", str(root_dir / "app" / "database" / "alembic"))
    config.set_main_option("sqlalchemy.url", settings.database_url)
    return config


def upgrade_to_head() -> None:
    command.upgrade(_build_alembic_config(), "head")


async def run_migrations() -> None:
    await to_thread(upgrade_to_head)
