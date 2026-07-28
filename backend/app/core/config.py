from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_list(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.getenv(name)
    if raw is None:
        return default
    values = tuple(item.strip() for item in raw.split(",") if item.strip())
    return values or default


@dataclass(slots=True)
class Settings:
    data_dir: Path
    storage_dir: Path
    database_url: str
    max_upload_size_mb: int
    cors_origins: tuple[str, ...]

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def normalized_dir(self) -> Path:
        return self.data_dir / "normalized"

    @property
    def logs_dir(self) -> Path:
        return self.storage_dir / "logs"

    @property
    def duckdb_dir(self) -> Path:
        return self.storage_dir / "duckdb"

    @property
    def evidence_dir(self) -> Path:
        return self.storage_dir / "evidence"

    @property
    def reports_dir(self) -> Path:
        return self.storage_dir / "reports"

    def ensure_directories(self) -> None:
        for path in (
            self.data_dir,
            self.storage_dir,
            self.uploads_dir,
            self.normalized_dir,
            self.logs_dir,
            self.duckdb_dir,
            self.evidence_dir,
            self.reports_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    data_dir = Path(os.getenv("DATA_DIR", "/data"))
    storage_dir = Path(os.getenv("STORAGE_DIR", "/storage"))
    database_url = os.getenv("DATABASE_URL", "sqlite+aiosqlite:////storage/auditoria.db")
    max_upload_size_mb = _env_int("MAX_UPLOAD_SIZE_MB", 500)
    cors_origins = _env_list(
        "CORS_ALLOW_ORIGINS",
        ("http://localhost:3000", "http://127.0.0.1:3000"),
    )
    return Settings(
        data_dir=data_dir,
        storage_dir=storage_dir,
        database_url=database_url,
        max_upload_size_mb=max_upload_size_mb,
        cors_origins=cors_origins,
    )


def reload_settings() -> Settings:
    get_settings.cache_clear()
    return get_settings()
