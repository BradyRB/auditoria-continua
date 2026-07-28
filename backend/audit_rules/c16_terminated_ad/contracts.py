"""Input and configuration contracts for C-16."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, model_validator

from audit_rules.common.contracts import SourceBatch
from audit_rules.common.normalization import normalize_text


class LinkKey(StrEnum):
    """Approved deterministic linkage keys."""

    EMPLOYEE_ID = "employee_id"
    NATIONAL_ID = "national_id"
    USERNAME = "username"


class C16Sources(BaseModel):
    """All source batches accepted by C-16."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rrhh_desvinculados: SourceBatch
    ad_accounts_snapshot: SourceBatch
    ad_authentication_events: SourceBatch | None = None

    @model_validator(mode="after")
    def validate_source_names(self) -> C16Sources:
        """Prevent accidental source swaps at the integration boundary."""
        expected = {
            "rrhh_desvinculados": self.rrhh_desvinculados.name,
            "ad_accounts_snapshot": self.ad_accounts_snapshot.name,
        }
        for canonical, supplied in expected.items():
            if supplied != canonical:
                raise ValueError(f"expected source name {canonical!r}, received {supplied!r}")
        events = self.ad_authentication_events
        if events is not None and events.name != "ad_authentication_events":
            raise ValueError(
                f"expected source name 'ad_authentication_events', received {events.name!r}"
            )
        return self


class C16Configuration(BaseModel):
    """Externally supplied parameters that may vary by audit or entity."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    cutoff_at: datetime
    timezone: str
    maximum_source_age_days: int = Field(ge=0)
    enabled_values: tuple[str, ...]
    disabled_values: tuple[str, ...]
    enabled_match_keys: tuple[LinkKey, ...] = (
        LinkKey.EMPLOYEE_ID,
        LinkKey.NATIONAL_ID,
    )
    key_priority: tuple[LinkKey, ...] = (
        LinkKey.EMPLOYEE_ID,
        LinkKey.NATIONAL_ID,
    )
    allow_username_matching: bool = False
    grace_period_days: int = Field(default=0, ge=0)
    grace_period_approved: bool = False
    blocking_quality_codes: tuple[str, ...] = (
        "EMPTY_REQUIRED_SOURCE",
        "MISSING_REQUIRED_COLUMN",
        "MISSING_SOURCE_AS_OF",
        "SOURCE_AFTER_CUTOFF",
        "STALE_SOURCE",
    )
    evidence_allowed_fields: tuple[str, ...] = (
        "employee_id",
        "national_id",
        "username",
        "account_enabled",
        "account_status",
        "last_logon_at",
        "last_logon_source",
        "post_termination_event_count",
        "last_post_termination_event_at",
    )
    evidence_mask_fields: tuple[str, ...] = ("national_id", "source_ip")
    severity_suggestions: dict[str, str] = {
        "ENABLED_AFTER_TERMINATION": "unclassified",
        "ACTIVITY_AFTER_TERMINATION": "unclassified",
    }
    max_quality_references: int = Field(default=20, ge=0, le=100)

    @model_validator(mode="after")
    def validate_configuration(self) -> C16Configuration:
        """Validate matching, time and state vocabularies before execution."""
        if self.cutoff_at.tzinfo is None:
            raise ValueError("cutoff_at must include a timezone")
        try:
            ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"unknown timezone: {self.timezone}") from exc

        enabled_keys = tuple(dict.fromkeys(self.enabled_match_keys))
        priority = tuple(dict.fromkeys(self.key_priority))
        if enabled_keys != self.enabled_match_keys:
            raise ValueError("enabled_match_keys cannot contain duplicates")
        if priority != self.key_priority:
            raise ValueError("key_priority cannot contain duplicates")
        if set(priority) != set(enabled_keys):
            raise ValueError("key_priority must contain each enabled_match_key exactly once")
        if LinkKey.USERNAME in enabled_keys and not self.allow_username_matching:
            raise ValueError("username matching requires allow_username_matching=true")

        normalized_enabled = tuple(normalize_text(value) for value in self.enabled_values)
        normalized_disabled = tuple(normalize_text(value) for value in self.disabled_values)
        if any(value is None for value in (*normalized_enabled, *normalized_disabled)):
            raise ValueError("account-state values cannot be empty")
        enabled_states = {value for value in normalized_enabled if value is not None}
        disabled_states = {value for value in normalized_disabled if value is not None}
        overlap = enabled_states & disabled_states
        if overlap:
            raise ValueError(f"enabled and disabled state values overlap: {sorted(overlap)}")
        return self

    def priority_for(self, key: LinkKey) -> int:
        """Return a stable one-based priority for a configured key."""
        return self.key_priority.index(key) + 1
