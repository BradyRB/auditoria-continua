from app.audit_engine.base import BaseAuditTest
from app.audit_engine.tests.c16 import TerminatedEmployeesAgainstActiveDirectoryTest
from app.audit_engine.tests.c30 import LoanAuxiliaryAgainstLedgerTest

_REGISTRY: dict[str, BaseAuditTest] = {
    "C-16": TerminatedEmployeesAgainstActiveDirectoryTest(),
    "C-30": LoanAuxiliaryAgainstLedgerTest(),
}


def get_audit_test(code: str) -> BaseAuditTest | None:
    return _REGISTRY.get(code)
