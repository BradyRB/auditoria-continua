"""End-to-end tests for the complete C-16 vertical slice."""

from __future__ import annotations

from typing import Any

from audit_rules import C16Configuration, C16Sources, ExecutionContext, SourceBatch, run_c16
from audit_rules.c16_terminated_ad.contracts import LinkKey
from audit_rules.common.results import EvidenceStrength, ExecutionStatus


def _issue_codes(result: Any) -> set[str]:
    return {issue.code for issue in result.data_quality_issues}


def test_complete_vertical_slice(
    sources: C16Sources,
    configuration: C16Configuration,
    execution_context: ExecutionContext,
) -> None:
    """The synthetic population exercises exposure, activity and clean disablement."""
    result = run_c16(sources, configuration, execution_context)

    assert result.execution_status is ExecutionStatus.COMPLETED
    assert result.findings_count == 5
    assert result.control_metrics["ENABLED_AFTER_TERMINATION"] == 4
    assert result.control_metrics["ACTIVITY_AFTER_TERMINATION"] == 1
    assert result.control_metrics["DISABLED_AS_EXPECTED"] == 1
    assert result.control_metrics["employees_with_multiple_ad_accounts"] == 1

    activity = [
        finding
        for finding in result.findings
        if finding.finding_type == "ACTIVITY_AFTER_TERMINATION"
    ]
    assert len(activity) == 1
    assert activity[0].evidence_strength is EvidenceStrength.CONFIRMED_POST_TERMINATION_ACTIVITY
    assert activity[0].match_key_used == "employee_id"
    assert "event-carol-post" in activity[0].source_record_references

    exposures = [
        finding
        for finding in result.findings
        if finding.finding_type == "ENABLED_AFTER_TERMINATION"
    ]
    assert len(exposures) == 4
    assert all(finding.evidence_strength is EvidenceStrength.EXPOSURE_ONLY for finding in exposures)
    assert any(finding.match_key_used == "national_id" for finding in exposures)
    assert any(finding.match_key_used == "username" for finding in exposures)
    assert all("full_name" not in finding.observed_values for finding in result.findings)
    assert all(
        "001000000" not in str(finding.model_dump(mode="json")) for finding in result.findings
    )

    codes = _issue_codes(result)
    assert "DUPLICATE_HR_LINK_KEY" in codes
    assert "AD_ACCOUNT_MATCHES_MULTIPLE_EMPLOYEES" in codes
    assert "EVENT_AFTER_CUTOFF" in codes
    assert "INVALID_TERMINATION_DATE" in codes
    assert "INSUFFICIENT_LINKAGE_DATA" in codes
    assert "UNKNOWN_ACCOUNT_STATE" in codes
    assert "MULTIPLE_AD_ACCOUNTS_PER_EMPLOYEE" in codes


def test_result_is_stable_for_identical_inputs(
    sources: C16Sources,
    configuration: C16Configuration,
    execution_context: ExecutionContext,
) -> None:
    """The library does not consult the wall clock or generate random identifiers."""
    first = run_c16(sources, configuration, execution_context)
    second = run_c16(sources, configuration, execution_context)
    assert first.model_dump_json() == second.model_dump_json()


def test_missing_events_downgrades_activity_to_exposure(
    sources: C16Sources,
    configuration: C16Configuration,
    execution_context: ExecutionContext,
) -> None:
    """A last-logon attribute alone never proves post-termination activity."""
    no_events = sources.model_copy(update={"ad_authentication_events": None})
    result = run_c16(no_events, configuration, execution_context)

    assert result.execution_status is ExecutionStatus.COMPLETED
    assert result.control_metrics["ACTIVITY_AFTER_TERMINATION"] == 0
    assert result.control_metrics["ENABLED_AFTER_TERMINATION"] == 5
    assert any("solo puede identificar exposición" in warning for warning in result.warnings)


