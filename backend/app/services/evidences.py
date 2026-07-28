from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.constants import QUALITY_MAX_EVIDENCE_SIZE_MB, SUPPORTED_EVIDENCE_EXTENSIONS
from app.ingestion.utils import compute_sha256_and_size
from app.models.entities import FindingEvidence
from app.repositories.evidences import FindingEvidenceRepository
from app.repositories.executions import FindingRepository
from app.schemas.evidence import FindingEvidenceRead
from app.services.audit_logs import AuditLogService


class EvidenceService:
    """Adjunta y conserva los respaldos documentales de cada excepción."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()
        self.repository = FindingEvidenceRepository(session)
        self.findings = FindingRepository(session)
        self.audit_logs = AuditLogService(session)

    async def list_evidences(self, finding_id: str) -> list[FindingEvidenceRead]:
        finding = await self.findings.get(finding_id)
        if finding is None:
            raise FileNotFoundError("Finding not found.")
        evidences = await self.repository.list_by_finding(finding_id)
        return [FindingEvidenceRead.model_validate(item) for item in evidences]

    async def attach_evidence(
        self, finding_id: str, upload: UploadFile, note: str | None
    ) -> FindingEvidenceRead:
        finding = await self.findings.get(finding_id)
        if finding is None:
            raise FileNotFoundError("Finding not found.")

        original_name = upload.filename or "evidencia"
        extension = Path(original_name).suffix.lower()
        if extension not in SUPPORTED_EVIDENCE_EXTENSIONS:
            allowed = ", ".join(sorted(SUPPORTED_EVIDENCE_EXTENSIONS))
            raise ValueError(f"Unsupported evidence extension. Allowed: {allowed}.")

        target_dir = self.settings.evidence_dir / finding.project_id / finding_id
        target_dir.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid4().hex}{extension}"
        stored_path = target_dir / stored_name

        await self._write_stream(upload, stored_path)
        sha256, size_bytes = await asyncio.to_thread(compute_sha256_and_size, stored_path)

        max_size = QUALITY_MAX_EVIDENCE_SIZE_MB * 1024 * 1024
        if size_bytes > max_size:
            stored_path.unlink(missing_ok=True)
            raise ValueError(f"Evidence exceeds the {QUALITY_MAX_EVIDENCE_SIZE_MB} MB limit.")

        evidence = FindingEvidence(
            finding_id=finding_id,
            original_name=original_name,
            stored_name=stored_name,
            stored_path=str(stored_path),
            mime_type=upload.content_type,
            size_bytes=size_bytes,
            sha256=sha256,
            note=(note or "").strip() or None,
        )
        await self.repository.add(evidence)
        await self.audit_logs.record(
            "evidence.attached",
            "finding_evidence",
            evidence.id,
            {
                "finding_id": finding_id,
                "project_id": finding.project_id,
                "original_name": original_name,
                "sha256": sha256,
            },
        )
        await self.session.commit()
        await self.session.refresh(evidence)
        return FindingEvidenceRead.model_validate(evidence)

    async def get_evidence(self, evidence_id: str) -> FindingEvidence | None:
        return await self.repository.get(evidence_id)

    async def delete_evidence(self, evidence_id: str) -> bool:
        evidence = await self.repository.get(evidence_id)
        if evidence is None:
            return False

        # El registro se elimina siempre; el archivo puede haber sido purgado antes.
        Path(evidence.stored_path).unlink(missing_ok=True)
        await self.audit_logs.record(
            "evidence.deleted",
            "finding_evidence",
            evidence.id,
            {"finding_id": evidence.finding_id, "original_name": evidence.original_name},
        )
        await self.repository.delete(evidence)
        await self.session.commit()
        return True

    async def _write_stream(self, upload: UploadFile, destination: Path) -> None:
        with destination.open("wb") as handle:
            while True:
                chunk = await upload.read(1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
        await upload.seek(0)
