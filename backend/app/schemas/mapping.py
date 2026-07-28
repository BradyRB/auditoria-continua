from datetime import datetime

from pydantic import Field

from app.schemas.base import APIModel


class FieldMappingWrite(APIModel):
    uploaded_file_id: str
    canonical_field: str
    source_column: str
    transformation: str | None = None
    confirmed: bool = False


class FieldMappingRead(FieldMappingWrite):
    id: str
    project_id: str
    test_code: str
    created_at: datetime


class MappingProposal(APIModel):
    canonical_field: str
    uploaded_file_id: str | None = None
    source_column: str | None = None
    confidence: str = "none"
    reason: str | None = None


class ProjectMappingsUpdate(APIModel):
    test_code: str
    mappings: list[FieldMappingWrite] = Field(default_factory=list)


class ProjectMappingsRead(APIModel):
    project_id: str
    test_code: str
    required_fields: list[str]
    missing_fields: list[str]
    is_complete: bool
    mappings: list[FieldMappingRead]
    proposals: list[MappingProposal]
