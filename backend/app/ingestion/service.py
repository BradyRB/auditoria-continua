from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.core.config import get_settings
from app.ingestion.duckdb_service import DuckDBService
from app.ingestion.profiling import ProfiledDataset, profile_dataset
from app.ingestion.utils import SUPPORTED_EXTENSIONS, compute_sha256_and_size


@dataclass(slots=True)
class StoredUpload:
    stored_name: str
    original_path: Path
    normalized_path: Path
    sha256: str
    size_bytes: int
    profile: ProfiledDataset
    relation_name: str


class IngestionService:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def persist_upload(self, project_id: str, upload: UploadFile) -> StoredUpload:
        extension = Path(upload.filename or "").suffix.lower()
        if extension not in SUPPORTED_EXTENSIONS:
            raise ValueError("Unsupported file extension. Allowed: CSV, XLSX, Parquet.")

        stored_name = f"{project_id}_{uuid4().hex}{extension}"
        original_path = self.settings.uploads_dir / stored_name
        normalized_path = self.settings.normalized_dir / f"{Path(stored_name).stem}.parquet"

        await self._write_stream(upload, original_path)

        sha256, size_bytes = await asyncio.to_thread(compute_sha256_and_size, original_path)
        max_size = self.settings.max_upload_size_mb * 1024 * 1024
        if size_bytes > max_size:
            original_path.unlink(missing_ok=True)
            raise ValueError(
                f"File exceeds MAX_UPLOAD_SIZE_MB={self.settings.max_upload_size_mb}."
            )

        profiled = await asyncio.to_thread(profile_dataset, original_path, extension)
        await asyncio.to_thread(profiled.frame.write_parquet, normalized_path)
        relation_name = await asyncio.to_thread(
            DuckDBService(project_id).register_parquet_view,
            stored_name.replace(extension, ""),
            normalized_path,
        )
        return StoredUpload(
            stored_name=stored_name,
            original_path=original_path,
            normalized_path=normalized_path,
            sha256=sha256,
            size_bytes=size_bytes,
            profile=profiled,
            relation_name=relation_name,
        )

    async def _write_stream(self, upload: UploadFile, destination: Path) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("wb") as handle:
            while True:
                chunk = await upload.read(1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
        await upload.seek(0)
