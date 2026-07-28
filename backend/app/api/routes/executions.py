from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db_session
from app.schemas.execution import (
    AuditExecutionDetail,
    AuditExecutionRead,
    AuditExecutionRequest,
    FindingRead,
)
from app.services.executions import ExecutionService

router = APIRouter(tags=["executions"])


@router.post(
    "/api/projects/{project_id}/executions",
    response_model=AuditExecutionDetail,
    status_code=status.HTTP_201_CREATED,
)
async def execute_test(
    project_id: str,
    payload: AuditExecutionRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AuditExecutionDetail:
    try:
        execution = await ExecutionService(session).execute_test(project_id, payload)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return execution


@router.get("/api/projects/{project_id}/executions", response_model=list[AuditExecutionRead])
async def list_executions(
    project_id: str, session: AsyncSession = Depends(get_db_session)
) -> list[AuditExecutionRead]:
    executions = await ExecutionService(session).list_project_executions(project_id)
    return [AuditExecutionRead.model_validate(item) for item in executions]


@router.get("/api/executions/{execution_id}", response_model=AuditExecutionDetail)
async def get_execution(
    execution_id: str, session: AsyncSession = Depends(get_db_session)
) -> AuditExecutionDetail:
    execution = await ExecutionService(session).get_execution_detail(execution_id)
    if execution is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")
    return execution


@router.get("/api/executions/{execution_id}/findings", response_model=list[FindingRead])
async def get_execution_findings(
    execution_id: str, session: AsyncSession = Depends(get_db_session)
) -> list[FindingRead]:
    findings = await ExecutionService(session).list_execution_findings(execution_id)
    return [FindingRead.model_validate(item) for item in findings]
