from datetime import date, datetime

from app.schemas.base import APIModel
from app.schemas.file import UploadedFileRead
from app.schemas.source import DataSourceRead


class ProjectCreate(APIModel):
    name: str
    organization: str | None = None
    description: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    status: str = "draft"


class ProjectUpdate(APIModel):
    name: str | None = None
    organization: str | None = None
    description: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    status: str | None = None


class ProjectListItem(APIModel):
    id: str
    name: str
    organization: str | None
    description: str | None
    period_start: date | None
    period_end: date | None
    status: str
    created_at: datetime
    updated_at: datetime | None


class ProjectDetail(ProjectListItem):
    data_sources: list[DataSourceRead] = []
    uploaded_files: list[UploadedFileRead] = []
