from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import FindingEvidence


class FindingEvidenceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, evidence: FindingEvidence) -> FindingEvidence:
        self.session.add(evidence)
        await self.session.flush()
        await self.session.refresh(evidence)
        return evidence

    async def get(self, evidence_id: str) -> FindingEvidence | None:
        return await self.session.scalar(
            select(FindingEvidence).where(FindingEvidence.id == evidence_id)
        )

    async def list_by_finding(self, finding_id: str) -> list[FindingEvidence]:
        result = await self.session.scalars(
            select(FindingEvidence)
            .where(FindingEvidence.finding_id == finding_id)
            .order_by(FindingEvidence.created_at.asc())
        )
        return list(result.all())

    async def delete(self, evidence: FindingEvidence) -> None:
        await self.session.delete(evidence)
        await self.session.flush()
