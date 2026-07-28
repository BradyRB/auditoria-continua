-- Shared set-based reconciliation substrate for C-31 and C-32.
-- Rule-specific classification and source names remain in each module rule.sql.

CREATE OR REPLACE MACRO normalized_code(value) AS
    upper(nullif(trim(value), ''));

CREATE OR REPLACE MACRO canonical_amount(value, decimal_sep, thousands_sep) AS
    replace(
        CASE
            WHEN thousands_sep IS NULL THEN
                CASE
                    WHEN trim(value) LIKE '(%)'
                        THEN '-' || substring(trim(value), 2, length(trim(value)) - 2)
                    ELSE trim(value)
                END
            ELSE replace(
                CASE
                    WHEN trim(value) LIKE '(%)'
                        THEN '-' || substring(trim(value), 2, length(trim(value)) - 2)
                    ELSE trim(value)
                END,
                thousands_sep,
                ''
            )
        END,
        decimal_sep,
        '.'
    );

CREATE OR REPLACE TEMP VIEW dimension_flags AS
SELECT
    count(*) FILTER (WHERE dimension_name = 'currency_code') > 0 AS currency,
    count(*) FILTER (WHERE dimension_name = 'branch_code') > 0 AS branch,
    count(*) FILTER (WHERE dimension_name = 'cost_center') > 0 AS cost_center,
    count(*) FILTER (WHERE dimension_name = 'product_code') > 0 AS product,
    count(*) FILTER (WHERE dimension_name = 'module_code') > 0 AS module,
    count(*) FILTER (WHERE dimension_name = 'source_type') > 0 AS source_type,
    count(*) FILTER (WHERE dimension_name = 'balance_type') > 0 AS balance_type,
    count(*) FILTER (WHERE dimension_name = 'business_unit') > 0 AS business_unit,
    count(*) FILTER (WHERE dimension_name = 'component_type') > 0 AS component
FROM reconciliation_dimensions;

CREATE OR REPLACE TEMP VIEW parsed_source_components AS
WITH prepared AS (
    SELECT
        raw.*,
        normalized_code(raw.source_account) AS source_account_normalized,
        normalized_code(raw.module_code) AS module_code_normalized,
        normalized_code(raw.product_code) AS product_code_normalized,
        normalized_code(raw.source_type) AS source_type_normalized,
        normalized_code(raw.balance_type) AS balance_type_normalized,
        normalized_code(raw.currency_code) AS currency_code_normalized,
        normalized_code(raw.branch_code) AS branch_code_normalized,
        normalized_code(raw.cost_center) AS cost_center_normalized,
        normalized_code(raw.business_unit) AS business_unit_normalized,
        normalized_code(raw.component_type) AS component_type_normalized,
        normalized_code(raw.account_status) AS account_status_normalized,
        TRY_CAST(nullif(trim(raw.as_of_date), '') AS DATE) AS as_of_date_normalized,
        currency.expected_sign,
        currency.currency_code IS NOT NULL AS currency_rule_found,
        canonical_amount(
            raw.raw_amount,
            currency.decimal_separator,
            currency.thousands_separator
        ) AS canonical_value,
        cfg.decimal_precision,
        cfg.decimal_scale,
        cfg.source_multiplier
    FROM raw_source_components AS raw
    CROSS JOIN run_config AS cfg
    LEFT JOIN currency_rules AS currency
        ON currency.currency_code = normalized_code(raw.currency_code)
),
validated AS (
    SELECT
        *,
        raw_amount IS NULL OR trim(raw_amount) = '' AS amount_missing,
        raw_amount_type = 'float' AS amount_is_float,
        regexp_full_match(canonical_value, '^[+-]?[0-9]+([.][0-9]+)?$')
            AS amount_syntax_valid,
        CASE
            WHEN strpos(canonical_value, '.') > 0
                THEN length(split_part(canonical_value, '.', 2))
            ELSE 0
        END AS amount_scale,
        length(
            regexp_replace(
                replace(replace(canonical_value, '-', ''), '+', ''),
                '[.]',
                '',
                'g'
            )
        ) AS amount_precision
    FROM prepared
)
SELECT
    *,
    CASE
        WHEN amount_missing OR amount_is_float OR NOT currency_rule_found
            OR NOT amount_syntax_valid OR amount_scale > decimal_scale
            OR amount_precision > decimal_precision
            THEN NULL
        ELSE TRY_CAST(canonical_value AS DECIMAL(38,12)) * source_multiplier
    END AS parsed_amount,
    NOT amount_missing
        AND NOT amount_is_float
        AND currency_rule_found
        AND amount_syntax_valid
        AND amount_scale <= decimal_scale
        AND amount_precision <= decimal_precision
        AND TRY_CAST(canonical_value AS DECIMAL(38,12)) IS NOT NULL
        AS component_valid
FROM validated;

