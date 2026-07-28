from __future__ import annotations

from dataclasses import dataclass
import io
from pathlib import Path
from typing import Any

import polars as pl
from openpyxl import load_workbook

from app.ingestion.utils import (
    cast_boolean_columns,
    ensure_unique_columns,
    guess_csv_format,
    safe_cell,
    series_to_json_value,
)


@dataclass(slots=True)
class ProfiledColumn:
    column_name: str
    detected_type: str
    null_count: int
    null_percentage: float
    distinct_count: int
    duplicate_count: int
    minimum_value: str | None
    maximum_value: str | None
    sample_values: list[str]


@dataclass(slots=True)
class ProfiledDataset:
    frame: pl.DataFrame
    columns: list[ProfiledColumn]
    row_count: int
    column_count: int
    sheet_names: list[str]


def _read_xlsx(path: Path) -> tuple[pl.DataFrame, list[str]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        sheet_names = list(workbook.sheetnames)
        worksheet = workbook[workbook.sheetnames[0]]
        rows = worksheet.iter_rows(values_only=True)
        header_row = next(rows, None)
        if header_row is None:
            return pl.DataFrame(), sheet_names
        headers = ensure_unique_columns(
            [safe_cell(cell) or f"column_{index + 1}" for index, cell in enumerate(header_row)]
        )
        payload: list[dict[str, Any]] = []
        for row in rows:
            payload.append(
                {
                    headers[index]: row[index] if index < len(row) else None
                    for index in range(len(headers))
                }
            )
        return pl.DataFrame(payload), sheet_names
    finally:
        workbook.close()


def read_dataset(path: Path, extension: str) -> tuple[pl.DataFrame, list[str]]:
    if extension == ".csv":
        separator, encoding = guess_csv_format(path)
        if encoding.startswith("utf-8"):
            frame = pl.read_csv(
                path,
                separator=separator,
                infer_schema_length=5000,
                try_parse_dates=True,
                ignore_errors=False,
            )
        else:
            text = path.read_text(encoding=encoding)
            frame = pl.read_csv(
                io.StringIO(text),
                separator=separator,
                infer_schema_length=5000,
                try_parse_dates=True,
                ignore_errors=False,
            )
        return frame, []
    if extension == ".xlsx":
        return _read_xlsx(path)
    if extension == ".parquet":
        return pl.read_parquet(path), []
    raise ValueError(f"Unsupported file extension: {extension}")


def normalize_frame(frame: pl.DataFrame) -> pl.DataFrame:
    normalized_columns = ensure_unique_columns(list(frame.columns))
    frame = frame.rename(dict(zip(frame.columns, normalized_columns, strict=False)))

    boolean_candidates = [
        column
        for column in frame.columns
        if any(token in column for token in ("enabled", "active", "disabled", "flag"))
    ]
    if boolean_candidates:
        frame = cast_boolean_columns(frame, boolean_candidates)
    return frame


def profile_dataset(path: Path, extension: str) -> ProfiledDataset:
    frame, sheet_names = read_dataset(path, extension)
    frame = normalize_frame(frame)

    row_count = frame.height
    column_count = frame.width
    profiles: list[ProfiledColumn] = []

    for column_name, dtype in frame.schema.items():
        series = frame.get_column(column_name)
        null_count = int(series.null_count())
        distinct_count = int(series.n_unique())
        duplicate_count = max(row_count - distinct_count, 0)
        null_percentage = round((null_count / row_count * 100.0), 4) if row_count else 0.0
        non_null = series.drop_nulls()
        minimum_value = series_to_json_value(non_null.min()) if len(non_null) else None
        maximum_value = series_to_json_value(non_null.max()) if len(non_null) else None
        sample_values = [
            series_to_json_value(value)
            for value in non_null.head(5).to_list()
            if series_to_json_value(value) is not None
        ]
        profiles.append(
            ProfiledColumn(
                column_name=column_name,
                detected_type=str(dtype),
                null_count=null_count,
                null_percentage=null_percentage,
                distinct_count=distinct_count,
                duplicate_count=duplicate_count,
                minimum_value=minimum_value,
                maximum_value=maximum_value,
                sample_values=sample_values,
            )
        )

    return ProfiledDataset(
        frame=frame,
        columns=profiles,
        row_count=row_count,
        column_count=column_count,
        sheet_names=sheet_names,
    )
