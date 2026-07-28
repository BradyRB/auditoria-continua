from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import AuditExecution, Finding


class AuditExecutionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, execution: AuditExecution) -> AuditExecution:
        self.session.add(execution)
        await self.session.flush()
        await self.session.refresh(execution)
        return execution

    async def list_by_project(self, project_id: str) -> list[AuditExecution]:
        result = await self.session.scalars(
            select(AuditExecution)
            .where(AuditExecution.project_id == project_id)
            .options(selectinload(AuditExecution.findings).selectinload(Finding.evidences))
            .order_by(AuditExecution.started_at.desc(), AuditExecution.id.desc())
        )
        return list(result.all())

    async def list_by_project_test(self, project_id: str, test_code: str) -> list[AuditExecution]:
        result = await self.session.scalars(
            select(AuditExecution)
            .where(AuditExecution.project_id == project_id, AuditExecution.test_code == test_code)
            .options(selectinload(AuditExecution.findings).selectinload(Finding.evidences))
            .order_by(AuditExecution.started_at.desc(), AuditExecution.id.desc())
        )
        return list(result.all())

    async def get(self, execution_id: str) -> AuditExecution | None:
        return await self.session.scalar(
            select(AuditExecution)
            .where(AuditExecution.id == execution_id)
            .options(selectinload(AuditExecution.findings).selectinload(Finding.evidences))
        )


class FindingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_many(self, findings: list[Finding]) -> list[Finding]:
        self.session.add_all(findings)
        await self.session.flush()
        return findings

    async def get(self, finding_id: str) -> Finding | None:
        return await self.session.scalar(
            select(Finding)
            .where(Finding.id == finding_id)
            .options(selectinload(Finding.evidences))
        )

    async def list_by_execution(self, execution_id: str) -> list[Finding]:
        result = await self.session.scalars(
            select(Finding)
            .where(Finding.execution_id == execution_id)
            .options(selectinload(Finding.evidences))
            .order_by(Finding.created_at.desc(), Finding.id.asc())
        )
        return list(result.all())

    async def list_by_project(
        self,
        project_id: str,
        *,
        test_code: str | None = None,
        review_status: str | None = None,
        classification: str | None = None,
        severity: str | None = None,
    ) -> list[Finding]:
        statement = (
            select(Finding)
            .where(Finding.project_id == project_id)
            .options(selectinload(Finding.evidences))
            .order_by(Finding.created_at.desc(), Finding.id.asc())
        )
        if test_code is not None:
            statement = statement.where(Finding.test_code == test_code)
        if review_status is not None:
            statement = statement.where(Finding.review_status == review_status)
        if classification is not None:
            statement = statement.where(Finding.classification == classification)
        if severity is not None:
            statement = statement.where(Finding.severity == severity)

        result = await self.session.scalars(statement)
        return list(result.all())
