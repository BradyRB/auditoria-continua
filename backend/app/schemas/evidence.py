from __future__ import annotations

from datetime import datetime

from app.schemas.base import APIModel


class FindingEvidenceRead(APIModel):
    id: str
    finding_id: str
    original_name: str
    mime_type: str | None
    size_bytes: int
    sha256: str
    note: str | None
    created_at: datetime