CREATE OR REPLACE TEMP VIEW normalized_source AS
WITH aggregated AS (
    SELECT
        row_ref,
        min(source_record_reference) AS source_record_reference,
        min(nullif(trim(record_id), '')) AS record_id,
        min(source_account_normalized) AS source_account,
        min(source_account_type) AS source_account_type,
        min(module_code_normalized) AS module_code,
        min(product_code_normalized) AS product_code,
        min(source_type_normalized) AS source_type,
        min(balance_type_normalized) AS balance_type,
        min(currency_code_normalized) AS currency_code,
        min(branch_code_normalized) AS branch_code,
        min(cost_center_normalized) AS cost_center,
        min(business_unit_normalized) AS business_unit,
        min(component_type_normalized) AS component_type,
        min(account_status_normalized) AS account_status,
        min(as_of_date_normalized) AS as_of_date,
        min(source_system) AS source_system,
        count(*) AS component_count,
        bool_and(component_valid) AS amount_valid,
        bool_or(amount_missing) AS amount_missing,
        bool_or(amount_is_float) AS amount_is_float,
        bool_or(amount_scale > decimal_scale) AS excessive_scale,
        bool_or(amount_precision > decimal_precision) AS excessive_precision,
        sum(parsed_amount) FILTER (WHERE component_valid)::DECIMAL(38,12) AS amount,
        max(expected_sign) AS expected_sign
    FROM parsed_source_components
    GROUP BY row_ref
),
ranked AS (
    SELECT
        *,
        count(*) OVER (
            PARTITION BY coalesce(record_id, source_record_reference)
        ) AS duplicate_count,
        row_number() OVER (
            PARTITION BY coalesce(record_id, source_record_reference)
            ORDER BY row_ref
        ) AS duplicate_rank
    FROM aggregated
),
scoped AS (
    SELECT
        ranked.*,
        (
            NOT EXISTS (SELECT 1 FROM included_products)
            OR EXISTS (
                SELECT 1 FROM included_products
                WHERE value = ranked.product_code
            )
        ) AND NOT EXISTS (
            SELECT 1 FROM excluded_products
            WHERE value = ranked.product_code
        ) AS product_in_scope,
        (
            NOT EXISTS (SELECT 1 FROM included_statuses)
            OR EXISTS (
                SELECT 1 FROM included_statuses
                WHERE value = ranked.account_status
            )
        ) AND NOT EXISTS (
            SELECT 1 FROM excluded_statuses
            WHERE value = ranked.account_status
        ) AS status_in_scope,
        (
            NOT EXISTS (SELECT 1 FROM included_modules)
            OR EXISTS (
                SELECT 1 FROM included_modules
                WHERE value = ranked.module_code
            )
        ) AND NOT EXISTS (
            SELECT 1 FROM excluded_modules
            WHERE value = ranked.module_code
        ) AS module_in_scope,
        (
            NOT EXISTS (SELECT 1 FROM included_balance_types)
            OR EXISTS (
                SELECT 1 FROM included_balance_types
                WHERE value = ranked.balance_type
            )
        ) AS balance_type_in_scope,
        CASE
            WHEN expected_sign = 'nonnegative' AND amount < 0 THEN TRUE
            WHEN expected_sign = 'nonpositive' AND amount > 0 THEN TRUE
            ELSE FALSE
        END AS unexpected_sign
    FROM ranked
)
SELECT
    scoped.*,
    scoped.component_count = cfg.selected_component_count
        AND scoped.amount_valid
        AND scoped.currency_code IS NOT NULL
        AND scoped.as_of_date = cfg.cutoff_date
        AND scoped.duplicate_rank = 1
        AND scoped.product_in_scope
        AND scoped.status_in_scope
        AND scoped.module_in_scope
        AND scoped.balance_type_in_scope
        AND (
            NOT flags.currency OR scoped.currency_code IS NOT NULL
        )
        AND (NOT flags.branch OR scoped.branch_code IS NOT NULL)
        AND (NOT flags.cost_center OR scoped.cost_center IS NOT NULL)
        AND (NOT flags.product OR scoped.product_code IS NOT NULL)
        AND (NOT flags.module OR scoped.module_code IS NOT NULL)
        AND (NOT flags.source_type OR scoped.source_type IS NOT NULL)
        AND (NOT flags.balance_type OR scoped.balance_type IS NOT NULL)
        AND (NOT flags.business_unit OR scoped.business_unit IS NOT NULL)
        AND (NOT flags.component OR scoped.component_type IS NOT NULL)
        AND (cfg.include_zero_balances OR scoped.amount <> 0)
        AS record_valid
FROM scoped
CROSS JOIN run_config AS cfg
CROSS JOIN dimension_flags AS flags;

