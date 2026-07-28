"""End-to-end tests for C-30."""

from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
from typing import Any

from audit_rules import (
    AuxiliaryAmountDefinition,
    AuxiliaryAmountField,
    C30Configuration,
    C30Sources,
    ExecutionContext,
    ExpectedSign,
    SourceBatch,
    ToleranceMode,
    run_c30,
)
from audit_rules.common.results import ExecutionStatus


def _issue_codes(result: Any) -> set[str]:
    return {issue.code for issue in result.data_quality_issues}


def _finding_types(result: Any) -> set[str]:
    return {finding.finding_type for finding in result.findings}


def test_complete_vertical_slice(
    c30_sources: C30Sources,
    c30_configuration: C30Configuration,
    c30_execution_context: ExecutionContext,
) -> None:
    """The complete synthetic population reconciles and exposes each exception."""
    result = run_c30(c30_sources, c30_configuration, c30_execution_context)

    assert result.execution_status is ExecutionStatus.COMPLETED
    assert result.reconciliation_summary.reconciled_group_count == 10
    assert result.reconciliation_summary.unreconciled_group_count == 3
    assert result.reconciliation_summary.unmapped_record_count == 2
    assert result.reconciliation_summary.ambiguous_mapping_count == 1
    assert result.reconciliation_summary.total_subledger_received == Decimal("3571.560000000000")
    assert result.reconciliation_summary.total_subledger_accepted == Decimal("3571.560000000000")
    assert result.reconciliation_summary.total_subledger_mapped == Decimal("3186.560000000000")
    assert result.reconciliation_summary.total_subledger_unmapped == Decimal("85.000000000000")
    assert result.reconciliation_summary.total_general_ledger == Decimal("3024.560000000000")
    assert result.reconciliation_summary.net_difference == Decimal("162.000000000000")
    assert result.reconciliation_summary.absolute_difference == Decimal("282.000000000000")
    assert result.records_received == 45
    assert result.records_accepted == 44
    assert result.records_rejected == 1
    assert result.classification_counts["DIFFERENCE_ABOVE_TOLERANCE"] == 1
    assert result.classification_counts["GL_BALANCE_WITHOUT_SUBLEDGER"] == 1
    assert result.classification_counts["SUBLEDGER_BALANCE_WITHOUT_GL"] == 1
    assert result.classification_counts["UNMAPPED_SUBLEDGER_RECORDS"] == 2
    assert result.classification_counts["AMBIGUOUS_MAPPING"] == 1

    findings = _finding_types(result)
    assert "DIFFERENCE_ABOVE_TOLERANCE" in findings
    assert "GL_BALANCE_WITHOUT_SUBLEDGER" in findings
    assert "SUBLEDGER_BALANCE_WITHOUT_GL" in findings
    assert "UNMAPPED_SUBLEDGER_RECORDS" in findings
    assert "AMBIGUOUS_MAPPING" in findings

    codes = _issue_codes(result)
    assert "DUPLICATE_MAPPING_RULE" in codes
    assert "MAPPING_OUT_OF_EFFECT" in codes
    assert "GL_ACCOUNT_OUT_OF_SCOPE" in codes
    assert "UNMAPPED_SUBLEDGER_RECORDS" in codes
    assert "AMBIGUOUS_MAPPING" in codes

    difference = next(
        finding
        for finding in result.findings
        if finding.finding_type == "DIFFERENCE_ABOVE_TOLERANCE"
    )
    assert difference.auxiliary_balance == Decimal("500.000000000000")
    assert difference.ledger_balance == Decimal("480.000000000000")
    assert difference.difference_amount == Decimal("20.000000000000")
    assert difference.mapping_reference == "map-p2@SYNTH-1"
    assert difference.accounting_dimensions["accounting_account"] == "001200"
    assert "borrower" not in str(result.model_dump(mode="json")).lower()
    ambiguous = next(
        finding for finding in result.findings if finding.finding_type == "AMBIGUOUS_MAPPING"
    )
    assert ambiguous.mapping_reference == "map-p6-a@SYNTH-1|map-p6-b@SYNTH-1"


