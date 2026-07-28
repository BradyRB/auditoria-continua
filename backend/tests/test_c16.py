from pathlib import Path

import duckdb
import polars as pl

from app.audit_engine.models import ResolvedMapping, TestExecutionContext
from app.audit_engine.tests.c16 import TerminatedEmployeesAgainstActiveDirectoryTest


def _mapping(
    file_id: str,
    source_type: str,
    normalized_path: Path,
    canonical_field: str,
    source_column: str,
) -> ResolvedMapping:
    return ResolvedMapping(
        file_id=file_id,
        source_type=source_type,
        relation_name=f"uploaded_file_{file_id}",
        normalized_path=normalized_path,
        canonical_field=canonical_field,
        source_column=source_column,
        transformation=None,
    )


def test_c16_returns_exception_for_active_directory_account_enabled(tmp_path: Path) -> None:
    terminated_path = tmp_path / "terminated.parquet"
    ad_path = tmp_path / "ad.parquet"

    pl.DataFrame(
        {"employee_identifier": ["1001"], "termination_date": ["2026-01-10"]}
    ).write_parquet(terminated_path)
    pl.DataFrame(
        {
            "ad_username": ["jdoe"],
            "ad_employee_identifier": ["1001"],
            "ad_enabled": [True],
            "ad_last_login": ["2026-07-20 10:00:00"],
        }
    ).write_parquet(ad_path)

    context = TestExecutionContext(
        project_id="project-1",
        test_code="C-16",
        required_fields=[
            "employee_identifier",
            "termination_date",
            "ad_username",
            "ad_employee_identifier",
            "ad_enabled",
            "ad_last_login",
        ],
        required_sources=["terminated_employees", "active_directory"],
        mappings=[
            _mapping("terminated", "terminated_employees", terminated_path, "employee_identifier", "employee_identifier"),
            _mapping("terminated", "terminated_employees", terminated_path, "termination_date", "termination_date"),
            _mapping("ad", "active_directory", ad_path, "ad_username", "ad_username"),
            _mapping("ad", "active_directory", ad_path, "ad_employee_identifier", "ad_employee_identifier"),
            _mapping("ad", "active_directory", ad_path, "ad_enabled", "ad_enabled"),
            _mapping("ad", "active_directory", ad_path, "ad_last_login", "ad_last_login"),
        ],
        parameters={},
    )

    records_analyzed, findings, _ = TerminatedEmployeesAgainstActiveDirectoryTest().execute(
        duckdb.connect(":memory:"), context
    )

    assert records_analyzed == 1
    assert len(findings) == 1
    assert findings[0].record_key == "1001::jdoe"


def test_c16_returns_no_exception_when_ad_account_is_disabled(tmp_path: Path) -> None:
    terminated_path = tmp_path / "terminated.parquet"
    ad_path = tmp_path / "ad.parquet"

    pl.DataFrame(
        {"employee_identifier": ["1001"], "termination_date": ["2026-01-10"]}
    ).write_parquet(terminated_path)
    pl.DataFrame(
        {
            "ad_username": ["jdoe"],
            "ad_employee_identifier": ["1001"],
            "ad_enabled": [False],
            "ad_last_login": ["2026-07-20 10:00:00"],
        }
    ).write_parquet(ad_path)

    context = TestExecutionContext(
        project_id="project-1",
        test_code="C-16",
        required_fields=[
            "employee_identifier",
            "termination_date",
            "ad_username",
            "ad_employee_identifier",
            "ad_enabled",
            "ad_last_login",
        ],
        required_sources=["terminated_employees", "active_directory"],
        mappings=[
            _mapping("terminated", "terminated_employees", terminated_path, "employee_identifier", "employee_identifier"),
            _mapping("terminated", "terminated_employees", terminated_path, "termination_date", "termination_date"),
            _mapping("ad", "active_directory", ad_path, "ad_username", "ad_username"),
            _mapping("ad", "active_directory", ad_path, "ad_employee_identifier", "ad_employee_identifier"),
            _mapping("ad", "active_directory", ad_path, "ad_enabled", "ad_enabled"),
            _mapping("ad", "active_directory", ad_path, "ad_last_login", "ad_last_login"),
        ],
        parameters={},
    )

    records_analyzed, findings, _ = TerminatedEmployeesAgainstActiveDirectoryTest().execute(
        duckdb.connect(":memory:"), context
    )

    assert records_analyzed == 1
    assert findings == []
