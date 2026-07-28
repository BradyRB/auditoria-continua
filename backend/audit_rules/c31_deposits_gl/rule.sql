-- C-31 · Auxiliar de captaciones × mayor.
-- The shared substrate prepares DECIMAL balances, deterministic mapping,
-- anti-joins and scoped tolerances. This file owns C-31 classifications.

CREATE OR REPLACE TEMP VIEW reconciliation_groups AS
SELECT
    base.*,
    CASE
        WHEN NOT has_source THEN 'GL_BALANCE_WITHOUT_DEPOSIT_SUBLEDGER'
        WHEN NOT has_accounting THEN 'DEPOSIT_SUBLEDGER_WITHOUT_GL_BALANCE'
        WHEN tolerance_mode = 'absolute_only'
            AND abs(difference_amount) <= absolute_tolerance
            THEN 'RECONCILED'
        WHEN tolerance_mode = 'either'
            AND (
                abs(difference_amount) <= absolute_tolerance
                OR (
                    difference_ratio IS NOT NULL
                    AND difference_ratio <= relative_tolerance
                )
            )
            THEN 'RECONCILED'
        WHEN tolerance_mode = 'both'
            AND abs(difference_amount) <= absolute_tolerance
            AND (
                relative_tolerance IS NULL
                OR (
                    difference_ratio IS NOT NULL
                    AND difference_ratio <= relative_tolerance
                )
            )
            THEN 'RECONCILED'
        ELSE 'DIFFERENCE_ABOVE_TOLERANCE'
    END AS classification
FROM base_reconciliation_groups AS base
ORDER BY
    accounting_account, currency_code, branch_code, cost_center,
    product_code, source_type, component_type;

CREATE OR REPLACE TEMP VIEW rule_quality_issues AS
SELECT
    CASE
        WHEN code = 'UNMAPPED_SOURCE_RECORDS' THEN 'UNMAPPED_DEPOSIT_RECORDS'
        WHEN code = 'AMBIGUOUS_MAPPING' THEN 'AMBIGUOUS_DEPOSIT_MAPPING'
        ELSE code
    END AS code,
    category,
    CASE
        WHEN source = 'source' THEN 'deposit_subledger'
        WHEN source = 'accounting' THEN 'general_ledger_deposit_balances'
        WHEN source = 'mapping' THEN 'deposit_account_mapping'
        ELSE source
    END AS source,
    description,
    affected_count,
    affected_amount,
    example_reference,
    recommended_review
FROM base_quality_issues;