CREATE OR REPLACE TEMP VIEW normalized_accounting AS
WITH prepared AS (
    SELECT
        raw.*,
        normalized_code(raw.accounting_account) AS accounting_account_normalized,
        normalized_code(raw.module_code) AS module_code_normalized,
        normalized_code(raw.product_code) AS product_code_normalized,
        normalized_code(raw.source_type) AS source_type_normalized,
        normalized_code(raw.balance_type) AS balance_type_normalized,
        normalized_code(raw.currency_code) AS currency_code_normalized,
        normalized_code(raw.branch_code) AS branch_code_normalized,
        normalized_code(raw.cost_center) AS cost_center_normalized,
        normalized_code(raw.business_unit) AS business_unit_normalized,
        normalized_code(raw.component_type) AS component_type_normalized,
        TRY_CAST(nullif(trim(raw.as_of_date), '') AS DATE) AS as_of_date_normalized,
        currency.expected_sign,
        currency.currency_code IS NOT NULL AS currency_rule_found,
        canonical_amount(
            raw.raw_amount,
            currency.decimal_separator,
            currency.thousands_separator
        ) AS canonical_value,
        cfg.*
    FROM raw_accounting AS raw
    CROSS JOIN run_config AS cfg
    LEFT JOIN currency_rules AS currency
        ON currency.currency_code = normalized_code(raw.currency_code)
),
validated AS (
    SELECT
        *,
        raw_amount IS NULL OR trim(raw_amount) = '' AS amount_missing,
        raw_amount_type = 'float' AS amount_is_float,
        regexp_full_match(canonical_value, '^[+-]?[0-9]+([.][0-9]+)?$')
            AS amount_syntax_valid,
        CASE
            WHEN strpos(canonical_value, '.') > 0
                THEN length(split_part(canonical_value, '.', 2))
            ELSE 0
        END AS amount_scale,
        length(
            regexp_replace(
                replace(replace(canonical_value, '-', ''), '+', ''),
                '[.]',
                '',
                'g'
            )
        ) AS amount_precision
    FROM prepared
),
parsed AS (
    SELECT
        *,
        CASE
            WHEN amount_missing OR amount_is_float OR NOT currency_rule_found
                OR NOT amount_syntax_valid OR amount_scale > decimal_scale
                OR amount_precision > decimal_precision
                THEN NULL
            ELSE TRY_CAST(canonical_value AS DECIMAL(38,12)) * accounting_multiplier
        END AS amount
    FROM validated
),
ranked AS (
    SELECT
        row_ref,
        source_record_reference,
        nullif(trim(record_id), '') AS record_id,
        accounting_account_normalized AS accounting_account,
        accounting_account_type,
        module_code_normalized AS module_code,
        product_code_normalized AS product_code,
        source_type_normalized AS source_type,
        balance_type_normalized AS balance_type,
        currency_code_normalized AS currency_code,
        branch_code_normalized AS branch_code,
        cost_center_normalized AS cost_center,
        business_unit_normalized AS business_unit,
        component_type_normalized AS component_type,
        as_of_date_normalized AS as_of_date,
        source_system,
        amount,
        amount_missing,
        amount_is_float,
        amount_scale > decimal_scale AS excessive_scale,
        amount_precision > decimal_precision AS excessive_precision,
        currency_rule_found,
        expected_sign,
        count(*) OVER (
            PARTITION BY coalesce(nullif(trim(record_id), ''), source_record_reference)
        ) AS duplicate_count,
        row_number() OVER (
            PARTITION BY coalesce(nullif(trim(record_id), ''), source_record_reference)
            ORDER BY row_ref
        ) AS duplicate_rank
    FROM parsed
)
SELECT
    ranked.*,
    CASE
        WHEN expected_sign = 'nonnegative' AND amount < 0 THEN TRUE
        WHEN expected_sign = 'nonpositive' AND amount > 0 THEN TRUE
        ELSE FALSE
    END AS unexpected_sign,
    accounting_account IS NOT NULL
        AND accounting_account_type = 'str'
        AND amount IS NOT NULL
        AND currency_rule_found
        AND as_of_date = cfg.cutoff_date
        AND duplicate_rank = 1
        AND (NOT flags.currency OR currency_code IS NOT NULL)
        AND (NOT flags.branch OR branch_code IS NOT NULL)
        AND (NOT flags.cost_center OR ranked.cost_center IS NOT NULL)
        AND (NOT flags.product OR product_code IS NOT NULL)
        AND (NOT flags.module OR module_code IS NOT NULL)
        AND (NOT flags.source_type OR ranked.source_type IS NOT NULL)
        AND (NOT flags.balance_type OR ranked.balance_type IS NOT NULL)
        AND (NOT flags.business_unit OR ranked.business_unit IS NOT NULL)
        AND (NOT flags.component OR component_type IS NOT NULL)
        AND (cfg.include_zero_balances OR amount <> 0)
        AS record_valid
FROM ranked
CROSS JOIN run_config AS cfg
CROSS JOIN dimension_flags AS flags;

