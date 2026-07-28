from datetime import UTC, datetime
from pathlib import Path

import duckdb
import polars as pl

from app.audit_engine.models import ResolvedMapping, TestExecutionContext
from app.audit_engine.registry import get_audit_test


def _mapping(
    file_id: str,
    source_type: str,
    normalized_path: Path,
    canonical_field: str,
) -> ResolvedMapping:
    return ResolvedMapping(
        file_id=file_id,
        source_type=source_type,
        relation_name=f"uploaded_file_{file_id}",
        normalized_path=normalized_path,
        canonical_field=canonical_field,
        source_column=canonical_field,
        transformation=None,
    )


def _robust_c16_context(tmp_path: Path, *, include_metadata: bool = True) -> TestExecutionContext:
    terminated_path = tmp_path / "terminated.parquet"
    ad_path = tmp_path / "ad.parquet"
    pl.DataFrame(
        {"employee_identifier": ["EMP-001"], "termination_date": ["2026-06-01"]}
    ).write_parquet(terminated_path)
    pl.DataFrame(
        {
            "ad_username": ["audit.user"],
            "ad_employee_identifier": ["EMP-001"],
            "ad_enabled": [True],
            "ad_last_login": ["2026-05-20T12:00:00-04:00"],
        }
    ).write_parquet(ad_path)

    parameters: dict[str, object] = {
        "rule_configuration": {
            "cutoff_at": "2026-06-30T23:59:59-04:00",
            "timezone": "America/Santo_Domingo",
            "maximum_source_age_days": 7,
            "enabled_values": ["enabled", "active", "true", "1"],
            "disabled_values": ["disabled", "inactive", "false", "0"],
            "grace_period_approved": True,
        }
    }
    if include_metadata:
        parameters["source_metadata"] = {
            "rrhh_desvinculados": {
                "source_as_of": "2026-06-30T18:00:00-04:00",
                "source_system": "rrhh_sintetico",
            },
            "ad_accounts_snapshot": {
                "source_as_of": "2026-06-30T18:00:00-04:00",
                "source_system": "ad_sintetico",
            },
        }

    return TestExecutionContext(
        project_id="project-adapter",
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
            _mapping(
                "terminated",
                "terminated_employees",
                terminated_path,
                "employee_identifier",
            ),
            _mapping(
                "terminated",
                "terminated_employees",
                terminated_path,
                "termination_date",
            ),
            _mapping("ad", "active_directory", ad_path, "ad_username"),
            _mapping("ad", "active_directory", ad_path, "ad_employee_identifier"),
            _mapping("ad", "active_directory", ad_path, "ad_enabled"),
            _mapping("ad", "active_directory", ad_path, "ad_last_login"),
        ],
        parameters=parameters,
        execution_id="execution-adapter",
        started_at=datetime(2026, 7, 1, 12, tzinfo=UTC),
    )


def test_adapter_executes_robust_c16_and_translates_finding(tmp_path: Path) -> None:
    audit_test = get_audit_test("C-16")
    assert audit_test is not None

    run = audit_test.execute(
        duckdb.connect(":memory:"),
        _robust_c16_context(tmp_path),
    )

    assert run.execution_status == "completed"
    assert run.records_analyzed == 1
    assert len(run.findings) == 1
    assert run.findings[0].evidence["evidence_strength"] == "exposure_only"
    assert run.result_payload is not None
    assert run.result_payload["warnings"]
    assert "CURRENT_DATE" not in run.executed_sql


def test_adapter_preserves_blocking_quality_result(tmp_path: Path) -> None:
    audit_test = get_audit_test("C-16")
    assert audit_test is not None

    run = audit_test.execute(
        duckdb.connect(":memory:"),
        _robust_c16_context(tmp_path, include_metadata=False),
    )

    assert run.execution_status == "blocked"
    assert run.findings == []
    assert run.result_payload is not None
    quality_codes = {item["code"] for item in run.result_payload["data_quality_issues"]}
    assert "MISSING_SOURCE_AS_OF" in quality_codes


def test_registry_exposes_all_integrated_rules() -> None:
    assert all(get_audit_test(code) is not None for code in ("C-16", "C-30", "C-31", "C-32"))