def test_exact_and_below_tolerance_are_reconciled(
    c30_sources: C30Sources,
    c30_configuration: C30Configuration,
    c30_execution_context: ExecutionContext,
) -> None:
    """Absolute tolerance is inclusive at the configured boundary."""
    result = run_c30(c30_sources, c30_configuration, c30_execution_context)
    exception_refs = {
        reference for finding in result.findings for reference in finding.source_record_references
    }
    assert "sl-ref-003" not in exception_refs
    assert "sl-ref-004" not in exception_refs


def test_relative_tolerance_with_zero_denominator_uses_absolute(
    c30_sources: C30Sources,
    c30_configuration: C30Configuration,
    c30_execution_context: ExecutionContext,
) -> None:
    """Relative comparison never divides by a zero ledger balance."""
    payload = c30_configuration.model_dump()
    payload["relative_tolerance"] = Decimal("0.01")
    payload["tolerance_mode"] = ToleranceMode.EITHER
    configuration = C30Configuration.model_validate(payload)
    result = run_c30(c30_sources, configuration, c30_execution_context)
    assert result.execution_status is ExecutionStatus.COMPLETED
    assert all("sl-ref-014" not in finding.source_record_references for finding in result.findings)


def test_cutoff_mismatch_blocks_financial_conclusion(
    c30_sources: C30Sources,
    c30_configuration: C30Configuration,
    c30_execution_context: ExecutionContext,
) -> None:
    """Balances at incompatible dates are never presented as reconciled."""
    records = list(c30_sources.general_ledger_balances.records)
    records[0] = records[0] | {"as_of_date": "2026-06-29"}
    ledger = c30_sources.general_ledger_balances.model_copy(update={"records": tuple(records)})
    sources = c30_sources.model_copy(update={"general_ledger_balances": ledger})

    result = run_c30(sources, c30_configuration, c30_execution_context)

    assert result.execution_status is ExecutionStatus.BLOCKED
    assert result.findings_count == 0
    assert result.records_evaluated == 0
    assert "CUTOFF_MISMATCH" in _issue_codes(result)
    assert result.reconciliation_summary.reconciled_group_count == 0


def test_stale_source_blocks(
    c30_sources: C30Sources,
    c30_configuration: C30Configuration,
    c30_execution_context: ExecutionContext,
) -> None:
    """Source age is caller-defined and can block execution."""
    stale = c30_sources.loan_portfolio_subledger.model_copy(
        update={"source_as_of": "2026-06-20T18:00:00-04:00"}
    )
    sources = c30_sources.model_copy(update={"loan_portfolio_subledger": stale})
    result = run_c30(sources, c30_configuration, c30_execution_context)
    assert result.execution_status is ExecutionStatus.BLOCKED
    assert "STALE_SOURCE" in _issue_codes(result)


def test_empty_source_blocks(
    c30_sources: C30Sources,
    c30_configuration: C30Configuration,
    c30_execution_context: ExecutionContext,
) -> None:
    """A missing required population cannot produce a clean conclusion."""
    empty = c30_sources.loan_portfolio_subledger.model_copy(update={"records": ()})
    sources = c30_sources.model_copy(update={"loan_portfolio_subledger": empty})
    result = run_c30(sources, c30_configuration, c30_execution_context)
    assert result.execution_status is ExecutionStatus.BLOCKED
    assert "EMPTY_REQUIRED_SOURCE" in _issue_codes(result)


