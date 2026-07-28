"""Backend-neutral input contracts shared by audit rules."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SourceBatch(BaseModel):
    """A source extract and its batch-level lineage metadata.

    The application layer supplies records already read from files or another
    transport. This library deliberately does not decide how files are stored.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    records: tuple[dict[str, Any], ...]
    source_as_of: datetime | date | str | None
    extracted_at: datetime | date | str | None = None
    source_system: str = Field(min_length=1)
    source_timezone: str = "UTC"
    schema_version: str = Field(default="1.0", min_length=1)


class ExecutionContext(BaseModel):
    """Caller-supplied execution metadata.

    Times are injected instead of read from the system clock so repeated calls
    with the same context remain byte-for-byte serializable.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    execution_id: str = Field(min_length=1)
    started_at: datetime
    completed_at: datetime
    actor: str | None = None

    @model_validator(mode="after")
    def validate_time_order(self) -> ExecutionContext:
        """Require a coherent caller-provided execution interval."""
        if self.started_at.tzinfo is None or self.completed_at.tzinfo is None:
            raise ValueError("execution timestamps must include a timezone")
        if self.completed_at < self.started_at:
            raise ValueError("completed_at must be equal to or later than started_at")
        return self
