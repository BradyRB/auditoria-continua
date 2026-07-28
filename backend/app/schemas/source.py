from datetime import datetime

from app.schemas.base import APIModel


class DataSourceCreate(APIModel):
    name: str
    source_type: str
    description: str | None = None


class DataSourceRead(APIModel):
    id: str
    project_id: str
    name: str
    source_type: str
    description: str | None
    created_at: datetime
