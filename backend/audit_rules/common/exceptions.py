"""Domain exceptions raised by the audit-rule library."""


class AuditRuleError(Exception):
    """Base class for expected audit-rule failures."""


class ConfigurationError(AuditRuleError):
    """Raised when a rule configuration is internally inconsistent."""


class RuleExecutionError(AuditRuleError):
    """Raised when the analytical engine cannot execute a valid rule."""
