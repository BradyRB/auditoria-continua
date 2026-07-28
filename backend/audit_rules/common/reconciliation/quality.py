"""Reusable deterministic quality aggregation."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from decimal import Decimal

from audit_rules.common.reconciliation.results import FinancialQualityIssue


@dataclass(slots=True)
class _Accumulator:
    description: str
    recommended_review: str
    count: int = 0
    amount: Decimal | None = None
    references: set[str] = field(default_factory=set)


def mask_reference(value: str) -> str:
    """Build a stable, non-reversible reference."""
    return f"ref:{hashlib.sha256(value.encode('utf-8')).hexdigest()[:12]}"


class FinancialQualityCollector:
    """Aggregate quality observations and apply configured blocking semantics."""

    def __init__(self, blocking_codes: frozenset[str], max_references: int) -> None:
        self._blocking_codes = blocking_codes
        self._max_references = max_references
        self._issues: dict[tuple[str, str, str], _Accumulator] = {}

    def add(
        self,
        *,
        code: str,
        category: str,
        source: str,
        description: str,
        recommended_review: str,
        count: int = 1,
        affected_amount: Decimal | None = None,
        record_reference: str | None = None,
    ) -> None:
        """Add a deterministic aggregate observation."""
        key = (code, category, source)
        item = self._issues.setdefault(
            key,
            _Accumulator(description=description, recommended_review=recommended_review),
        )
        item.description = description
        item.recommended_review = recommended_review
        item.count += count
        if affected_amount is not None:
            item.amount = (item.amount or Decimal(0)) + affected_amount
        if record_reference and len(item.references) < self._max_references:
            item.references.add(mask_reference(record_reference))

    def has_blocking(self) -> bool:
        """Return whether at least one observed code is configured as blocking."""
        return any(code in self._blocking_codes for code, _, _ in self._issues)

    def count_for(self, code: str) -> int:
        """Count affected records for one issue code."""
        return sum(
            item.count for (issue_code, _, _), item in self._issues.items() if issue_code == code
        )

    def issues(self) -> tuple[FinancialQualityIssue, ...]:
        """Create stable Pydantic output."""
        return tuple(
            FinancialQualityIssue(
                code=code,
                category=category,
                source=source,
                level="blocking" if code in self._blocking_codes else "warning",
                description=item.description,
                affected_count=item.count,
                affected_amount=item.amount,
                masked_record_references=tuple(sorted(item.references)),
                blocking=code in self._blocking_codes,
                recommended_review=item.recommended_review,
            )
            for (code, category, source), item in sorted(self._issues.items())
        )
