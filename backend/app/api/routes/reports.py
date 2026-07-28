from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db_session
from app.schemas.report import AuditReportRead, ReportRequest
from app.services.reports import ReportService

router = APIRouter(tags=["reports"])


@router.post(
    "/api/executions/{execution_id}/report",
    response_model=AuditReportRead,
    status_code=status.HTTP_201_CREATED,
)
async def generate_report(
    execution_id: str,
    payload: ReportRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AuditReportRead:
    try:
        return await ReportService(session).generate(execution_id, payload)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/api/projects/{project_id}/reports", response_model=list[AuditReportRead])
async def list_project_reports(
    project_id: str, session: AsyncSession = Depends(get_db_session)
) -> list[AuditReportRead]:
    return await ReportService(session).list_reports(project_id)


@router.get("/api/reports/{report_id}/download")
async def download_report(
    report_id: str, session: AsyncSession = Depends(get_db_session)
) -> FileResponse:
    report = await ReportService(session).get_report(report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    return FileResponse(
        report.stored_path,
        filename=f"{report.test_code}_{report.id[:8]}.md",
        media_type="text/markdown",
    )
