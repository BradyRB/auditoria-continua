from __future__ import annotations

import re
from pathlib import Path

import duckdb

from app.core.config import get_settings

_IDENTIFIER_PATTERN = re.compile(r"[^A-Za-z0-9_]")


def _quote_literal(value: str) -> str:
    """Escapa un literal de texto para SQL de DuckDB."""
    return value.replace("'", "''")


def _safe_identifier(value: str) -> str:
    """Reduce un nombre a caracteres válidos para un identificador SQL."""
    return _IDENTIFIER_PATTERN.sub("_", value)


class DuckDBService:
    def __init__(self, project_id: str) -> None:
        settings = get_settings()
        self.database_path = settings.duckdb_dir / f"{project_id}.duckdb"
        self.database_path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> duckdb.DuckDBPyConnection:
        connection = duckdb.connect(str(self.database_path))
        try:
            connection.execute("LOAD parquet;")
        except duckdb.Error:
            pass
        return connection

    def register_parquet_view(self, file_id: str, parquet_path: Path) -> str:
        # DuckDB no admite parámetros preparados en sentencias DDL, así que el
        # nombre y la ruta se interpolan ya saneados.
        relation_name = f"uploaded_file_{_safe_identifier(file_id)}"
        literal_path = _quote_literal(parquet_path.as_posix())
        with self.connect() as connection:
            connection.execute(
                f"CREATE OR REPLACE VIEW {relation_name} "
                f"AS SELECT * FROM read_parquet('{literal_path}')"
            )
        return relation_name
