"""Small, explicit and deterministic normalization primitives."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_DATE_ONLY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_IDENTIFIER_SEPARATORS = re.compile(r"[\s._-]+")
_NATIONAL_ID_SEPARATORS = re.compile(r"[^0-9A-Za-z]+")


@dataclass(frozen=True, slots=True)
class NormalizedTimestamp:
    """Timestamp normalized to UTC with its source precision."""

    value: datetime
    calendar_date: date
    precision: Literal["date", "datetime"]


def normalize_text(value: object) -> str | None:
    """Normalize Unicode, trim whitespace and case-fold non-empty text."""
    if value is None:
        return None
    text = unicodedata.normalize("NFKC", str(value)).strip()
    if not text:
        return None
    return text.casefold()


def normalize_identifier(value: object, *, national: bool = False) -> str | None:
    """Normalize an identifier while rejecting floating-point inputs."""
    if value is None:
        return None
    if isinstance(value, (float, Decimal)):
        raise ValueError("floating-point identifiers are not accepted")
    text = normalize_text(value)
    if text is None:
        return None
    if national:
        normalized = _NATIONAL_ID_SEPARATORS.sub("", text)
    else:
        normalized = _IDENTIFIER_SEPARATORS.sub("", text)
    return normalized or None


def normalize_username(value: object) -> str | None:
    """Normalize username case and outer whitespace without changing domains."""
    return normalize_text(value)


def normalize_timestamp(
    value: object,
    *,
    timezone_name: str,
    allow_date_only: bool = True,
) -> NormalizedTimestamp | None:
    """Parse ISO-compatible dates/timestamps and normalize them to UTC."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        timezone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"unknown timezone: {timezone_name}") from exc

    precision: Literal["date", "datetime"]
    parsed: datetime
    if isinstance(value, datetime):
        parsed = value
        precision = "datetime"
    elif isinstance(value, date):
        parsed = datetime.combine(value, datetime.min.time())
        precision = "date"
    elif isinstance(value, str):
        text = value.strip()
        if allow_date_only and _DATE_ONLY.fullmatch(text):
            parsed = datetime.combine(date.fromisoformat(text), datetime.min.time())
            precision = "date"
        else:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
            precision = "datetime"
    else:
        raise ValueError(f"unsupported date/time value type: {type(value).__name__}")

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone)
    localized = parsed.astimezone(timezone)
    return NormalizedTimestamp(
        value=localized.astimezone(UTC),
        calendar_date=localized.date(),
        precision=precision,
    )


def mask_value(value: str | None, *, visible_tail: int = 4) -> str | None:
    """Mask a sensitive scalar while retaining a short reconciliation suffix."""
    if value is None:
        return None
    if len(value) <= visible_tail:
        return "*" * len(value)
    return f"{'*' * max(3, len(value) - visible_tail)}{value[-visible_tail:]}"
