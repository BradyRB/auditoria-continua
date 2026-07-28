from __future__ import annotations

from datetime import datetime
from typing import Any

from app.schemas.base import APIModel


class ReportRequest(APIModel):
    title: str | None = None
    include_dismissed: bool = False


class AuditReportRead(APIModel):
    id: str
    project_id: str
    execution_id: str
    test_code: str
    title: str
    summary: dict[str, Any]
    generated_at: datetime
