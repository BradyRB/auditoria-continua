"""Normalization primitives stay explicit and conservative."""

from __future__ import annotations

import pytest

from audit_rules.common.normalization import (
    normalize_identifier,
    normalize_text,
    normalize_username,
)


def test_identifiers_preserve_leading_zeroes_and_remove_separators() -> None:
    """Text identifiers retain zeroes while approved separators are removed."""
    assert normalize_identifier(" 001-002_03 ", national=True) == "00100203"
    assert normalize_identifier(" EMP-001 ") == "emp001"


def test_floating_point_identifier_is_rejected() -> None:
    """A float cannot be treated as an auditable identity value."""
    with pytest.raises(ValueError, match="floating-point"):
        normalize_identifier(1001.0)


def test_text_and_username_normalization_is_unicode_aware() -> None:
    """Outer spaces and case vary without enabling fuzzy name matching."""
    assert normalize_text("  ÁREA FINANCIERA ") == "área financiera"
    assert normalize_username(" DOMAIN\\User.Name ") == "domain\\user.name"
