-- C-32 · Core × sistema contable.
-- The shared substrate owns normalization/cardinality; this resource owns
-- the vocabulary and financial classification of C-32.

CREATE OR REPLACE TEMP VIEW reconciliation_groups AS
SELECT
    base.*,
    CASE
        WHEN NOT has_source THEN 'ACCOUNTING_BALANCE_WITHOUT_CORE'
        WHEN NOT has_accounting THEN 'CORE_BALANCE_WITHOUT_ACCOUNTING'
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
    product_code, module_code, balance_type, business_unit, component_type;

CREATE OR REPLACE TEMP VIEW rule_quality_issues AS
SELECT
    CASE
        WHEN code = 'UNMAPPED_SOURCE_RECORDS' THEN 'UNMAPPED_CORE_BALANCE'
        WHEN code = 'AMBIGUOUS_MAPPING' THEN 'AMBIGUOUS_CORE_MAPPING'
        WHEN code IN ('DUPLICATE_MAPPING_RULE', 'OVERLAPPING_MAPPING_RULE')
            THEN 'DUPLICATE_OR_OVERLAPPING_MAPPING'
        ELSE code
    END AS code,
    category,
    CASE
        WHEN source = 'source' THEN 'core_balances'
        WHEN source = 'accounting' THEN 'accounting_system_balances'
        WHEN source = 'mapping' THEN 'core_accounting_mapping'
        ELSE source
    END AS source,
    description,
    affected_count,
    affected_amount,
    example_reference,
    recommended_review
FROM base_quality_issues;
