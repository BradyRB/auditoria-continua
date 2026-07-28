"""Public surface for C-31."""

from audit_rules.c31_deposits_gl.contracts import (
    C31Configuration,
    C31Sources,
    ComponentTreatment,
    DepositAmountDefinition,
    DepositAmountField,
    DepositMappingDimension,
    DepositReconciliationDimension,
    DormantAccountTreatment,
)
from audit_rules.c31_deposits_gl.results import (
    C31AuditTestResult,
    C31ReconciliationSummary,
)
from audit_rules.c31_deposits_gl.runner import run_c31

__all__ = [
    "C31AuditTestResult",
    "C31Configuration",
    "C31ReconciliationSummary",
    "C31Sources",
    "ComponentTreatment",
    "DepositAmountDefinition",
    "DepositAmountField",
    "DepositMappingDimension",
    "DepositReconciliationDimension",
    "DormantAccountTreatment",
    "run_c31",
]