def test_username_only_row_is_not_linked_without_authorization(
    sources: C16Sources,
    configuration: C16Configuration,
    execution_context: ExecutionContext,
) -> None:
    """Disabling username linkage removes that candidate without fuzzy fallback."""
    no_username = configuration.model_copy(
        update={
            "enabled_match_keys": (LinkKey.EMPLOYEE_ID, LinkKey.NATIONAL_ID),
            "key_priority": (LinkKey.EMPLOYEE_ID, LinkKey.NATIONAL_ID),
            "allow_username_matching": False,
        }
    )
    result = run_c16(sources, no_username, execution_context)

    assert result.findings_count == 4
    assert all(finding.match_key_used != "username" for finding in result.findings)


def test_missing_source_as_of_blocks_execution(
    sources: C16Sources,
    configuration: C16Configuration,
    execution_context: ExecutionContext,
) -> None:
    """A snapshot with no effective date cannot support an as-of conclusion."""
    invalid_ad = sources.ad_accounts_snapshot.model_copy(update={"source_as_of": None})
    invalid_sources = sources.model_copy(update={"ad_accounts_snapshot": invalid_ad})

    result = run_c16(invalid_sources, configuration, execution_context)

    assert result.execution_status is ExecutionStatus.BLOCKED
    assert result.findings_count == 0
    assert result.records_evaluated == 0
    assert "MISSING_SOURCE_AS_OF" in _issue_codes(result)


def test_stale_source_blocks_under_synthetic_policy(
    sources: C16Sources,
    configuration: C16Configuration,
    execution_context: ExecutionContext,
) -> None:
    """Maximum source age remains external and can block a run."""
    stale_ad = sources.ad_accounts_snapshot.model_copy(
        update={"source_as_of": "2026-05-01T18:00:00-04:00"}
    )
    stale_sources = sources.model_copy(update={"ad_accounts_snapshot": stale_ad})

    result = run_c16(stale_sources, configuration, execution_context)

    assert result.execution_status is ExecutionStatus.BLOCKED
    assert "STALE_SOURCE" in _issue_codes(result)


def test_empty_required_source_blocks_execution(
    sources: C16Sources,
    configuration: C16Configuration,
    execution_context: ExecutionContext,
) -> None:
    """An empty AD population cannot silently produce a clean result."""
    empty_ad = sources.ad_accounts_snapshot.model_copy(update={"records": ()})
    empty_sources = sources.model_copy(update={"ad_accounts_snapshot": empty_ad})

    result = run_c16(empty_sources, configuration, execution_context)

    assert result.execution_status is ExecutionStatus.BLOCKED
    assert "EMPTY_REQUIRED_SOURCE" in _issue_codes(result)


def test_date_only_termination_does_not_claim_same_day_activity(
    configuration: C16Configuration,
    execution_context: ExecutionContext,
) -> None:
    """Unknown effective time makes a same-day event insufficient for confirmation."""
    common = {
        "source_as_of": "2026-06-30T18:00:00-04:00",
        "source_timezone": "America/Santo_Domingo",
        "schema_version": "1.0",
    }
    sources = C16Sources(
        rrhh_desvinculados=SourceBatch(
            name="rrhh_desvinculados",
            source_system="rrhh",
            records=(
                {
                    "record_reference": "hr-date-only",
                    "employee_id": "EMP-100",
                    "termination_date": "2026-06-15",
                },
            ),
            **common,
        ),
        ad_accounts_snapshot=SourceBatch(
            name="ad_accounts_snapshot",
            source_system="ad",
            records=(
                {
                    "record_reference": "ad-date-only",
                    "employee_id": "EMP-100",
                    "username": "date.only",
                    "enabled": True,
                },
            ),
            **common,
        ),
        ad_authentication_events=SourceBatch(
            name="ad_authentication_events",
            source_system="events",
            records=(
                {
                    "record_reference": "event-same-day",
                    "username": "date.only",
                    "event_at": "2026-06-15T20:00:00-04:00",
                    "authentication_success": True,
                },
            ),
            **common,
        ),
    )

    result = run_c16(sources, configuration, execution_context)

    assert result.findings_count == 1
    assert result.findings[0].finding_type == "ENABLED_AFTER_TERMINATION"
    assert result.findings[0].evidence_strength is EvidenceStrength.EXPOSURE_ONLY
