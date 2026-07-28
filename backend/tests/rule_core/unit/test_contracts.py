"""Contract validation tests."""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from audit_rules import C16Configuration
from audit_rules.c16_terminated_ad.contracts import LinkKey


def test_configuration_rejects_overlapping_account_states() -> None:
    """Enabled and disabled vocabularies must be disjoint."""
    with pytest.raises(ValidationError, match="overlap"):
        C16Configuration(
            cutoff_at=datetime.fromisoformat("2026-06-30T23:59:59-04:00"),
            timezone="America/Santo_Domingo",
            maximum_source_age_days=7,
            enabled_values=("active",),
            disabled_values=("ACTIVE",),
        )


def test_username_linkage_requires_explicit_authorization() -> None:
    """Username cannot become an identity key through an implicit default."""
    with pytest.raises(ValidationError, match="allow_username_matching"):
        C16Configuration(
            cutoff_at=datetime.fromisoformat("2026-06-30T23:59:59-04:00"),
            timezone="America/Santo_Domingo",
            maximum_source_age_days=7,
            enabled_values=("enabled",),
            disabled_values=("disabled",),
            enabled_match_keys=(LinkKey.USERNAME,),
            key_priority=(LinkKey.USERNAME,),
            allow_username_matching=False,
        )


def test_cutoff_requires_timezone() -> None:
    """A naive cutoff would make temporal conclusions ambiguous."""
    with pytest.raises(ValidationError, match="timezone"):
        C16Configuration(
            cutoff_at=datetime.fromisoformat("2026-06-30T23:59:59"),
            timezone="America/Santo_Domingo",
            maximum_source_age_days=7,
            enabled_values=("enabled",),
            disabled_values=("disabled",),
        )