def test_invalid_null_account_currency_duplicate_and_sign_quality(
    c30_sources: C30Sources,
    c30_configuration: C30Configuration,
    c30_execution_context: ExecutionContext,
) -> None:
    """Structural and financial defects are excluded and reported explicitly."""
    bad_records = (
        {
            "record_id": "bad-invalid",
            "product_code": "P1",
            "currency_code": "DOP",
            "principal_balance": "not-a-number",
            "loan_status": "ACTIVE",
            "as_of_date": "2026-06-30",
            "source_record_reference": "bad-ref-1",
        },
        {
            "record_id": "bad-scale",
            "accounting_account": "AUX-001",
            "product_code": "P1",
            "currency_code": "DOP",
            "principal_balance": "1.001",
            "loan_status": "ACTIVE",
            "as_of_date": "2026-06-30",
            "source_record_reference": "bad-ref-scale",
        },
        {
            "record_id": "bad-float",
            "accounting_account": "AUX-001",
            "product_code": "P1",
            "currency_code": "DOP",
            "principal_balance": 10.25,
            "loan_status": "ACTIVE",
            "as_of_date": "2026-06-30",
            "source_record_reference": "bad-ref-float",
        },
        {
            "record_id": "bad-null",
            "accounting_account": "AUX-001",
            "product_code": "P1",
            "currency_code": "DOP",
            "principal_balance": None,
            "loan_status": "ACTIVE",
            "as_of_date": "2026-06-30",
            "source_record_reference": "bad-ref-2",
        },
        {
            "record_id": "bad-currency",
            "accounting_account": "AUX-001",
            "product_code": "P1",
            "currency_code": "",
            "principal_balance": "10.00",
            "loan_status": "ACTIVE",
            "as_of_date": "2026-06-30",
            "source_record_reference": "bad-ref-3",
        },
        {
            "record_id": "duplicate",
            "accounting_account": "",
            "product_code": "P1",
            "currency_code": "DOP",
            "principal_balance": "-10.00",
            "loan_status": "ACTIVE",
            "as_of_date": "2026-06-30",
            "source_record_reference": "bad-ref-4",
        },
        {
            "record_id": "duplicate",
            "accounting_account": "",
            "product_code": "P1",
            "currency_code": "DOP",
            "principal_balance": "-10.00",
            "loan_status": "ACTIVE",
            "as_of_date": "2026-06-30",
            "source_record_reference": "bad-ref-5",
        },
    )
    subledger = c30_sources.loan_portfolio_subledger.model_copy(update={"records": bad_records})
    sources = c30_sources.model_copy(update={"loan_portfolio_subledger": subledger})
    rules = list(c30_configuration.currency_rules)
    rules[0] = rules[0].model_copy(update={"expected_sign": ExpectedSign.NONNEGATIVE})
    configuration = c30_configuration.model_copy(
        update={
            "currency_rules": tuple(rules),
            "blocking_quality_rules": tuple(
                code
                for code in c30_configuration.blocking_quality_rules
                if code != "MISSING_REQUIRED_COLUMN"
            ),
        }
    )

    result = run_c30(sources, configuration, c30_execution_context)

    codes = _issue_codes(result)
    assert "INVALID_AMOUNT" in codes
    assert "NULL_AMOUNT" in codes
    assert "EMPTY_CURRENCY" in codes
    assert "EMPTY_SUBLEDGER_ACCOUNT" in codes
    assert "DUPLICATE_RECORD" in codes
    assert "UNEXPECTED_SIGN" in codes
    assert "INCOMPLETE_RECONCILIATION_DIMENSION" in codes
    assert "RECEIVED_ACCEPTED_TOTAL_DIFFERENCE" in codes
    assert result.records_rejected >= 4


def test_source_dates_must_be_homogeneous_when_configured_as_blocking(
    c30_sources: C30Sources,
    c30_configuration: C30Configuration,
    c30_execution_context: ExecutionContext,
) -> None:
    """Different batch dates are explicit even when each source is individually fresh."""
    ledger = c30_sources.general_ledger_balances.model_copy(
        update={"source_as_of": "2026-06-29T18:00:00-04:00"}
    )
    sources = c30_sources.model_copy(update={"general_ledger_balances": ledger})
    configuration = c30_configuration.model_copy(
        update={
            "blocking_quality_rules": (
                *c30_configuration.blocking_quality_rules,
                "SOURCE_AS_OF_MISMATCH",
            )
        }
    )
    result = run_c30(sources, configuration, c30_execution_context)
    assert result.execution_status is ExecutionStatus.BLOCKED
    assert "SOURCE_AS_OF_MISMATCH" in _issue_codes(result)


