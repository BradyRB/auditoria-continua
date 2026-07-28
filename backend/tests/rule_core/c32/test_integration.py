"""End-to-end and quality tests for C-32."""

from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
from typing import Any

from audit_rules import (
    C32Configuration,
    C32Sources,
    ExecutionContext,
    ReconciliationToleranceMode,
    UnmappedRecordTreatment,
    run_c32,
)
from audit_rules.common.results import ExecutionStatus


def _codes(result: Any) -> set[str]:
    return {issue.code for issue in result.data_quality_issues}


def _types(result: Any) -> set[str]:
    return {finding.finding_type for finding in result.findings}


def _replace_records(
    sources: C32Sources,
    field: str,
    records: tuple[dict[str, Any], ...],
) -> C32Sources:
    batch = getattr(sources, field)
    return sources.model_copy(update={field: batch.model_copy(update={"records": records})})


def test_complete_vertical_slice(
    c32_sources: C32Sources,
    c32_configuration: C32Configuration,
    c32_execution_context: ExecutionContext,
) -> None:
    result = run_c32(c32_sources, c32_configuration, c32_execution_context)
    assert result.execution_status is ExecutionStatus.COMPLETED
    assert result.test_code == "C-32"
    assert {
        "DIFFERENCE_ABOVE_TOLERANCE",
        "UNMAPPED_CORE_BALANCE",
        "ACCOUNTING_BALANCE_WITHOUT_CORE",
        "CORE_BALANCE_WITHOUT_ACCOUNTING",
    }.issubset(_types(result))
    summary = result.reconciliation_summary
    assert summary.unmapped_record_count == 1
    assert summary.modules_evaluated == ("DEPOSITS", "LOANS", "PAYMENTS")
    assert summary.total_core_mapped == Decimal("5560.000000000000")
    assert result.records_received == 26
    assert result.records_accepted + result.records_rejected == result.records_received
    assert "INVALID_MAPPING" in _codes(result)
    assert result.model_dump(mode="json")["test_code"] == "C-32"


def test_many_to_one_is_aggregated_once(
    c32_sources: C32Sources,
    c32_configuration: C32Configuration,
    c32_execution_context: ExecutionContext,
) -> None:
    result = run_c32(c32_sources, c32_configuration, c32_execution_context)
    references = {
        reference for finding in result.findings for reference in finding.source_record_references
    }
    assert "core-ref-003a" not in references
    assert "core-ref-003b" not in references


def test_allowed_sign_multiplier_reconciles(
    c32_sources: C32Sources,
    c32_configuration: C32Configuration,
    c32_execution_context: ExecutionContext,
) -> None:
    result = run_c32(c32_sources, c32_configuration, c32_execution_context)
    assert "core-ref-007" not in {
        reference for finding in result.findings for reference in finding.source_record_references
    }


def test_one_to_many_mapping_is_ambiguous_and_not_distributed(
    c32_sources: C32Sources,
    c32_configuration: C32Configuration,
    c32_execution_context: ExecutionContext,
) -> None:
    mapping = c32_sources.core_accounting_mapping.records
    competing = mapping[0] | {
        "mapping_id": "m32-ambiguous",
        "target_accounting_account": "119991",
        "source_record_reference": "map32-ref-ambiguous",
    }
    sources = _replace_records(
        c32_sources,
        "core_accounting_mapping",
        (*mapping, competing),
    )
    result = run_c32(sources, c32_configuration, c32_execution_context)
    assert "AMBIGUOUS_CORE_MAPPING" in _types(result)
    finding = next(
        item for item in result.findings if item.finding_type == "AMBIGUOUS_CORE_MAPPING"
    )
    assert finding.difference_amount is None


def test_duplicate_and_overlapping_mapping_are_reported(
    c32_sources: C32Sources,
    c32_configuration: C32Configuration,
    c32_execution_context: ExecutionContext,
) -> None:
    mapping = c32_sources.core_accounting_mapping.records
    duplicate = mapping[0] | {
        "mapping_id": "m32-duplicate",
        "source_record_reference": "map32-ref-duplicate",
    }
    sources = _replace_records(
        c32_sources,
        "core_accounting_mapping",
        (*mapping, duplicate),
    )
    result = run_c32(sources, c32_configuration, c32_execution_context)
    assert "DUPLICATE_OR_OVERLAPPING_MAPPING" in _codes(result)
    assert "DUPLICATE_OR_OVERLAPPING_MAPPING" in _types(result)


