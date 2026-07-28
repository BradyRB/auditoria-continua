from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import (
    FILE_READY_STATUSES,
    QUALITY_NULL_BLOCKING_RATIO,
    QUALITY_NULL_WARNING_RATIO,
)
from app.models.entities import UploadedFile
from app.repositories.files import UploadedFileRepository
from app.schemas.quality import FileQualityReport, ProjectQualityReport, QualityIssue

_BLOCKING = "blocking"
_WARNING = "warning"

_VERDICT_PASSED = "passed"
_VERDICT_WARNING = "warning"
_VERDICT_BLOCKED = "blocked"


class DataQualityService:
    """Evalúa la calidad de los archivos cargados a partir del perfilado.

    No inventa datos ni corrige valores: sólo describe lo observado y decide si
    un archivo puede sostener una ejecución determinística.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.files = UploadedFileRepository(session)

    async def evaluate_file(self, file_id: str) -> FileQualityReport | None:
        uploaded = await self.files.get(file_id)
        if uploaded is None:
            return None
        return self._build_report(uploaded)

    async def evaluate_project(self, project_id: str) -> ProjectQualityReport:
        files = await self.files.list_by_project(project_id)
        reports = [self._build_report(item) for item in files]
        blocked = [item for item in reports if item.verdict == _VERDICT_BLOCKED]

        if not reports:
            verdict = _VERDICT_BLOCKED
        elif blocked:
            verdict = _VERDICT_BLOCKED
        elif any(item.verdict == _VERDICT_WARNING for item in reports):
            verdict = _VERDICT_WARNING
        else:
            verdict = _VERDICT_PASSED

        return ProjectQualityReport(
            project_id=project_id,
            verdict=verdict,
            files_total=len(reports),
            files_with_blocking_issues=len(blocked),
            files=reports,
        )

    def _build_report(self, uploaded: UploadedFile) -> FileQualityReport:
        issues = self._collect_issues(uploaded)
        has_blocking = any(item.severity == _BLOCKING for item in issues)

        if has_blocking:
            verdict = _VERDICT_BLOCKED
        elif issues:
            verdict = _VERDICT_WARNING
        else:
            verdict = _VERDICT_PASSED

        return FileQualityReport(
            uploaded_file_id=uploaded.id,
            original_name=uploaded.original_name,
            processing_status=uploaded.processing_status,
            row_count=uploaded.row_count,
            column_count=uploaded.column_count,
            verdict=verdict,
            score=self._score(uploaded, issues),
            issues=issues,
        )

    def _collect_issues(self, uploaded: UploadedFile) -> list[QualityIssue]:
        issues: list[QualityIssue] = []

        if uploaded.processing_status not in FILE_READY_STATUSES:
            issues.append(
                QualityIssue(
                    code="file_not_processed",
                    severity=_BLOCKING,
                    message=(
                        "El archivo no terminó de normalizarse. "
                        f"Estado actual: {uploaded.processing_status}."
                    ),
                )
            )

        if not uploaded.row_count:
            issues.append(
                QualityIssue(
                    code="empty_dataset",
                    severity=_BLOCKING,
                    message="El archivo no contiene filas analizables.",
                )
            )

        if not uploaded.column_count:
            issues.append(
                QualityIssue(
                    code="no_columns",
                    severity=_BLOCKING,
                    message="El archivo no expone columnas detectables.",
                )
            )

        for profile in uploaded.column_profiles:
            if profile.null_percentage >= QUALITY_NULL_BLOCKING_RATIO:
                issues.append(
                    QualityIssue(
                        code="column_mostly_null",
                        severity=_BLOCKING,
                        column_name=profile.column_name,
                        message=(
                            f"{profile.null_percentage:.1f}% de valores nulos supera el "
                            f"límite de {QUALITY_NULL_BLOCKING_RATIO:.0f}%."
                        ),
                    )
                )
            elif profile.null_percentage >= QUALITY_NULL_WARNING_RATIO:
                issues.append(
                    QualityIssue(
                        code="column_with_nulls",
                        severity=_WARNING,
                        column_name=profile.column_name,
                        message=f"{profile.null_percentage:.1f}% de valores nulos.",
                    )
                )

            if profile.distinct_count <= 1 and (uploaded.row_count or 0) > 1:
                issues.append(
                    QualityIssue(
                        code="constant_column",
                        severity=_WARNING,
                        column_name=profile.column_name,
                        message="La columna tiene un único valor distinto en todo el archivo.",
                    )
                )

            if profile.duplicate_count > 0 and profile.distinct_count > 1:
                issues.append(
                    QualityIssue(
                        code="duplicated_values",
                        severity=_WARNING,
                        column_name=profile.column_name,
                        message=(
                            f"{profile.duplicate_count} valores repetidos. "
                            "Verificar si la columna debía ser un identificador único."
                        ),
                    )
                )

        return issues

    def _score(self, uploaded: UploadedFile, issues: list[QualityIssue]) -> float:
        """Puntaje 0-100 derivado de las incidencias, no de una heurística oculta."""
        if any(item.severity == _BLOCKING for item in issues):
            return 0.0
        if not uploaded.column_profiles:
            return 0.0

        warning_columns = {item.column_name for item in issues if item.column_name is not None}
        clean_ratio = 1 - (len(warning_columns) / len(uploaded.column_profiles))
        return round(max(clean_ratio, 0.0) * 100, 2)
