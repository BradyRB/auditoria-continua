from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db_session
from app.schemas.evidence import FindingEvidenceRead
from app.schemas.execution import FindingRead, FindingReviewUpdate
from app.services.evidences import EvidenceService
from app.services.findings import FindingService

router = APIRouter(tags=["findings"])


@router.get("/api/projects/{project_id}/findings", response_model=list[FindingRead])
async def list_project_findings(
    project_id: str,
    test_code: str | None = None,
    review_status: str | None = None,
    classification: str | None = None,
    severity: str | None = None,
    session: AsyncSession = Depends(get_db_session),
) -> list[FindingRead]:
    try:
        return await FindingService(session).list_project_findings(
            project_id,
            test_code=test_code,
            review_status=review_status,
            classification=classification,
            severity=severity,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch("/api/findings/{finding_id}", response_model=FindingRead)
async def review_finding(
    finding_id: str,
    payload: FindingReviewUpdate,
    session: AsyncSession = Depends(get_db_session),
) -> FindingRead:
    try:
        return await FindingService(session).review_finding(finding_id, payload)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/api/findings/{finding_id}/evidences", response_model=list[FindingEvidenceRead])
async def list_finding_evidences(
    finding_id: str, session: AsyncSession = Depends(get_db_session)
) -> list[FindingEvidenceRead]:
    try:
        return await EvidenceService(session).list_evidences(finding_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/api/findings/{finding_id}/evidences",
    response_model=FindingEvidenceRead,
    status_code=status.HTTP_201_CREATED,
)
async def attach_finding_evidence(
    finding_id: str,
    file: UploadFile = File(...),
    note: str | None = Form(default=None),
    session: AsyncSession = Depends(get_db_session),
) -> FindingEvidenceRead:
    try:
        return await EvidenceService(session).attach_evidence(finding_id, file, note)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/api/evidences/{evidence_id}/download")
async def download_evidence(
    evidence_id: str, session: AsyncSession = Depends(get_db_session)
) -> FileResponse:
    evidence = await EvidenceService(session).get_evidence(evidence_id)
    if evidence is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
    return FileResponse(
        evidence.stored_path,
        filename=evidence.original_name,
        media_type=evidence.mime_type or "application/octet-stream",
    )


@router.delete("/api/evidences/{evidence_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_evidence(
    evidence_id: str, session: AsyncSession = Depends(get_db_session)
) -> None:
    deleted = await EvidenceService(session).delete_evidence(evidence_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
