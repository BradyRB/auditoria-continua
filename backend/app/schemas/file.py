from datetime import datetime

from app.schemas.base import APIModel
from app.schemas.source import DataSourceRead


class ColumnProfileRead(APIModel):
    id: str
    uploaded_file_id: str
    column_name: str
    detected_type: str
    null_count: int
    null_percentage: float
    distinct_count: int
    duplicate_count: int
    minimum_value: str | None
    maximum_value: str | None
    sample_values: list[str]


class UploadedFileRead(APIModel):
    id: str
    project_id: str
    data_source_id: str | None
    original_name: str
    stored_name: str
    original_path: str
    normalized_path: str | None
    extension: str
    mime_type: str | None
    size_bytes: int
    sha256: str
    row_count: int | None
    column_count: int | None
    processing_status: str
    created_at: datetime


class UploadedFileDetail(UploadedFileRead):
    data_source: DataSourceRead | None = None
    column_profiles: list[ColumnProfileRead] = []


class FileProfileRead(APIModel):
    file: UploadedFileDetail
    columns: list[ColumnProfileRead]
