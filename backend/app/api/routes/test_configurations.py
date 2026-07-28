from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db_session
from app.schemas.test_configuration import (
    TestConfigurationRead,
    TestConfigurationWrite,
    TestReadinessRead,
)
from app.services.test_configurations import TestConfigurationService

router = APIRouter(
    prefix="/api/projects/{project_id}/test-configurations",
    tags=["test-configurations"],
)


@router.get("", response_model=list[TestConfigurationRead])
async def list_test_configurations(
    project_id: str, session: AsyncSession = Depends(get_db_session)
) -> list[TestConfigurationRead]:
    try:
        return await TestConfigurationService(session).list_configurations(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.put("", response_model=TestConfigurationRead)
async def upsert_test_configuration(
    project_id: str,
    payload: TestConfigurationWrite,
    session: AsyncSession = Depends(get_db_session),
) -> TestConfigurationRead:
    try:
        return await TestConfigurationService(session).upsert_configuration(project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{test_code}", response_model=TestConfigurationRead)
async def get_test_configuration(
    project_id: str, test_code: str, session: AsyncSession = Depends(get_db_session)
) -> TestConfigurationRead:
    service = TestConfigurationService(session)
    try:
        configuration = await service.get_configuration(project_id, test_code)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    if configuration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Test configuration not found."
        )
    return configuration


@router.get("/{test_code}/readiness", response_model=TestReadinessRead)
async def get_test_readiness(
    project_id: str, test_code: str, session: AsyncSession = Depends(get_db_session)
) -> TestReadinessRead:
    try:
        return await TestConfigurationService(session).get_readiness(project_id, test_code)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
