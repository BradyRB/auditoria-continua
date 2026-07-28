from pathlib import Path

import duckdb
import polars as pl

from app.audit_engine.models import ResolvedMapping, TestExecutionContext
from app.audit_engine.tests.c30 import LoanAuxiliaryAgainstLedgerTest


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


def test_c30_returns_difference_when_tolerance_is_exceeded(tmp_path: Path) -> None:
    auxiliary_path = tmp_path / "auxiliary.parquet"
    ledger_path = tmp_path / "ledger.parquet"

    pl.DataFrame(
        {"account_code": ["1305"], "period": ["2026-06"], "auxiliary_balance": [1000.0]}
    ).write_parquet(auxiliary_path)
    pl.DataFrame(
        {"account_code": ["1305"], "period": ["2026-06"], "ledger_balance": [900.0]}
    ).write_parquet(ledger_path)

    context = TestExecutionContext(
        project_id="project-1",
        test_code="C-30",
        required_fields=["account_code", "period", "auxiliary_balance", "ledger_balance"],
        required_sources=["loan_auxiliary", "general_ledger"],
        mappings=[
            _mapping("aux", "loan_auxiliary", auxiliary_path, "account_code", "account_code"),
            _mapping("aux", "loan_auxiliary", auxiliary_path, "period", "period"),
            _mapping("aux", "loan_auxiliary", auxiliary_path, "auxiliary_balance", "auxiliary_balance"),
            _mapping("ledger", "general_ledger", ledger_path, "account_code", "account_code"),
            _mapping("ledger", "general_ledger", ledger_path, "period", "period"),
            _mapping("ledger", "general_ledger", ledger_path, "ledger_balance", "ledger_balance"),
        ],
        parameters={"tolerance_amount": 50, "tolerance_percentage": 2},
    )

    records_analyzed, findings, _ = LoanAuxiliaryAgainstLedgerTest().execute(
        duckdb.connect(":memory:"), context
    )

    assert records_analyzed == 1
    assert len(findings) == 1
    assert findings[0].record_key == "1305::2026-06"


def test_c30_returns_no_difference_when_within_tolerance(tmp_path: Path) -> None:
    auxiliary_path = tmp_path / "auxiliary.parquet"
    ledger_path = tmp_path / "ledger.parquet"

    pl.DataFrame(
        {"account_code": ["1305"], "period": ["2026-06"], "auxiliary_balance": [1000.0]}
    ).write_parquet(auxiliary_path)
    pl.DataFrame(
        {"account_code": ["1305"], "period": ["2026-06"], "ledger_balance": [995.0]}
    ).write_parquet(ledger_path)

    context = TestExecutionContext(
        project_id="project-1",
        test_code="C-30",
        required_fields=["account_code", "period", "auxiliary_balance", "ledger_balance"],
        required_sources=["loan_auxiliary", "general_ledger"],
        mappings=[
            _mapping("aux", "loan_auxiliary", auxiliary_path, "account_code", "account_code"),
            _mapping("aux", "loan_auxiliary", auxiliary_path, "period", "period"),
            _mapping("aux", "loan_auxiliary", auxiliary_path, "auxiliary_balance", "auxiliary_balance"),
            _mapping("ledger", "general_ledger", ledger_path, "account_code", "account_code"),
            _mapping("ledger", "general_ledger", ledger_path, "period", "period"),
            _mapping("ledger", "general_ledger", ledger_path, "ledger_balance", "ledger_balance"),
        ],
        parameters={"tolerance_amount": 10, "tolerance_percentage": 2},
    )

    records_analyzed, findings, _ = LoanAuxiliaryAgainstLedgerTest().execute(
        duckdb.connect(":memory:"), context
    )

    assert records_analyzed == 1
    assert findings == []