CREATE OR REPLACE TEMP VIEW normalized_mapping AS
WITH normalized AS (
    SELECT
        row_ref,
        source_record_reference,
        nullif(trim(mapping_id), '') AS mapping_id,
        normalized_code(source_account) AS source_account,
        source_account_type,
        normalized_code(module_code) AS module_code,
        normalized_code(product_code) AS product_code,
        normalized_code(source_type) AS source_type,
        normalized_code(balance_type) AS balance_type,
        normalized_code(currency_code) AS currency_code,
        normalized_code(branch_code) AS branch_code,
        normalized_code(cost_center) AS cost_center,
        normalized_code(business_unit) AS business_unit,
        normalized_code(component_type) AS component_type,
        normalized_code(target_accounting_account) AS target_accounting_account,
        target_account_type,
        coalesce(TRY_CAST(nullif(trim(sign_multiplier), '') AS DECIMAL(38,12)), 1)
            AS sign_multiplier,
        nullif(trim(sign_multiplier), '') IS NOT NULL
            AND TRY_CAST(nullif(trim(sign_multiplier), '') AS DECIMAL(38,12)) IS NULL
            AS invalid_sign_multiplier_format,
        TRY_CAST(nullif(trim(effective_from), '') AS DATE) AS effective_from,
        TRY_CAST(nullif(trim(effective_to), '') AS DATE) AS effective_to,
        nullif(trim(effective_from), '') IS NOT NULL
            AND TRY_CAST(nullif(trim(effective_from), '') AS DATE) IS NULL
            AS invalid_effective_from,
        nullif(trim(effective_to), '') IS NOT NULL
            AND TRY_CAST(nullif(trim(effective_to), '') AS DATE) IS NULL
            AS invalid_effective_to,
        CASE
            WHEN lower(trim(enabled)) IN ('true', '1', 'yes', 'y', 'si', 'sí') THEN TRUE
            WHEN lower(trim(enabled)) IN ('false', '0', 'no', 'n') THEN FALSE
            ELSE NULL
        END AS enabled,
        TRY_CAST(nullif(trim(priority), '') AS INTEGER) AS priority,
        nullif(trim(priority), '') IS NOT NULL
            AND TRY_CAST(nullif(trim(priority), '') AS INTEGER) IS NULL
            AS invalid_priority,
        nullif(trim(mapping_version), '') AS mapping_version,
        source_system
    FROM raw_mapping
),
flags AS (
    SELECT
        normalized.*,
        NOT EXISTS (
            SELECT 1 FROM allowed_sign_multipliers AS allowed
            WHERE allowed.value = normalized.sign_multiplier
        ) AS sign_multiplier_not_allowed,
        (
            source_account IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM mapping_precedence WHERE dimension_name = 'source_account'
            )
        ) OR (
            module_code IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM mapping_precedence WHERE dimension_name = 'module_code'
            )
        ) OR (
            product_code IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM mapping_precedence WHERE dimension_name = 'product_code'
            )
        ) OR (
            source_type IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM mapping_precedence WHERE dimension_name = 'source_type'
            )
        ) OR (
            balance_type IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM mapping_precedence WHERE dimension_name = 'balance_type'
            )
        ) OR (
            currency_code IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM mapping_precedence WHERE dimension_name = 'currency_code'
            )
        ) OR (
            branch_code IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM mapping_precedence WHERE dimension_name = 'branch_code'
            )
        ) OR (
            cost_center IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM mapping_precedence WHERE dimension_name = 'cost_center'
            )
        ) OR (
            business_unit IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM mapping_precedence WHERE dimension_name = 'business_unit'
            )
        ) OR (
            component_type IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM mapping_precedence WHERE dimension_name = 'component_type'
            )
        ) AS uses_unconfigured_dimension
    FROM normalized
)
SELECT
    flags.*,
    count(*) OVER (
        PARTITION BY source_account, module_code, product_code, source_type,
            balance_type, currency_code, branch_code, cost_center, business_unit,
            component_type, target_accounting_account, effective_from, effective_to,
            priority, sign_multiplier
    ) AS duplicate_rule_count,
    mapping_id IS NOT NULL
        AND mapping_version IS NOT NULL
        AND target_accounting_account IS NOT NULL
        AND target_account_type = 'str'
        AND (source_account IS NULL OR source_account_type = 'str')
        AND enabled
        AND NOT invalid_sign_multiplier_format
        AND NOT sign_multiplier_not_allowed
        AND NOT invalid_effective_from
        AND NOT invalid_effective_to
        AND NOT invalid_priority
        AND (effective_from IS NULL OR effective_from <= cfg.cutoff_date)
        AND (effective_to IS NULL OR effective_to >= cfg.cutoff_date)
        AND (effective_from IS NULL OR effective_to IS NULL OR effective_to >= effective_from)
        AND NOT uses_unconfigured_dimension
        AS mapping_valid
FROM flags
CROSS JOIN run_config AS cfg;

CREATE OR REPLACE TEMP VIEW valid_source AS
SELECT * FROM normalized_source WHERE record_valid;

CREATE OR REPLACE TEMP VIEW valid_accounting AS
SELECT * FROM normalized_accounting WHERE record_valid;

CREATE OR REPLACE TEMP VIEW valid_mapping AS
SELECT * FROM normalized_mapping WHERE mapping_valid;

