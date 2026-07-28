from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import Field, field_validator

from app.core.constants import PERIODICITY_OPTIONS
from app.schemas.base import APIModel


class TestConfigurationWrite(APIModel):
    """Payload del paso 2 y del paso 4 del wizard.

    Se acepta parcial para que el wizard pueda guardar avance por paso sin
    obligar al usuario a completar toda la prueba de una sola vez.
    """

    test_code: str
    objective: str | None = None
    scope: str | None = None
    exception_criteria: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    periodicity: str = "on_demand"
    next_run_on: date | None = None
    confirmed_ready: bool = False

    @field_validator("periodicity")
    @classmethod
    def _validate_periodicity(cls, value: str) -> str:
        if value not in PERIODICITY_OPTIONS:
            raise ValueError(f"Periodicity must be one of: {', '.join(PERIODICITY_OPTIONS)}.")
        return value

    @field_validator("objective", "scope", "exception_criteria")
    @classmethod
    def _strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class TestConfigurationRead(APIModel):
    id: str
    project_id: str
    test_code: str
    objective: str | None
    scope: str | None
    exception_criteria: str | None
    parameters: dict[str, Any]
    periodicity: str
    next_run_on: date | None
    status: str
    confirmed_ready: bool
    created_at: datetime
    updated_at: datetime | None


class ReadinessCheck(APIModel):
    """Verificación individual mostrada en los pasos 4 y 5."""

    key: str
    label: str
    passed: bool
    blocking: bool
    detail: str


class TestReadinessRead(APIModel):
    project_id: str
    test_code: str
    is_ready: bool
    checks: list[ReadinessCheck]
    missing_fields: list[str] = Field(default_factory=list)
    blocking_reasons: list[str] = Field(default_factory=list)
