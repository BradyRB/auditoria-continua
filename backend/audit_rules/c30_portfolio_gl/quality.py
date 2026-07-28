"""Deterministic aggregation of C-30 quality observations."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from decimal import Decimal

from audit_rules.c30_portfolio_gl.results import C30DataQualityIssue


@dataclass(slots=True)
class _Accumulator:
    description: str
    recommended_review: str
    count: int = 0
    amount: Decimal | None = None
    references: set[str] = field(default_factory=set)


def mask_reference(value: str) -> str:
    """Return a stable, non-reversible short reference for quality output."""
    return f"ref:{hashlib.sha256(value.encode('utf-8')).hexdigest()[:12]}"


class C30QualityCollector:
    """Aggregate financial quality issues without exposing source rows."""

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
        """Add one or more observations to a stable aggregate."""
        key = (code, category, source)
        accumulator = self._issues.setdefault(
            key,
            _Accumulator(
                description=description,
                recommended_review=recommended_review,
            ),
        )
        accumulator.description = description
        accumulator.recommended_review = recommended_review
        accumulator.count += count
        if affected_amount is not None:
            accumulator.amount = (accumulator.amount or Decimal(0)) + affected_amount
        if record_reference and len(accumulator.references) < self._max_references:
            accumulator.references.add(mask_reference(record_reference))

    def has_blocking(self) -> bool:
        """Return whether a configured blocking code was observed."""
        return any(code in self._blocking_codes for code, _, _ in self._issues)

    def count_for(self, code: str) -> int:
        """Return the total affected records for one quality code."""
        return sum(
            issue.count for (issue_code, _, _), issue in self._issues.items() if issue_code == code
        )

    def issues(self) -> tuple[C30DataQualityIssue, ...]:
        """Build sorted immutable output models."""
        output: list[C30DataQualityIssue] = []
        for (code, category, source), item in sorted(self._issues.items()):
            blocking = code in self._blocking_codes
            output.append(
                C30DataQualityIssue(
                    code=code,
                    category=category,
                    source=source,
                    level="blocking" if blocking else "warning",
                    description=item.description,
                    affected_count=item.count,
                    affected_amount=item.amount,
                    masked_record_references=tuple(sorted(item.references)),
                    blocking=blocking,
                    recommended_review=item.recommended_review,
                )
            )
        return tuple(output)