def test_invalid_sign_multiplier_is_rejected(
    c32_sources: C32Sources,
    c32_configuration: C32Configuration,
    c32_execution_context: ExecutionContext,
) -> None:
    mapping = list(c32_sources.core_accounting_mapping.records)
    mapping[0] = mapping[0] | {"sign_multiplier": "2"}
    sources = _replace_records(
        c32_sources,
        "core_accounting_mapping",
        tuple(mapping),
    )
    result = run_c32(sources, c32_configuration, c32_execution_context)
    assert "INVALID_SIGN_MULTIPLIER" in _codes(result)
    assert "core-ref-001" in {
        reference for finding in result.findings for reference in finding.source_record_references
    }


def test_unmapped_treatment_can_block(
    c32_sources: C32Sources,
    c32_configuration: C32Configuration,
    c32_execution_context: ExecutionContext,
) -> None:
    payload = c32_configuration.model_dump()
    payload["treatment_of_unmapped_records"] = UnmappedRecordTreatment.BLOCK
    configuration = C32Configuration.model_validate(payload)
    result = run_c32(c32_sources, configuration, c32_execution_context)
    assert result.execution_status is ExecutionStatus.BLOCKED
    assert result.findings == ()


def test_cutoff_mismatch_blocks(
    c32_sources: C32Sources,
    c32_configuration: C32Configuration,
    c32_execution_context: ExecutionContext,
) -> None:
    core = c32_sources.core_balances.records
    sources = _replace_records(
        c32_sources,
        "core_balances",
        (core[0] | {"as_of_date": "2026-06-29"}, *core[1:]),
    )
    result = run_c32(sources, c32_configuration, c32_execution_context)
    assert result.execution_status is ExecutionStatus.BLOCKED
    assert result.reconciliation_summary.net_difference == Decimal(0)


def test_required_module_balance_type_and_product_are_validated(
    c32_sources: C32Sources,
    c32_configuration: C32Configuration,
    c32_execution_context: ExecutionContext,
) -> None:
    core = c32_sources.core_balances.records
    changed = (
        core[0] | {"module_code": ""},
        core[1] | {"balance_type": ""},
        core[2] | {"product_code": ""},
        *core[3:],
    )
    sources = _replace_records(c32_sources, "core_balances", changed)
    result = run_c32(sources, c32_configuration, c32_execution_context)
    assert "RECEIVED_ACCEPTED_TOTAL_DIFFERENCE" in _codes(result)
    assert result.records_rejected >= 3


def test_invalid_amount_duplicate_and_empty_source(
    c32_sources: C32Sources,
    c32_configuration: C32Configuration,
    c32_execution_context: ExecutionContext,
) -> None:
    first = c32_sources.core_balances.records[0]
    sources = _replace_records(
        c32_sources,
        "core_balances",
        (*c32_sources.core_balances.records, first, first | {"balance_amount": "bad"}),
    )
    result = run_c32(sources, c32_configuration, c32_execution_context)
    assert {"DUPLICATE_RECORD", "INVALID_AMOUNT"}.issubset(_codes(result))

    empty = _replace_records(c32_sources, "core_balances", ())
    assert (
        run_c32(empty, c32_configuration, c32_execution_context).execution_status
        is ExecutionStatus.BLOCKED
    )


def test_tolerance_boundary_and_zero_denominator(
    c32_sources: C32Sources,
    c32_configuration: C32Configuration,
    c32_execution_context: ExecutionContext,
) -> None:
    accounting = list(c32_sources.accounting_system_balances.records)
    accounting[0] = accounting[0] | {"ending_balance": "999.00"}
    sources = _replace_records(
        c32_sources,
        "accounting_system_balances",
        tuple(accounting),
    )
    payload = c32_configuration.model_dump()
    payload["relative_tolerance"] = Decimal("0.01")
    payload["tolerance_mode"] = ReconciliationToleranceMode.EITHER
    configuration = C32Configuration.model_validate(payload)
    result = run_c32(sources, configuration, c32_execution_context)
    assert "core-ref-001" not in {
        reference for finding in result.findings for reference in finding.source_record_references
    }
    assert all(
        finding.tolerance_used.relative_base_amount != Decimal(0)
        or finding.difference_percentage is None
        for finding in result.findings
    )


def test_determinism_and_no_input_mutation(
    c32_sources: C32Sources,
    c32_configuration: C32Configuration,
    c32_execution_context: ExecutionContext,
) -> None:
    before = deepcopy(c32_sources.model_dump(mode="python"))
    first = run_c32(c32_sources, c32_configuration, c32_execution_context)
    second = run_c32(c32_sources, c32_configuration, c32_execution_context)
    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    assert c32_sources.model_dump(mode="python") == before
