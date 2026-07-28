from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db_session
from app.schemas.file import (
    FileProfileRead,
    UploadedFileDetail,
)
from app.services.files import FileService

router = APIRouter(tags=["files"])


@router.post(
    "/api/projects/{project_id}/files",
    response_model=UploadedFileDetail,
    status_code=status.HTTP_201_CREATED,
)
async def upload_file(
    project_id: str,
    data_source_id: str = Form(...),
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_db_session),
) -> UploadedFileDetail:
    try:
        uploaded = await FileService(session).upload_file(
            project_id=project_id,
            data_source_id=data_source_id,
            uploaded_file=file,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return UploadedFileDetail.model_validate(uploaded)


@router.get("/api/projects/{project_id}/files", response_model=list[UploadedFileDetail])
async def list_project_files(
    project_id: str, session: AsyncSession = Depends(get_db_session)
) -> list[UploadedFileDetail]:
    files = await FileService(session).list_project_files(project_id)
    return [UploadedFileDetail.model_validate(item) for item in files]


@router.get("/api/files/{file_id}", response_model=UploadedFileDetail)
async def get_file(file_id: str, session: AsyncSession = Depends(get_db_session)) -> UploadedFileDetail:
    uploaded = await FileService(session).get_file(file_id)
    if uploaded is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
    return UploadedFileDetail.model_validate(uploaded)


@router.get("/api/files/{file_id}/profile", response_model=FileProfileRead)
async def get_file_profile(
    file_id: str, session: AsyncSession = Depends(get_db_session)
) -> FileProfileRead:
    uploaded = await FileService(session).get_file(file_id)
    if uploaded is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")

    profile = await FileService(session).get_file_profile(file_id)
    return FileProfileRead(
        file=UploadedFileDetail.model_validate(uploaded),
        columns=profile,
    )
