from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db_session
from app.schemas.project import (
    ProjectCreate,
    ProjectDetail,
    ProjectListItem,
    ProjectUpdate,
)
from app.schemas.source import DataSourceCreate, DataSourceRead
from app.services.projects import ProjectService
from app.services.sources import DataSourceService

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.post("", response_model=ProjectDetail, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate, session: AsyncSession = Depends(get_db_session)
) -> ProjectDetail:
    project = await ProjectService(session).create_project(payload)
    return ProjectDetail.model_validate(project)


@router.get("", response_model=list[ProjectListItem])
async def list_projects(session: AsyncSession = Depends(get_db_session)) -> list[ProjectListItem]:
    projects = await ProjectService(session).list_projects()
    return [ProjectListItem.model_validate(project) for project in projects]


@router.get("/{project_id}", response_model=ProjectDetail)
async def get_project(
    project_id: str, session: AsyncSession = Depends(get_db_session)
) -> ProjectDetail:
    project = await ProjectService(session).get_project(project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return ProjectDetail.model_validate(project)


@router.put("/{project_id}", response_model=ProjectDetail)
async def update_project(
    project_id: str,
    payload: ProjectUpdate,
    session: AsyncSession = Depends(get_db_session),
) -> ProjectDetail:
    project = await ProjectService(session).update_project(project_id, payload)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return ProjectDetail.model_validate(project)


@router.post("/{project_id}/sources", response_model=DataSourceRead, status_code=status.HTTP_201_CREATED)
async def create_source(
    project_id: str,
    payload: DataSourceCreate,
    session: AsyncSession = Depends(get_db_session),
) -> DataSourceRead:
    try:
        source = await DataSourceService(session).create_source(project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return DataSourceRead.model_validate(source)


@router.get("/{project_id}/sources", response_model=list[DataSourceRead])
async def list_sources(
    project_id: str, session: AsyncSession = Depends(get_db_session)
) -> list[DataSourceRead]:
    sources = await DataSourceService(session).list_sources(project_id)
    return [DataSourceRead.model_validate(source) for source in sources]