CREATE OR REPLACE TEMP VIEW mapping_candidates AS
WITH candidates AS (
    SELECT
        source.*,
        mapping.mapping_id,
        mapping.mapping_version,
        mapping.target_accounting_account,
        mapping.sign_multiplier,
        mapping.priority,
        mapping.source_record_reference AS mapping_source_reference,
        coalesce(mapping.priority, 2147483647) AS priority_sort,
        (
            (mapping.source_account IS NOT NULL)::INTEGER
            + (mapping.module_code IS NOT NULL)::INTEGER
            + (mapping.product_code IS NOT NULL)::INTEGER
            + (mapping.source_type IS NOT NULL)::INTEGER
            + (mapping.balance_type IS NOT NULL)::INTEGER
            + (mapping.currency_code IS NOT NULL)::INTEGER
            + (mapping.branch_code IS NOT NULL)::INTEGER
            + (mapping.cost_center IS NOT NULL)::INTEGER
            + (mapping.business_unit IS NOT NULL)::INTEGER
            + (mapping.component_type IS NOT NULL)::INTEGER
        ) AS specificity,
        coalesce((
            SELECT sum(1000 - precedence_rank)
            FROM mapping_precedence AS precedence
            WHERE
                (precedence.dimension_name = 'source_account'
                    AND mapping.source_account IS NOT NULL)
                OR (precedence.dimension_name = 'module_code'
                    AND mapping.module_code IS NOT NULL)
                OR (precedence.dimension_name = 'product_code'
                    AND mapping.product_code IS NOT NULL)
                OR (precedence.dimension_name = 'source_type'
                    AND mapping.source_type IS NOT NULL)
                OR (precedence.dimension_name = 'balance_type'
                    AND mapping.balance_type IS NOT NULL)
                OR (precedence.dimension_name = 'currency_code'
                    AND mapping.currency_code IS NOT NULL)
                OR (precedence.dimension_name = 'branch_code'
                    AND mapping.branch_code IS NOT NULL)
                OR (precedence.dimension_name = 'cost_center'
                    AND mapping.cost_center IS NOT NULL)
                OR (precedence.dimension_name = 'business_unit'
                    AND mapping.business_unit IS NOT NULL)
                OR (precedence.dimension_name = 'component_type'
                    AND mapping.component_type IS NOT NULL)
        ), 0) AS precedence_score
    FROM valid_source AS source
    INNER JOIN valid_mapping AS mapping
        ON (mapping.source_account IS NULL OR mapping.source_account = source.source_account)
        AND (mapping.module_code IS NULL OR mapping.module_code = source.module_code)
        AND (mapping.product_code IS NULL OR mapping.product_code = source.product_code)
        AND (mapping.source_type IS NULL OR mapping.source_type = source.source_type)
        AND (mapping.balance_type IS NULL OR mapping.balance_type = source.balance_type)
        AND (mapping.currency_code IS NULL OR mapping.currency_code = source.currency_code)
        AND (mapping.branch_code IS NULL OR mapping.branch_code = source.branch_code)
        AND (mapping.cost_center IS NULL OR mapping.cost_center = source.cost_center)
        AND (mapping.business_unit IS NULL OR mapping.business_unit = source.business_unit)
        AND (mapping.component_type IS NULL OR mapping.component_type = source.component_type)
),
ranked AS (
    SELECT
        *,
        dense_rank() OVER (
            PARTITION BY row_ref
            ORDER BY priority_sort, specificity DESC, precedence_score DESC
        ) AS candidate_rank
    FROM candidates
)
SELECT * FROM ranked;

CREATE OR REPLACE TEMP VIEW mapping_resolution AS
WITH top_candidates AS (
    SELECT * FROM mapping_candidates WHERE candidate_rank = 1
),
resolution AS (
    SELECT
        row_ref,
        count(*) AS top_candidate_count,
        count(DISTINCT target_accounting_account) AS target_account_count,
        count(DISTINCT sign_multiplier) AS sign_multiplier_count,
        max(target_accounting_account) AS target_accounting_account,
        max(sign_multiplier) AS sign_multiplier,
        string_agg(
            mapping_id || '@' || mapping_version,
            '|' ORDER BY mapping_id, mapping_version
        ) AS mapping_reference
    FROM top_candidates
    GROUP BY row_ref
)
SELECT
    source.*,
    coalesce(resolution.top_candidate_count, 0) AS top_candidate_count,
    coalesce(resolution.target_account_count, 0) AS target_account_count,
    coalesce(resolution.sign_multiplier_count, 0) AS sign_multiplier_count,
    CASE
        WHEN resolution.target_account_count = 1
            AND resolution.sign_multiplier_count = 1
            THEN resolution.target_accounting_account
    END AS target_accounting_account,
    CASE
        WHEN resolution.target_account_count = 1
            AND resolution.sign_multiplier_count = 1
            THEN resolution.sign_multiplier
    END AS mapping_sign_multiplier,
    resolution.mapping_reference,
    CASE
        WHEN resolution.row_ref IS NULL THEN 'UNMAPPED'
        WHEN resolution.target_account_count > 1 OR resolution.sign_multiplier_count > 1
            THEN 'AMBIGUOUS'
        ELSE 'MAPPED'
    END AS mapping_status
FROM valid_source AS source
LEFT JOIN resolution ON resolution.row_ref = source.row_ref;

CREATE OR REPLACE TEMP VIEW mapped_source_groups AS
SELECT
    target_accounting_account AS accounting_account,
    CASE WHEN flags.currency THEN source.currency_code END AS currency_code,
    CASE WHEN flags.branch THEN source.branch_code END AS branch_code,
    CASE WHEN flags.cost_center THEN source.cost_center END AS cost_center,
    CASE WHEN flags.product THEN source.product_code END AS product_code,
    CASE WHEN flags.module THEN source.module_code END AS module_code,
    CASE WHEN flags.source_type THEN source.source_type END AS source_type,
    CASE WHEN flags.balance_type THEN source.balance_type END AS balance_type,
    CASE WHEN flags.business_unit THEN source.business_unit END AS business_unit,
    CASE WHEN flags.component THEN source.component_type END AS component_type,
    sum(source.amount * source.mapping_sign_multiplier)::DECIMAL(38,12)
        AS source_balance,
    count(*) AS source_record_count,
    string_agg(source_record_reference, '|' ORDER BY source_record_reference)
        AS source_references,
    string_agg(mapping_reference, '|' ORDER BY mapping_reference) AS mapping_references,
    string_agg(DISTINCT source_system, '|' ORDER BY source_system) AS source_systems