def test_missing_required_amount_column_blocks(
    c30_sources: C30Sources,
    c30_configuration: C30Configuration,
    c30_execution_context: ExecutionContext,
) -> None:
    """Schema validation occurs before a financial conclusion is returned."""
    records = tuple(
        {key: value for key, value in record.items() if key != "principal_balance"}
        for record in c30_sources.loan_portfolio_subledger.records
    )
    subledger = c30_sources.loan_portfolio_subledger.model_copy(update={"records": records})
    sources = c30_sources.model_copy(update={"loan_portfolio_subledger": subledger})
    result = run_c30(sources, c30_configuration, c30_execution_context)
    assert result.execution_status is ExecutionStatus.BLOCKED
    assert "MISSING_REQUIRED_COLUMN" in _issue_codes(result)


def test_component_definition_is_explicit(
    c30_configuration: C30Configuration,
    c30_execution_context: ExecutionContext,
) -> None:
    """Principal plus interest is calculated only when both are configured."""
    common = {
        "source_as_of": "2026-06-30T18:00:00-04:00",
        "extracted_at": "2026-07-01T08:00:00-04:00",
        "source_timezone": "America/Santo_Domingo",
        "schema_version": "SYNTH-1",
    }
    sources = C30Sources(
        loan_portfolio_subledger=SourceBatch(
            name="loan_portfolio_subledger",
            records=(
                {
                    "record_id": "components",
                    "product_code": "PC",
                    "currency_code": "DOP",
                    "branch_code": "01",
                    "component_type": "BOOK",
                    "principal_balance": "100.00",
                    "accrued_interest_balance": "5.00",
                    "loan_status": "ACTIVE",
                    "as_of_date": "2026-06-30",
                },
            ),
            source_system="synthetic_core",
            **common,
        ),
        general_ledger_balances=SourceBatch(
            name="general_ledger_balances",
            records=(
                {
                    "record_id": "components-gl",
                    "accounting_account": "003000",
                    "product_code": "PC",
                    "currency_code": "DOP",
                    "branch_code": "01",
                    "component_type": "BOOK",
                    "ending_balance": "105.00",
                    "as_of_date": "2026-06-30",
                },
            ),
            source_system="synthetic_gl",
            **common,
        ),
        account_mapping=SourceBatch(
            name="account_mapping",
            records=(
                {
                    "mapping_id": "components-map",
                    "product_code": "PC",
                    "currency_code": "DOP",
                    "target_gl_account": "003000",
                    "enabled": True,
                    "mapping_version": "SYNTH-1",
                },
            ),
            source_system="synthetic_map",
            **common,
        ),
    )
    configuration = c30_configuration.model_copy(
        update={
            "auxiliary_amount_definition": AuxiliaryAmountDefinition(
                components=(
                    AuxiliaryAmountField.PRINCIPAL_BALANCE,
                    AuxiliaryAmountField.ACCRUED_INTEREST_BALANCE,
                )
            )
        }
    )
    result = run_c30(sources, configuration, c30_execution_context)
    assert result.execution_status is ExecutionStatus.COMPLETED
    assert result.reconciliation_summary.total_subledger_accepted == Decimal("105.000000000000")
    assert result.reconciliation_summary.reconciled_group_count == 1


def test_result_is_deterministic_and_does_not_mutate_inputs(
    c30_sources: C30Sources,
    c30_configuration: C30Configuration,
    c30_execution_context: ExecutionContext,
) -> None:
    """Identical inputs produce identical JSON and remain unchanged."""
    original = deepcopy(c30_sources.model_dump())
    first = run_c30(c30_sources, c30_configuration, c30_execution_context)
    second = run_c30(c30_sources, c30_configuration, c30_execution_context)
    assert first.model_dump_json() == second.model_dump_json()
    assert c30_sources.model_dump() == original


def test_result_is_json_serializable(
    c30_sources: C30Sources,
    c30_configuration: C30Configuration,
    c30_execution_context: ExecutionContext,
) -> None:
    """The future backend can consume the result without custom encoders."""
    result = run_c30(c30_sources, c30_configuration, c30_execution_context)
    payload = result.model_dump(mode="json")
    assert payload["test_code"] == "C-30"
    assert isinstance(payload["reconciliation_summary"]["net_difference"], str)
