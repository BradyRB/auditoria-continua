"""End-to-end and quality tests for C-31."""

from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
from typing import Any

from audit_rules import (
    C31Configuration,
    C31Sources,
    ComponentTreatment,
    DepositAmountField,
    ExecutionContext,
    ReconciliationExpectedSign,
    ReconciliationToleranceMode,
    SourceBatch,
    run_c31,
)
from audit_rules.common.results import ExecutionStatus


def _codes(result: Any) -> set[str]:
    return {issue.code for issue in result.data_quality_issues}


def _types(result: Any) -> set[str]:
    return {finding.finding_type for finding in result.findings}


def _replace_records(
    sources: C31Sources,
    field: str,
    records: tuple[dict[str, Any], ...],
) -> C31Sources:
    batch = getattr(sources, field)
    return sources.model_copy(update={field: batch.model_copy(update={"records": records})})


def test_complete_vertical_slice(
    c31_sources: C31Sources,
    c31_configuration: C31Configuration,
    c31_execution_context: ExecutionContext,
) -> None:
    result = run_c31(c31_sources, c31_configuration, c31_execution_context)
    assert result.execution_status is ExecutionStatus.COMPLETED
    assert result.test_code == "C-31"
    assert {
        "DIFFERENCE_ABOVE_TOLERANCE",
        "UNMAPPED_DEPOSIT_RECORDS",
        "GL_BALANCE_WITHOUT_DEPOSIT_SUBLEDGER",
        "DEPOSIT_SUBLEDGER_WITHOUT_GL_BALANCE",
    }.issubset(_types(result))
    assert result.reconciliation_summary.unmapped_record_count == 1
    assert result.reconciliation_summary.products_evaluated == (
        "CERT",
        "ORPHAN",
        "SAV",
        "TERM",
    )
    assert result.records_received == 29
    assert result.records_accepted + result.records_rejected == result.records_received
    assert "INVALID_MAPPING" in _codes(result)
    payload = result.model_dump(mode="json")
    assert payload["test_code"] == "C-31"
    assert "customer_id" not in str(payload)


def test_exact_boundary_and_below_are_reconciled(
    c31_sources: C31Sources,
    c31_configuration: C31Configuration,
    c31_execution_context: ExecutionContext,
) -> None:
    ledger = list(c31_sources.general_ledger_deposit_balances.records)
    ledger[0] = ledger[0] | {"ending_balance": "999.00"}
    ledger[1] = ledger[1] | {"ending_balance": "1999.50"}
    sources = _replace_records(
        c31_sources,
        "general_ledger_deposit_balances",
        tuple(ledger),
    )
    result = run_c31(sources, c31_configuration, c31_execution_context)
    references = {
        reference for finding in result.findings for reference in finding.source_record_references
    }
    assert "dep-ref-001" not in references
    assert "dep-ref-002" not in references


def test_ambiguous_mapping_is_not_selected(
    c31_sources: C31Sources,
    c31_configuration: C31Configuration,
    c31_execution_context: ExecutionContext,
) -> None:
    mapping = c31_sources.deposit_account_mapping.records
    competing = mapping[0] | {
        "mapping_id": "m31-ambiguous",
        "target_gl_account": "219991",
        "source_record_reference": "map31-ref-ambiguous",
    }
    sources = _replace_records(
        c31_sources,
        "deposit_account_mapping",
        (*mapping, competing),
    )
    result = run_c31(sources, c31_configuration, c31_execution_context)
    assert "AMBIGUOUS_DEPOSIT_MAPPING" in _types(result)
    finding = next(
        item for item in result.findings if item.finding_type == "AMBIGUOUS_DEPOSIT_MAPPING"
    )
    assert finding.difference_amount is None


def test_cutoff_mismatch_blocks(
    c31_sources: C31Sources,
    c31_configuration: C31Configuration,
    c31_execution_context: ExecutionContext,
) -> None:
    records = c31_sources.deposit_subledger.records
    sources = _replace_records(
        c31_sources,
        "deposit_subledger",
        (records[0] | {"as_of_date": "2026-06-29"}, *records[1:]),
    )
    result = run_c31(sources, c31_configuration, c31_execution_context)
    assert result.execution_status is ExecutionStatus.BLOCKED
    assert result.findings == ()
    assert result.reconciliation_summary.net_difference == Decimal(0)


def test_stale_source_blocks(
    c31_sources: C31Sources,
    c31_configuration: C31Configuration,
    c31_execution_context: ExecutionContext,
) -> None:
    sources = c31_sources.model_copy(
        update={
            "deposit_subledger": c31_sources.deposit_subledger.model_copy(
                update={"source_as_of": "2026-06-20T18:00:00-04:00"}
            )
        }
    )
    assert (
        run_c31(sources, c31_configuration, c31_execution_context).execution_status
        is ExecutionStatus.BLOCKED
    )