FROM mapping_resolution AS source
CROSS JOIN dimension_flags AS flags
WHERE mapping_status = 'MAPPED'
GROUP BY ALL;

CREATE OR REPLACE TEMP VIEW scoped_accounting AS
SELECT accounting.*
FROM valid_accounting AS accounting
WHERE EXISTS (
    SELECT 1 FROM valid_mapping AS mapping
    WHERE mapping.target_accounting_account = accounting.accounting_account
);

CREATE OR REPLACE TEMP VIEW accounting_groups AS
SELECT
    accounting_account,
    CASE WHEN flags.currency THEN accounting.currency_code END AS currency_code,
    CASE WHEN flags.branch THEN accounting.branch_code END AS branch_code,
    CASE WHEN flags.cost_center THEN accounting.cost_center END AS cost_center,
    CASE WHEN flags.product THEN accounting.product_code END AS product_code,
    CASE WHEN flags.module THEN accounting.module_code END AS module_code,
    CASE WHEN flags.source_type THEN accounting.source_type END AS source_type,
    CASE WHEN flags.balance_type THEN accounting.balance_type END AS balance_type,
    CASE WHEN flags.business_unit THEN accounting.business_unit END AS business_unit,
    CASE WHEN flags.component THEN accounting.component_type END AS component_type,
    sum(accounting.amount)::DECIMAL(38,12) AS accounting_balance,
    count(*) AS accounting_record_count,
    string_agg(source_record_reference, '|' ORDER BY source_record_reference)
        AS accounting_references,
    string_agg(DISTINCT source_system, '|' ORDER BY source_system)
        AS accounting_source_systems
FROM scoped_accounting AS accounting
CROSS JOIN dimension_flags AS flags
GROUP BY ALL;

CREATE OR REPLACE TEMP VIEW joined_reconciliation_groups AS
SELECT
    coalesce(source.accounting_account, accounting.accounting_account)
        AS accounting_account,
    coalesce(source.currency_code, accounting.currency_code) AS currency_code,
    coalesce(source.branch_code, accounting.branch_code) AS branch_code,
    coalesce(source.cost_center, accounting.cost_center) AS cost_center,
    coalesce(source.product_code, accounting.product_code) AS product_code,
    coalesce(source.module_code, accounting.module_code) AS module_code,
    coalesce(source.source_type, accounting.source_type) AS source_type,
    coalesce(source.balance_type, accounting.balance_type) AS balance_type,
    coalesce(source.business_unit, accounting.business_unit) AS business_unit,
    coalesce(source.component_type, accounting.component_type) AS component_type,
    source.source_balance,
    accounting.accounting_balance,
    source.source_record_count,
    accounting.accounting_record_count,
    source.source_references,
    accounting.accounting_references,
    source.mapping_references,
    source.source_systems,
    accounting.accounting_source_systems,
    source.accounting_account IS NOT NULL AS has_source,
    accounting.accounting_account IS NOT NULL AS has_accounting
FROM mapped_source_groups AS source
FULL OUTER JOIN accounting_groups AS accounting
    ON source.accounting_account = accounting.accounting_account
    AND source.currency_code IS NOT DISTINCT FROM accounting.currency_code
    AND source.branch_code IS NOT DISTINCT FROM accounting.branch_code
    AND source.cost_center IS NOT DISTINCT FROM accounting.cost_center
    AND source.product_code IS NOT DISTINCT FROM accounting.product_code
    AND source.module_code IS NOT DISTINCT FROM accounting.module_code
    AND source.source_type IS NOT DISTINCT FROM accounting.source_type
    AND source.balance_type IS NOT DISTINCT FROM accounting.balance_type
    AND source.business_unit IS NOT DISTINCT FROM accounting.business_unit
    AND source.component_type IS NOT DISTINCT FROM accounting.component_type;

