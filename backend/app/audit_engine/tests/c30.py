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


class LoanAuxiliaryAgainstLedgerTest(BaseAuditTest):
    code = "C-30"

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
        auxiliary = next(
            source for source in sources.values() if source.source_type == "loan_auxiliary"
        )
        ledger = next(
            source for source in sources.values() if source.source_type == "general_ledger"
        )

        tolerance_amount = float(context.parameters.get("tolerance_amount", 0))
        tolerance_percentage = float(context.parameters.get("tolerance_percentage", 0))

        auxiliary_account_code = auxiliary.field_map["account_code"].source_column
        auxiliary_period = auxiliary.field_map["period"].source_column
        auxiliary_balance = auxiliary.field_map["auxiliary_balance"].source_column
        ledger_account_code = ledger.field_map["account_code"].source_column
        ledger_period = ledger.field_map["period"].source_column
        ledger_balance = ledger.field_map["ledger_balance"].source_column

        sql = f"""
        WITH auxiliary AS (
            SELECT
                CAST("{auxiliary_account_code}" AS VARCHAR) AS account_code,
                CAST("{auxiliary_period}" AS VARCHAR) AS period,
                CAST("{auxiliary_balance}" AS DOUBLE) AS auxiliary_balance
            FROM read_parquet('{auxiliary.normalized_path.as_posix()}')
        ),
        ledger AS (
            SELECT
                CAST("{ledger_account_code}" AS VARCHAR) AS account_code,
                CAST("{ledger_period}" AS VARCHAR) AS period,
                CAST("{ledger_balance}" AS DOUBLE) AS ledger_balance
            FROM read_parquet('{ledger.normalized_path.as_posix()}')
        )
        SELECT
            COALESCE(auxiliary.account_code, ledger.account_code) AS account_code,
            COALESCE(auxiliary.period, ledger.period) AS period,
            auxiliary.auxiliary_balance,
            ledger.ledger_balance,
            ABS(
                COALESCE(auxiliary.auxiliary_balance, 0)
                - COALESCE(ledger.ledger_balance, 0)
            ) AS difference_amount,
            CASE
                WHEN GREATEST(
                    ABS(COALESCE(auxiliary.auxiliary_balance, 0)),
                    ABS(COALESCE(ledger.ledger_balance, 0)),
                    1
                ) = 0 THEN 0
                ELSE
                    ABS(
                        COALESCE(auxiliary.auxiliary_balance, 0)
                        - COALESCE(ledger.ledger_balance, 0)
                    )
                    / GREATEST(
                        ABS(COALESCE(auxiliary.auxiliary_balance, 0)),
                        ABS(COALESCE(ledger.ledger_balance, 0)),
                        1
                    )
                    * 100
            END AS difference_percentage
        FROM auxiliary
        FULL OUTER JOIN ledger
            ON auxiliary.account_code = ledger.account_code
            AND auxiliary.period = ledger.period
        WHERE
            ABS(
                COALESCE(auxiliary.auxiliary_balance, 0)
                - COALESCE(ledger.ledger_balance, 0)
            ) > {tolerance_amount}
            OR (
                CASE
                    WHEN GREATEST(
                        ABS(COALESCE(auxiliary.auxiliary_balance, 0)),
                        ABS(COALESCE(ledger.ledger_balance, 0)),
                        1
                    ) = 0 THEN 0
                    ELSE
                        ABS(
                            COALESCE(auxiliary.auxiliary_balance, 0)
                            - COALESCE(ledger.ledger_balance, 0)
                        )
                        / GREATEST(
                            ABS(COALESCE(auxiliary.auxiliary_balance, 0)),
                            ABS(COALESCE(ledger.ledger_balance, 0)),
                            1
                        )
                        * 100
                END
            ) > {tolerance_percentage}
        """
        analyzed_count_sql = f"""
        SELECT COUNT(*) FROM read_parquet('{auxiliary.normalized_path.as_posix()}')
        """
        return ExecutionArtifacts(
            sql=sql.strip(),
            analyzed_count_sql=analyzed_count_sql.strip(),
            source_file_ids=[auxiliary.file_id, ledger.file_id],
        )

    def build_findings(
        self, rows: list[dict[str, object]], artifacts: ExecutionArtifacts
    ) -> list[FindingDraft]:
        findings: list[FindingDraft] = []
        for row in rows:
            findings.append(
                FindingDraft(
                    record_key=f"{row['account_code']}::{row['period']}",
                    title="Diferencia entre auxiliar de cartera y mayor contable",
                    reason=(
                        "Se detectó una diferencia por encima de la tolerancia configurada "
                        "entre el auxiliar de cartera y el mayor."
                    ),
                    observed_value=str(row["difference_amount"]),
                    expected_value="Diferencia dentro de la tolerancia configurada",
                    severity="medium",
                    confidence="high",
                    source_file_ids=artifacts.source_file_ids,
                    evidence={
                        "account_code": row["account_code"],
                        "period": row["period"],
                        "auxiliary_balance": row["auxiliary_balance"],
                        "ledger_balance": row["ledger_balance"],
                        "difference_amount": row["difference_amount"],
                        "difference_percentage": row["difference_percentage"],
                        "executed_sql": artifacts.sql,
                    },
                )
            )
        return findings
