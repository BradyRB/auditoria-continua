from app.audit_engine.base import BaseAuditTest
from app.audit_engine.library_adapter import RULE_SPECS, LibraryBackedAuditTest
from app.audit_engine.tests.c16 import TerminatedEmployeesAgainstActiveDirectoryTest
from app.audit_engine.tests.c30 import LoanAuxiliaryAgainstLedgerTest

_REGISTRY: dict[str, BaseAuditTest] = {
    "C-16": TerminatedEmployeesAgainstActiveDirectoryTest(),
    "C-30": LoanAuxiliaryAgainstLedgerTest(),
    "C-31": LibraryBackedAuditTest(RULE_SPECS["C-31"]),
    "C-32": LibraryBackedAuditTest(RULE_SPECS["C-32"]),
}


def get_audit_test(code: str) -> BaseAuditTest | None:
    return _REGISTRY.get(code)
