from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db_session
from app.schemas.quality import FileQualityReport, ProjectQualityReport
from app.services.quality import DataQualityService

router = APIRouter(tags=["quality"])


@router.get("/api/projects/{project_id}/data-quality", response_model=ProjectQualityReport)
async def get_project_quality(
    project_id: str, session: AsyncSession = Depends(get_db_session)
) -> ProjectQualityReport:
    return await DataQualityService(session).evaluate_project(project_id)


@router.get("/api/files/{file_id}/quality", response_model=FileQualityReport)
async def get_file_quality(
    file_id: str, session: AsyncSession = Depends(get_db_session)
) -> FileQualityReport:
    report = await DataQualityService(session).evaluate_file(file_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
    return report
