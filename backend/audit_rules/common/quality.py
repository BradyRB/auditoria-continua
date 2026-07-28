"""Deterministic aggregation of data-quality issues."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from audit_rules.common.results import DataQualityIssue, QualityLevel


@dataclass(slots=True)
class _IssueAccumulator:
    description: str
    count: int = 0
    references: set[str] = field(default_factory=set)


class QualityCollector:
    """Collect and aggregate quality observations without logging record data."""

    def __init__(self, blocking_codes: frozenset[str], max_references: int = 20) -> None:
        self._blocking_codes = blocking_codes
        self._max_references = max_references
        self._issues: dict[tuple[str, str, str], _IssueAccumulator] = defaultdict(
            lambda: _IssueAccumulator(description="")
        )

    def add(
        self,
        *,
        code: str,
        category: str,
        description: str,
        source: str,
        record_reference: str | None = None,
        count: int = 1,
    ) -> None:
        """Add one or more observations to an aggregate issue."""
        key = (code, category, source)
        accumulator = self._issues[key]
        accumulator.description = description
        accumulator.count += count
        if record_reference and len(accumulator.references) < self._max_references:
            accumulator.references.add(record_reference)

    def has_blocking(self) -> bool:
        """Return whether a configured blocking code was observed."""
        return any(code in self._blocking_codes for code, _, _ in self._issues)

    def issues(self) -> tuple[DataQualityIssue, ...]:
        """Build stable, sorted output models."""
        output: list[DataQualityIssue] = []
        for (code, category, source), accumulated in sorted(self._issues.items()):
            level = QualityLevel.BLOCKING if code in self._blocking_codes else QualityLevel.WARNING
            output.append(
                DataQualityIssue(
                    code=code,
                    category=category,
                    description=accumulated.description,
                    source=source,
                    affected_count=accumulated.count,
                    record_references=tuple(sorted(accumulated.references)),
                    level=level,
                )
            )
        return tuple(output)
