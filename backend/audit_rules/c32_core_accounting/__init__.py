"""Public surface for C-32."""

from audit_rules.c32_core_accounting.contracts import (
    C32Configuration,
    C32Sources,
    CoreAmountDefinition,
    CoreAmountField,
    CoreMappingDimension,
    CoreReconciliationDimension,
    UnmappedRecordTreatment,
)
from audit_rules.c32_core_accounting.results import (
    C32AuditTestResult,
    C32ReconciliationSummary,
)
from audit_rules.c32_core_accounting.runner import run_c32

__all__ = [
    "C32AuditTestResult",
    "C32Configuration",
    "C32ReconciliationSummary",
    "C32Sources",
    "CoreAmountDefinition",
    "CoreAmountField",
    "CoreMappingDimension",
    "CoreReconciliationDimension",
    "UnmappedRecordTreatment",
    "run_c32",
]
