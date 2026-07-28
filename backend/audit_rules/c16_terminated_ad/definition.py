"""Functional metadata for audit rule C-16."""

TEST_CODE = "C-16"
TEST_NAME = "Desvinculados × Active Directory (AD)"  # noqa: RUF001
TEST_DESCRIPTION = (
    "Cruza empleados desvinculados contra cuentas de Active Directory para "
    "identificar accesos residuales habilitados."
)
TEST_OBJECTIVE = (
    "Identificar accesos residuales que representan riesgo de acceso no autorizado "
    "después de la salida del empleado."
)
IMPLEMENTATION_VERSION = "0.1.0"

RULE_ENABLED = "C16.ENABLED_AFTER_TERMINATION"
RULE_ACTIVITY = "C16.ACTIVITY_AFTER_TERMINATION"