CREATE OR REPLACE TEMP VIEW tolerance_candidates AS
WITH candidates AS (
    SELECT
        groups.*,
        tolerance.rule_id,
        tolerance.absolute_tolerance,
        tolerance.relative_tolerance,
        tolerance.tolerance_mode,
        tolerance.priority,
        (
            (tolerance.accounting_account IS NOT NULL)::INTEGER
            + (tolerance.currency_code IS NOT NULL)::INTEGER
            + (tolerance.product_code IS NOT NULL)::INTEGER
            + (tolerance.module_code IS NOT NULL)::INTEGER
            + (tolerance.balance_type IS NOT NULL)::INTEGER
            + (tolerance.branch_code IS NOT NULL)::INTEGER
            + (tolerance.cost_center IS NOT NULL)::INTEGER
            + (tolerance.business_unit IS NOT NULL)::INTEGER
        ) AS specificity
    FROM joined_reconciliation_groups AS groups
    INNER JOIN tolerance_rules AS tolerance
        ON (tolerance.accounting_account IS NULL
            OR tolerance.accounting_account = groups.accounting_account)
        AND (tolerance.currency_code IS NULL
            OR tolerance.currency_code = groups.currency_code)
        AND (tolerance.product_code IS NULL
            OR tolerance.product_code = groups.product_code)
        AND (tolerance.module_code IS NULL
            OR tolerance.module_code = groups.module_code)
        AND (tolerance.balance_type IS NULL
            OR tolerance.balance_type = groups.balance_type)
        AND (tolerance.branch_code IS NULL
            OR tolerance.branch_code = groups.branch_code)
        AND (tolerance.cost_center IS NULL
            OR tolerance.cost_center = groups.cost_center)
        AND (tolerance.business_unit IS NULL
            OR tolerance.business_unit = groups.business_unit)
),
ranked AS (
    SELECT
        *,
        row_number() OVER (
            PARTITION BY accounting_account, currency_code, branch_code, cost_center,
                product_code, module_code, source_type, balance_type, business_unit,
                component_type
            ORDER BY priority, specificity DESC, rule_id
        ) AS tolerance_rank
    FROM candidates
)
SELECT * FROM ranked;

CREATE OR REPLACE TEMP VIEW base_reconciliation_groups AS
WITH selected AS (
    SELECT * FROM tolerance_candidates WHERE tolerance_rank = 1
),
differences AS (
    SELECT
        *,
        (
            coalesce(source_balance, 0::DECIMAL(38,12))
            - coalesce(accounting_balance, 0::DECIMAL(38,12))
        )::DECIMAL(38,12) AS difference_amount,
        CASE
            WHEN accounting_balance IS NULL OR accounting_balance = 0 THEN NULL
            ELSE (
                abs(
                    coalesce(source_balance, 0::DECIMAL(38,12))
                    - accounting_balance
                ) / abs(accounting_balance)
            )::DECIMAL(38,12)
        END AS difference_ratio
    FROM selected
)
SELECT
    *,
    (difference_ratio * 100)::DECIMAL(38,12) AS difference_percentage
FROM differences;

CREATE OR REPLACE TEMP VIEW base_quality_issues AS
SELECT
    'INVALID_AMOUNT' AS code, 'amount' AS category, 'source' AS source,
    'El importe fuente no es un DECIMAL válido con la precisión y escala configuradas.'
        AS description,
    count(*)::BIGINT AS affected_count,
    NULL::DECIMAL(38,12) AS affected_amount,
    min(source_record_reference) AS example_reference,
    'Corregir el importe o su regla de moneda.' AS recommended_review
FROM normalized_source
WHERE NOT amount_valid AND NOT amount_missing
HAVING count(*) > 0
UNION ALL
SELECT
    'NULL_AMOUNT', 'amount', 'source',
    'Falta un componente requerido del saldo fuente.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Completar los componentes del importe conciliable.'
FROM normalized_source WHERE amount_missing HAVING count(*) > 0
UNION ALL
SELECT
    'FLOAT_AMOUNT_NOT_ALLOWED', 'amount', 'source',
    'Un importe fue suministrado como float y se rechazó.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Suministrar el importe como texto, entero o Decimal.'
FROM normalized_source WHERE amount_is_float HAVING count(*) > 0
UNION ALL
SELECT
    'EXCESSIVE_DECIMAL_SCALE', 'amount', 'source',
    'Un importe excede la escala configurada y no fue redondeado.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Corregir la escala o aprobar una configuración distinta.'
FROM normalized_source WHERE excessive_scale HAVING count(*) > 0
UNION ALL
SELECT
    'EXCESSIVE_DECIMAL_PRECISION', 'amount', 'source',
    'Un importe excede la precisión configurada.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Corregir la precisión del dato.'
FROM normalized_source WHERE excessive_precision HAVING count(*) > 0
UNION ALL
SELECT
    'CUTOFF_MISMATCH', 'temporal', 'source',
    'La fecha del saldo fuente difiere del corte.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Obtener un extracto homogéneo al corte.'
FROM normalized_source, run_config AS cfg
WHERE as_of_date IS NULL OR as_of_date <> cfg.cutoff_date
HAVING count(*) > 0
UNION ALL
SELECT
    'DUPLICATE_RECORD', 'duplicate', 'source',
    'Existen identificadores o referencias duplicadas.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Confirmar unicidad y retirar duplicados.'
FROM normalized_source WHERE duplicate_rank > 1 HAVING count(*) > 0
UNION ALL
SELECT
    'UNEXPECTED_SIGN', 'sign', 'source',
    'El saldo contradice la expectativa de signo configurada.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Confirmar la convención y naturaleza del saldo.'
FROM normalized_source WHERE unexpected_sign HAVING count(*) > 0
UNION ALL
SELECT
    'SOURCE_RECORD_OUT_OF_SCOPE', 'scope', 'source',
    'Un registro fue excluido por producto, estado, módulo o tipo de saldo.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Confirmar la población configurada.'
