from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.database.bootstrap import bootstrap_application


@asynccontextmanager
async def lifespan(_: FastAPI):
    await bootstrap_application()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Auditoría Continua API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        # Configurable con CORS_ALLOW_ORIGINS para que el despliegue no dependa
        # de un origen fijo de desarrollo.
        allow_origins=list(get_settings().cors_origins),
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)
    return app
