from fastapi import APIRouter

from app.api.routes.executions import router as executions_router
from app.api.routes.files import router as files_router
from app.api.routes.findings import router as findings_router
from app.api.routes.health import router as health_router
from app.api.routes.mappings import router as mappings_router
from app.api.routes.projects import router as projects_router
from app.api.routes.quality import router as quality_router
from app.api.routes.reports import router as reports_router
from app.api.routes.test_configurations import router as test_configurations_router
from app.api.routes.tests import router as tests_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(projects_router)
api_router.include_router(files_router)
api_router.include_router(quality_router)
api_router.include_router(tests_router)
api_router.include_router(test_configurations_router)
api_router.include_router(mappings_router)
api_router.include_router(executions_router)
api_router.include_router(findings_router)
api_router.include_router(reports_router)
