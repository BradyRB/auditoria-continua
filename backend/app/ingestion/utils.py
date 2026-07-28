from __future__ import annotations

import csv
import hashlib
import re
from pathlib import Path

import polars as pl

SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".parquet"}
TRUTHY_VALUES = {"1", "true", "t", "yes", "y", "si", "sí", "enabled", "active"}
FALSY_VALUES = {"0", "false", "f", "no", "n", "disabled", "inactive"}


def compute_sha256_and_size(path: Path) -> tuple[str, int]:
    hasher = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
            size += len(chunk)
    return hasher.hexdigest(), size


def normalize_identifier(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")


def normalize_column_name(value: str, fallback: str) -> str:
    normalized = normalize_identifier(value)
    return normalized or fallback


def guess_csv_format(path: Path) -> tuple[str, str]:
    sample = path.read_bytes()[:64_000]
    for encoding in ("utf-8", "utf-8-sig", "latin-1", "cp1252"):
        try:
            text = sample.decode(encoding)
        except UnicodeDecodeError:
            continue
        try:
            dialect = csv.Sniffer().sniff(text, delimiters=",;|\t")
            return dialect.delimiter, encoding
        except csv.Error:
            return ",", encoding
    return ",", "utf-8"


def safe_cell(value: object) -> str | None:
    if value is None:
        return None
    return str(value)


def series_to_json_value(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, float) and value != value:
        return None
    return str(value)


def coerce_boolean(value: object) -> bool:
    if isinstance(value, bool):
        return value
    normalized = normalize_identifier(str(value))
    if normalized in TRUTHY_VALUES:
        return True
    if normalized in FALSY_VALUES:
        return False
    return False


def ensure_unique_columns(columns: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    resolved: list[str] = []
    for index, column in enumerate(columns, start=1):
        base = normalize_column_name(column, f"column_{index}")
        count = seen.get(base, 0)
        seen[base] = count + 1
        resolved.append(base if count == 0 else f"{base}_{count + 1}")
    return resolved


def cast_boolean_columns(frame: pl.DataFrame, columns: list[str]) -> pl.DataFrame:
    expressions = []
    for column in columns:
        expressions.append(
            pl.col(column)
            .map_elements(coerce_boolean, return_dtype=pl.Boolean)
            .alias(column)
        )
    return frame.with_columns(expressions)
