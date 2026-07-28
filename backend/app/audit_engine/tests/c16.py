from __future__ import annotations

import duckdb

from app.audit_engine.base import BaseAuditTest
from app.audit_engine.library_adapter import (
    RULE_SPECS,
    execute_library_rule,
    has_rule_configuration,
)
from app.audit_engine.models import (
    AuditTestRun,
    ExecutionArtifacts,
    FindingDraft,
    TestExecutionContext,
)


class TerminatedEmployeesAgainstActiveDirectoryTest(BaseAuditTest):
    code = "C-16"

    def execute(
        self,
        connection: duckdb.DuckDBPyConnection,
        context: TestExecutionContext,
    ) -> AuditTestRun:
        if has_rule_configuration(context):
            return execute_library_rule(connection, context, RULE_SPECS[self.code])
        return super().execute(connection, context)

    def build_sql(self, context: TestExecutionContext) -> ExecutionArtifacts:
        sources = self.resolve_sources(context)
        terminated = next(
            source for source in sources.values() if source.source_type == "terminated_employees"
        )
        active_directory = next(
            source for source in sources.values() if source.source_type == "active_directory"
        )

        terminated_employee_identifier = terminated.field_map["employee_identifier"].source_column
        terminated_date = terminated.field_map["termination_date"].source_column
        ad_username = active_directory.field_map["ad_username"].source_column
        ad_employee_identifier = active_directory.field_map["ad_employee_identifier"].source_column
        ad_enabled = active_directory.field_map["ad_enabled"].source_column
        ad_last_login = active_directory.field_map["ad_last_login"].source_column

        sql = f"""
        WITH terminated AS (
            SELECT
                CAST("{terminated_employee_identifier}" AS VARCHAR) AS employee_identifier,
                TRY_CAST("{terminated_date}" AS DATE) AS termination_date
            FROM read_parquet('{terminated.normalized_path.as_posix()}')
        ),
        active_directory AS (
            SELECT
                CAST("{ad_username}" AS VARCHAR) AS ad_username,
                CAST("{ad_employee_identifier}" AS VARCHAR) AS employee_identifier,
                CAST("{ad_enabled}" AS BOOLEAN) AS ad_enabled,
                TRY_CAST("{ad_last_login}" AS TIMESTAMP) AS ad_last_login
            FROM read_parquet('{active_directory.normalized_path.as_posix()}')
        )
        SELECT
            terminated.employee_identifier,
            terminated.termination_date,
            active_directory.ad_username,
            active_directory.ad_enabled,
            active_directory.ad_last_login,
            DATE_DIFF('day', terminated.termination_date, CURRENT_DATE) AS days_since_termination
        FROM terminated
        INNER JOIN active_directory
            ON terminated.employee_identifier = active_directory.employee_identifier
        WHERE COALESCE(active_directory.ad_enabled, FALSE) = TRUE
        """
        analyzed_count_sql = f"""
        SELECT COUNT(*)
        FROM read_parquet('{terminated.normalized_path.as_posix()}')
        """
        return ExecutionArtifacts(
            sql=sql.strip(),
            analyzed_count_sql=analyzed_count_sql.strip(),
            source_file_ids=[terminated.file_id, active_directory.file_id],
        )

    def build_findings(
        self, rows: list[dict[str, object]], artifacts: ExecutionArtifacts
    ) -> list[FindingDraft]:
        findings: list[FindingDraft] = []
        for row in rows:
            findings.append(
                FindingDraft(
                    record_key=f"{row['employee_identifier']}::{row['ad_username']}",
                    title="Cuenta de Active Directory habilitada para empleado desvinculado",
                    reason=(
                        "Se detectó una cuenta de Active Directory habilitada asociada a una "
                        "persona desvinculada."
                    ),
                    observed_value=str(row["ad_username"]),
                    expected_value="Cuenta deshabilitada después de la desvinculación",
                    severity="high",
                    confidence="high",
                    source_file_ids=artifacts.source_file_ids,
                    evidence={
                        "employee_identifier": row["employee_identifier"],
                        "termination_date": str(row["termination_date"]),
                        "ad_username": row["ad_username"],
                        "ad_enabled": row["ad_enabled"],
                        "ad_last_login": str(row["ad_last_login"]),
                        "days_since_termination": row["days_since_termination"],
                        "executed_sql": artifacts.sql,
                    },
                )
            )
        return findings
