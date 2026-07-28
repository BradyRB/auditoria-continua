"""Shared synthetic inputs for C-16 tests."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from audit_rules import (
    C16Configuration,
    C16Sources,
    ExecutionContext,
    SourceBatch,
)
from audit_rules.c16_terminated_ad.contracts import LinkKey

FIXTURES = Path(__file__).parent / "fixtures" / "c16"


def load_records(name: str) -> tuple[dict[str, Any], ...]:
    """Load one committed synthetic fixture."""
    return tuple(json.loads((FIXTURES / name).read_text(encoding="utf-8")))


@pytest.fixture
def configuration() -> C16Configuration:
    """Configuration explicitly authorizing username linkage for one test record."""
    return C16Configuration(
        cutoff_at=datetime.fromisoformat("2026-06-30T23:59:59-04:00"),
        timezone="America/Santo_Domingo",
        maximum_source_age_days=7,
        enabled_values=("enabled", "active", "yes", "true", "1"),
        disabled_values=("disabled", "inactive", "no", "false", "0"),
        enabled_match_keys=(
            LinkKey.EMPLOYEE_ID,
            LinkKey.NATIONAL_ID,
            LinkKey.USERNAME,
        ),
        key_priority=(
            LinkKey.EMPLOYEE_ID,
            LinkKey.NATIONAL_ID,
            LinkKey.USERNAME,
        ),
        allow_username_matching=True,
        grace_period_days=0,
        grace_period_approved=False,
    )


@pytest.fixture
def execution_context() -> ExecutionContext:
    """Deterministic caller-injected execution metadata."""
    return ExecutionContext(
        execution_id="synthetic-c16-001",
        started_at=datetime.fromisoformat("2026-07-01T10:00:00-04:00"),
        completed_at=datetime.fromisoformat("2026-07-01T10:00:01-04:00"),
        actor="synthetic-test",
    )


@pytest.fixture
def sources() -> C16Sources:
    """Complete synthetic C-16 source set."""
    common = {
        "source_as_of": "2026-06-30T18:00:00-04:00",
        "extracted_at": "2026-06-30T19:00:00-04:00",
        "source_timezone": "America/Santo_Domingo",
        "schema_version": "1.0",
    }
    return C16Sources(
        rrhh_desvinculados=SourceBatch(
            name="rrhh_desvinculados",
            records=load_records("rrhh_desvinculados.json"),
            source_system="rrhh_sintetico",
            **common,
        ),
        ad_accounts_snapshot=SourceBatch(
            name="ad_accounts_snapshot",
            records=load_records("ad_accounts_snapshot.json"),
            source_system="ad_sintetico",
            **common,
        ),
        ad_authentication_events=SourceBatch(
            name="ad_authentication_events",
            records=load_records("ad_authentication_events.json"),
            source_system="eventos_ad_sinteticos",
            **common,
        ),
    )
