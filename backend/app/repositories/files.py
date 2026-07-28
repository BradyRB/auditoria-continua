from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import ColumnProfile, UploadedFile


class UploadedFileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, uploaded_file: UploadedFile) -> UploadedFile:
        self.session.add(uploaded_file)
        await self.session.flush()
        await self.session.refresh(uploaded_file)
        return uploaded_file

    async def list_by_project(self, project_id: str) -> list[UploadedFile]:
        result = await self.session.scalars(
            select(UploadedFile)
            .where(UploadedFile.project_id == project_id)
            .options(
                selectinload(UploadedFile.data_source),
                selectinload(UploadedFile.column_profiles),
            )
            .order_by(UploadedFile.created_at.desc())
        )
        return list(result.all())

    async def list_by_ids(self, file_ids: list[str]) -> list[UploadedFile]:
        if not file_ids:
            return []
        result = await self.session.scalars(
            select(UploadedFile)
            .where(UploadedFile.id.in_(file_ids))
            .options(selectinload(UploadedFile.data_source), selectinload(UploadedFile.column_profiles))
        )
        return list(result.all())

    async def get(self, file_id: str) -> UploadedFile | None:
        return await self.session.scalar(
            select(UploadedFile)
            .where(UploadedFile.id == file_id)
            .options(
                selectinload(UploadedFile.data_source),
                selectinload(UploadedFile.column_profiles),
            )
        )


class ColumnProfileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def replace_for_file(
        self, file_id: str, profiles: list[ColumnProfile]
    ) -> list[ColumnProfile]:
        await self.session.execute(delete(ColumnProfile).where(ColumnProfile.uploaded_file_id == file_id))
        self.session.add_all(profiles)
        await self.session.flush()
        return profiles

    async def list_for_file(self, file_id: str) -> list[ColumnProfile]:
        result = await self.session.scalars(
            select(ColumnProfile)
            .where(ColumnProfile.uploaded_file_id == file_id)
            .order_by(ColumnProfile.column_name.asc())
        )
        return list(result.all())
