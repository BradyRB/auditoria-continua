"""Aislamiento de entorno para las pruebas de integración.

Las variables se fijan antes de importar `app.*` porque `app.database.session`
construye el motor en tiempo de importación a partir de la configuración.
"""

import os
import tempfile
from pathlib import Path

_TEST_ROOT = Path(tempfile.mkdtemp(prefix="kiriox_tests_"))
os.environ["DATA_DIR"] = str(_TEST_ROOT / "data")
os.environ["STORAGE_DIR"] = str(_TEST_ROOT / "storage")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_ROOT / 'storage' / 'auditoria.db'}"

(_TEST_ROOT / "data").mkdir(parents=True, exist_ok=True)
(_TEST_ROOT / "storage").mkdir(parents=True, exist_ok=True)

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402


@pytest.fixture(scope="session")
def test_root() -> Path:
    return _TEST_ROOT


@pytest_asyncio.fixture
async def client() -> AsyncClient:
    from app.database.bootstrap import bootstrap_application
    from app.main import create_app

    await bootstrap_application()
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
