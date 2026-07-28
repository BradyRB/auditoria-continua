from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import CANONICAL_FIELD_SYNONYMS
from app.ingestion.utils import normalize_identifier
from app.models.entities import FieldMapping
from app.repositories.files import UploadedFileRepository
from app.repositories.mappings import FieldMappingRepository
from app.repositories.projects import AuditProjectRepository
from app.repositories.tests_catalog import AuditTestDefinitionRepository
from app.schemas.mapping import (
    FieldMappingRead,
    MappingProposal,
    ProjectMappingsRead,
    ProjectMappingsUpdate,
)
from app.services.audit_logs import AuditLogService


class MappingService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.projects = AuditProjectRepository(session)
        self.files = UploadedFileRepository(session)
        self.tests = AuditTestDefinitionRepository(session)
        self.repository = FieldMappingRepository(session)
        self.audit_logs = AuditLogService(session)

    async def get_project_mappings(self, project_id: str, test_code: str) -> ProjectMappingsRead:
        project = await self.projects.get(project_id)
        if project is None:
            raise ValueError("Project not found.")

        test_definition = await self.tests.get_by_code(test_code)
        if test_definition is None:
            raise ValueError("Test not found.")

        mappings = await self.repository.list_for_project_test(project_id, test_code)
        files = await self.files.list_by_project(project_id)
        proposals = self._build_proposals(files, test_definition.required_fields)
        missing_fields = self._missing_fields(test_definition.required_fields, mappings)

        return ProjectMappingsRead(
            project_id=project_id,
            test_code=test_code,
            required_fields=test_definition.required_fields,
            missing_fields=missing_fields,
            is_complete=len(missing_fields) == 0,
            mappings=[FieldMappingRead.model_validate(item) for item in mappings],
            proposals=proposals,
        )

    async def save_project_mappings(
        self, project_id: str, payload: ProjectMappingsUpdate
    ) -> ProjectMappingsRead:
        project = await self.projects.get(project_id)
        if project is None:
            raise ValueError("Project not found.")

        test_definition = await self.tests.get_by_code(payload.test_code)
        if test_definition is None:
            raise ValueError("Test not found.")

        project_files = {item.id: item for item in await self.files.list_by_project(project_id)}
        entities: list[FieldMapping] = []
        for item in payload.mappings:
            if item.uploaded_file_id not in project_files:
                raise ValueError("Mapping references a file that does not belong to the project.")
            entities.append(
                FieldMapping(
                    project_id=project_id,
                    uploaded_file_id=item.uploaded_file_id,
                    test_code=payload.test_code,
                    canonical_field=item.canonical_field,
                    source_column=item.source_column,
                    transformation=item.transformation,
                    confirmed=item.confirmed,
                )
            )

        await self.repository.replace_for_project_test(project_id, payload.test_code, entities)
        await self.audit_logs.record(
            "mapping.saved",
            "field_mapping",
            f"{project_id}:{payload.test_code}",
            {"mappings": payload.model_dump()["mappings"]},
        )
        await self.session.commit()
        return await self.get_project_mappings(project_id, payload.test_code)

    def _build_proposals(
        self, files: list, required_fields: list[str]
    ) -> list[MappingProposal]:
        proposals: list[MappingProposal] = []
        for field in required_fields:
            synonyms = {normalize_identifier(value) for value in CANONICAL_FIELD_SYNONYMS.get(field, [])}
            synonyms.add(normalize_identifier(field))
            best: MappingProposal | None = None
            for uploaded in files:
                for column_profile in uploaded.column_profiles:
                    normalized_column = normalize_identifier(column_profile.column_name)
                    if normalized_column in synonyms:
                        best = MappingProposal(
                            canonical_field=field,
                            uploaded_file_id=uploaded.id,
                            source_column=column_profile.column_name,
                            confidence="high",
                            reason="Exact normalized match.",
                        )
                        break
                    if any(token and token in normalized_column for token in synonyms):
                        best = MappingProposal(
                            canonical_field=field,
                            uploaded_file_id=uploaded.id,
                            source_column=column_profile.column_name,
                            confidence="medium",
                            reason="Partial normalized token match.",
                        )
                if best is not None and best.confidence == "high":
                    break
            proposals.append(best or MappingProposal(canonical_field=field, reason="No match found."))
        return proposals

    def _missing_fields(self, required_fields: list[str], mappings: list[FieldMapping]) -> list[str]:
        resolved = {item.canonical_field for item in mappings if item.confirmed}
        return [field for field in required_fields if field not in resolved]
