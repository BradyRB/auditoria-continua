from __future__ import annotations

from pydantic import Field

from app.schemas.base import APIModel


class QualityIssue(APIModel):
    """Hallazgo de calidad sobre una columna o sobre el archivo completo."""

    code: str
    severity: str
    column_name: str | None = None
    message: str


class FileQualityReport(APIModel):
    uploaded_file_id: str
    original_name: str
    processing_status: str
    row_count: int | None
    column_count: int | None
    verdict: str
    score: float
    issues: list[QualityIssue] = Field(default_factory=list)


class ProjectQualityReport(APIModel):
    project_id: str
    verdict: str
    files_total: int
    files_with_blocking_issues: int
    files: list[FileQualityReport] = Field(default_factory=list)
