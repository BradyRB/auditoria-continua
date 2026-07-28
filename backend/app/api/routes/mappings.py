from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db_session
from app.schemas.mapping import ProjectMappingsRead, ProjectMappingsUpdate
from app.services.mappings import MappingService

router = APIRouter(tags=["mappings"])


@router.get("/api/projects/{project_id}/mappings", response_model=ProjectMappingsRead)
async def get_project_mappings(
    project_id: str,
    test_code: str,
    session: AsyncSession = Depends(get_db_session),
) -> ProjectMappingsRead:
    try:
        return await MappingService(session).get_project_mappings(project_id, test_code)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.put("/api/projects/{project_id}/mappings", response_model=ProjectMappingsRead)
async def update_project_mappings(
    project_id: str,
    payload: ProjectMappingsUpdate,
    session: AsyncSession = Depends(get_db_session),
) -> ProjectMappingsRead:
    try:
        return await MappingService(session).save_project_mappings(project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
