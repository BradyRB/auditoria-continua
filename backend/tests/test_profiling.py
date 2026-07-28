from pathlib import Path

from app.ingestion.profiling import profile_dataset


def test_profile_dataset_csv_detects_columns_and_nulls(tmp_path: Path) -> None:
    sample = tmp_path / "sample.csv"
    sample.write_text(
        "employee id,termination date,enabled\n"
        "1001,2026-01-10,true\n"
        "1002,,false\n",
        encoding="utf-8",
    )

    profiled = profile_dataset(sample, ".csv")

    assert profiled.row_count == 2
    assert profiled.column_count == 3
    assert profiled.columns[0].column_name == "employee_id"
    assert profiled.columns[1].null_count == 1