FROM normalized_source
WHERE NOT product_in_scope OR NOT status_in_scope
    OR NOT module_in_scope OR NOT balance_type_in_scope
HAVING count(*) > 0
UNION ALL
SELECT
    'INVALID_AMOUNT', 'amount', 'accounting',
    'El saldo contable no es un DECIMAL válido.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Corregir el importe o su regla de moneda.'
FROM normalized_accounting WHERE amount IS NULL AND NOT amount_missing
HAVING count(*) > 0
UNION ALL
SELECT
    'NULL_AMOUNT', 'amount', 'accounting',
    'Falta el saldo contable requerido.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Completar el saldo final.'
FROM normalized_accounting WHERE amount_missing HAVING count(*) > 0
UNION ALL
SELECT
    'FLOAT_AMOUNT_NOT_ALLOWED', 'amount', 'accounting',
    'Un saldo contable fue suministrado como float y se rechazó.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Suministrar el importe como texto, entero o Decimal.'
FROM normalized_accounting WHERE amount_is_float HAVING count(*) > 0
UNION ALL
SELECT
    'EMPTY_ACCOUNT', 'account', 'accounting',
    'Existe un saldo contable sin cuenta válida.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Completar la cuenta como texto.'
FROM normalized_accounting
WHERE accounting_account IS NULL OR accounting_account_type <> 'str'
HAVING count(*) > 0
UNION ALL
SELECT
    'CUTOFF_MISMATCH', 'temporal', 'accounting',
    'La fecha del saldo contable difiere del corte.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Obtener un extracto homogéneo al corte.'
FROM normalized_accounting, run_config AS cfg
WHERE as_of_date IS NULL OR as_of_date <> cfg.cutoff_date
HAVING count(*) > 0
UNION ALL
SELECT
    'DUPLICATE_RECORD', 'duplicate', 'accounting',
    'Existen identificadores o referencias contables duplicadas.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Confirmar unicidad y retirar duplicados.'
FROM normalized_accounting WHERE duplicate_rank > 1 HAVING count(*) > 0
UNION ALL
SELECT
    'INVALID_MAPPING', 'mapping', 'mapping',
    'Una regla de mapeo es inválida, inactiva o está fuera de vigencia.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Corregir o reemplazar la regla vigente.'
FROM normalized_mapping WHERE mapping_valid IS NOT TRUE HAVING count(*) > 0
UNION ALL
SELECT
    'INVALID_SIGN_MULTIPLIER', 'mapping', 'mapping',
    'El multiplicador de signo es inválido o no está permitido.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Usar únicamente multiplicadores aprobados.'
FROM normalized_mapping
WHERE invalid_sign_multiplier_format OR sign_multiplier_not_allowed
HAVING count(*) > 0
UNION ALL
SELECT
    'DUPLICATE_MAPPING_RULE', 'mapping', 'mapping',
    'Existen reglas de mapeo duplicadas.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Depurar la versión aprobada del mapa.'
FROM normalized_mapping WHERE duplicate_rule_count > 1 HAVING count(*) > 0
UNION ALL
SELECT
    'OVERLAPPING_MAPPING_RULE', 'mapping', 'mapping',
    'Más de una regla obtuvo la misma precedencia para un registro.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Revisar solapamientos y prioridades.'
FROM mapping_resolution WHERE top_candidate_count > 1 HAVING count(*) > 0
UNION ALL
SELECT
    'AMBIGUOUS_MAPPING', 'mapping', 'source',
    'Las reglas empatadas conducen a cuentas o signos diferentes.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Resolver la ambigüedad; no se seleccionó una regla arbitraria.'
FROM mapping_resolution WHERE mapping_status = 'AMBIGUOUS' HAVING count(*) > 0
UNION ALL
SELECT
    'UNMAPPED_SOURCE_RECORDS', 'mapping', 'source',
    'Registros válidos no encontraron una regla vigente.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Completar el mapa aprobado.'
FROM mapping_resolution WHERE mapping_status = 'UNMAPPED' HAVING count(*) > 0
UNION ALL
SELECT
    'ACCOUNTING_ACCOUNT_OUT_OF_SCOPE', 'scope', 'accounting',
    'La cuenta contable no aparece como destino en el mapa vigente.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Confirmar el alcance y el mapa.'
FROM valid_accounting AS accounting
WHERE NOT EXISTS (
    SELECT 1 FROM valid_mapping AS mapping
    WHERE mapping.target_accounting_account = accounting.accounting_account
)
HAVING count(*) > 0
UNION ALL
SELECT
    'RECEIVED_ACCEPTED_TOTAL_DIFFERENCE', 'control_total', 'source',
    'El total recibido convertible difiere del total aceptado.',
    count(*) FILTER (WHERE record_valid IS NOT TRUE)::BIGINT,
    coalesce(
        sum(amount) FILTER (WHERE amount IS NOT NULL AND record_valid IS NOT TRUE),
        0
    )::DECIMAL(38,12),
    min(source_record_reference) FILTER (WHERE record_valid IS NOT TRUE),
    'Explicar cada exclusión antes de concluir.'
FROM normalized_source
HAVING count(*) FILTER (WHERE record_valid IS NOT TRUE) > 0;
