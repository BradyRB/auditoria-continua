"""Public API for C-16: terminated employees versus Active Directory."""

from audit_rules.c16_terminated_ad.contracts import C16Configuration, C16Sources, LinkKey
from audit_rules.c16_terminated_ad.runner import run_c16
from audit_rules.common.contracts import ExecutionContext, SourceBatch

__all__ = [
    "C16Configuration",
    "C16Sources",
    "ExecutionContext",
    "LinkKey",
    "SourceBatch",
    "run_c16",
]
