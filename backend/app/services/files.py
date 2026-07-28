from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.service import IngestionService
from app.models.entities import ColumnProfile, UploadedFile
from app.repositories.files import ColumnProfileRepository, UploadedFileRepository
from app.repositories.projects import AuditProjectRepository
from app.repositories.sources import DataSourceRepository
from app.schemas.file import ColumnProfileRead
from app.services.audit_logs import AuditLogService


class FileService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.projects = AuditProjectRepository(session)
        self.sources = DataSourceRepository(session)
        self.files = UploadedFileRepository(session)
        self.column_profiles = ColumnProfileRepository(session)
        self.audit_logs = AuditLogService(session)
        self.ingestion = IngestionService()

    async def upload_file(
        self,
        project_id: str,
        data_source_id: str,
        uploaded_file: UploadFile,
    ) -> UploadedFile:
        project = await self.projects.get(project_id)
        if project is None:
            raise FileNotFoundError("Project not found.")

        source = await self.sources.get(data_source_id)
        if source is None or source.project_id != project_id:
            raise FileNotFoundError("Data source not found for the project.")

        if not uploaded_file.filename:
            raise ValueError("A filename is required.")

        stored = await self.ingestion.persist_upload(project_id, uploaded_file)
        extension = Path(uploaded_file.filename).suffix.lower()
        file_record = UploadedFile(
            project_id=project_id,
            data_source_id=data_source_id,
            original_name=uploaded_file.filename,
            stored_name=stored.stored_name,
            original_path=str(stored.original_path.as_posix()),
            normalized_path=str(stored.normalized_path.as_posix()),
            extension=extension,
            mime_type=uploaded_file.content_type,
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            row_count=stored.profile.row_count,
            column_count=stored.profile.column_count,
            processing_status="profiled",
        )
        await self.files.create(file_record)

        profiles = [
            ColumnProfile(
                uploaded_file_id=file_record.id,
                column_name=column.column_name,
                detected_type=column.detected_type,
                null_count=column.null_count,
                null_percentage=column.null_percentage,
                distinct_count=column.distinct_count,
                duplicate_count=column.duplicate_count,
                minimum_value=column.minimum_value,
                maximum_value=column.maximum_value,
                sample_values=column.sample_values,
            )
            for column in stored.profile.columns
        ]
        await self.column_profiles.replace_for_file(file_record.id, profiles)
        await self.audit_logs.record(
            "file.uploaded",
            "uploaded_file",
            file_record.id,
            {
                "project_id": project_id,
                "data_source_id": data_source_id,
                "original_name": uploaded_file.filename,
                "stored_name": stored.stored_name,
                "normalized_path": str(stored.normalized_path.as_posix()),
                "duckdb_relation": stored.relation_name,
                "sheet_names": stored.profile.sheet_names,
            },
        )
        await self.session.commit()
        return await self.get_file(file_record.id) or file_record

    async def list_project_files(self, project_id: str) -> list[UploadedFile]:
        return await self.files.list_by_project(project_id)

    async def get_file(self, file_id: str) -> UploadedFile | None:
        return await self.files.get(file_id)

    async def get_file_profile(self, file_id: str) -> list[ColumnProfileRead]:
        profiles = await self.column_profiles.list_for_file(file_id)
        return [ColumnProfileRead.model_validate(item) for item in profiles]
