from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db_session
from app.schemas.test_def import AuditTestDefinitionRead
from app.services.tests_catalog import TestsCatalogService

router = APIRouter(prefix="/api/tests", tags=["tests"])


@router.get("", response_model=list[AuditTestDefinitionRead])
async def list_tests(session: AsyncSession = Depends(get_db_session)) -> list[AuditTestDefinitionRead]:
    tests = await TestsCatalogService(session).list_tests()
    return [AuditTestDefinitionRead.model_validate(item) for item in tests]


@router.get("/{test_code}", response_model=AuditTestDefinitionRead)
async def get_test(
    test_code: str, session: AsyncSession = Depends(get_db_session)
) -> AuditTestDefinitionRead:
    item = await TestsCatalogService(session).get_test(test_code)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test not found.")
    return AuditTestDefinitionRead.model_validate(item)
