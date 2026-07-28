from app.schemas.base import APIModel


class AuditTestDefinitionRead(APIModel):
    id: str
    code: str
    name: str
    category: str
    description: str
    objective: str
    required_sources: list[str]
    required_fields: list[str]
    default_severity: str
    enabled: bool