def test_empty_source_blocks(
    c31_sources: C31Sources,
    c31_configuration: C31Configuration,
    c31_execution_context: ExecutionContext,
) -> None:
    sources = _replace_records(c31_sources, "deposit_subledger", ())
    result = run_c31(sources, c31_configuration, c31_execution_context)
    assert result.execution_status is ExecutionStatus.BLOCKED
    assert "EMPTY_REQUIRED_SOURCE" in _codes(result)


def test_invalid_null_float_duplicate_and_unexpected_sign_are_reported(
    c31_sources: C31Sources,
    c31_configuration: C31Configuration,
    c31_execution_context: ExecutionContext,
) -> None:
    first = c31_sources.deposit_subledger.records[0]
    extra = (
        first | {"record_id": "bad-text", "principal_balance": "invalid"},
        first | {"record_id": "bad-null", "principal_balance": None},
        first | {"record_id": "bad-float", "principal_balance": 1.5},
        first,
    )
    sources = _replace_records(
        c31_sources,
        "deposit_subledger",
        (*c31_sources.deposit_subledger.records, *extra),
    )
    payload = c31_configuration.model_dump()
    currencies = list(payload["currency_rules"])
    currencies[0]["expected_sign"] = ReconciliationExpectedSign.NONNEGATIVE
    payload["currency_rules"] = currencies
    configuration = C31Configuration.model_validate(payload)
    result = run_c31(sources, configuration, c31_execution_context)
    assert {
        "INVALID_AMOUNT",
        "NULL_AMOUNT",
        "FLOAT_AMOUNT_NOT_ALLOWED",
        "DUPLICATE_RECORD",
        "UNEXPECTED_SIGN",
    }.issubset(_codes(result))


def test_interest_and_blocked_components_require_explicit_configuration(
    c31_sources: C31Sources,
    c31_configuration: C31Configuration,
    c31_execution_context: ExecutionContext,
) -> None:
    record = c31_sources.deposit_subledger.records[0] | {
        "principal_balance": "900.00",
        "accrued_interest_payable": "75.00",
        "blocked_balance": "25.00",
    }
    sources = _replace_records(
        c31_sources,
        "deposit_subledger",
        (record, *c31_sources.deposit_subledger.records[1:]),
    )
    payload = c31_configuration.model_dump()
    payload["deposit_amount_definition"] = {
        "components": [
            DepositAmountField.PRINCIPAL_BALANCE,
            DepositAmountField.ACCRUED_INTEREST_PAYABLE,
            DepositAmountField.BLOCKED_BALANCE,
        ]
    }
    payload["treatment_of_accrued_interest"] = ComponentTreatment.INCLUDED_BY_AMOUNT_DEFINITION
    payload["treatment_of_blocked_balances"] = ComponentTreatment.INCLUDED_BY_AMOUNT_DEFINITION
    configuration = C31Configuration.model_validate(payload)
    result = run_c31(sources, configuration, c31_execution_context)
    assert "dep-ref-001" not in {
        reference for finding in result.findings for reference in finding.source_record_references
    }


def test_zero_denominator_uses_absolute_tolerance(
    c31_sources: C31Sources,
    c31_configuration: C31Configuration,
    c31_execution_context: ExecutionContext,
) -> None:
    payload = c31_configuration.model_dump()
    payload["relative_tolerance"] = Decimal("0.01")
    payload["tolerance_mode"] = ReconciliationToleranceMode.EITHER
    configuration = C31Configuration.model_validate(payload)
    result = run_c31(c31_sources, configuration, c31_execution_context)
    zero = [
        finding for finding in result.findings if "dep-ref-010" in finding.source_record_references
    ]
    assert zero == []


def test_determinism_and_no_input_mutation(
    c31_sources: C31Sources,
    c31_configuration: C31Configuration,
    c31_execution_context: ExecutionContext,
) -> None:
    before = deepcopy(c31_sources.model_dump(mode="python"))
    first = run_c31(c31_sources, c31_configuration, c31_execution_context)
    second = run_c31(c31_sources, c31_configuration, c31_execution_context)
    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    assert c31_sources.model_dump(mode="python") == before


def test_contract_accepts_caller_batches_only(c31_sources: C31Sources) -> None:
    assert all(
        isinstance(batch, SourceBatch)
        for batch in (
            c31_sources.deposit_subledger,
            c31_sources.general_ledger_deposit_balances,
            c31_sources.deposit_account_mapping,
        )
    )
