-- C-30 · Auxiliar de cartera × mayor
-- All values arrive through parameterized raw/config tables created by runner.py.
-- Financial arithmetic uses DECIMAL(38,12); configured precision/scale are
-- validated before TRY_CAST so DuckDB never rounds an accepted value silently.

CREATE OR REPLACE TEMP VIEW configured_dimension_flags AS
SELECT
    count(*) FILTER (WHERE dimension_name = 'currency_code') > 0 AS use_currency,
    count(*) FILTER (WHERE dimension_name = 'branch_code') > 0 AS use_branch,
    count(*) FILTER (WHERE dimension_name = 'cost_center') > 0 AS use_cost_center,
    count(*) FILTER (WHERE dimension_name = 'product_code') > 0 AS use_product,
    count(*) FILTER (WHERE dimension_name = 'portfolio_type') > 0 AS use_portfolio,
    count(*) FILTER (WHERE dimension_name = 'component_type') > 0 AS use_component
FROM reconciliation_dimensions;

CREATE OR REPLACE TEMP VIEW subledger_components AS
SELECT *, 'principal_balance' AS component_name,
       principal_balance AS raw_amount, principal_balance_type AS raw_amount_type
FROM raw_subledger
UNION ALL
SELECT *, 'accrued_interest_balance', accrued_interest_balance,
       accrued_interest_balance_type
FROM raw_subledger
UNION ALL
SELECT *, 'other_balance', other_balance, other_balance_type
FROM raw_subledger
UNION ALL
SELECT *, 'total_book_balance', total_book_balance, total_book_balance_type
FROM raw_subledger;

CREATE OR REPLACE TEMP VIEW selected_subledger_components AS
WITH selected AS (
    SELECT
        raw.*,
        upper(nullif(trim(raw.currency_code), '')) AS normalized_currency,
        trim(raw.raw_amount) AS trimmed_amount,
        currency.decimal_separator,
        currency.thousands_separator,
        currency.expected_sign,
        currency.currency_code IS NOT NULL AS currency_rule_found,
        cfg.decimal_precision,
        cfg.decimal_scale,
        cfg.auxiliary_multiplier
    FROM subledger_components AS raw
    INNER JOIN auxiliary_amount_components AS components
        ON components.field_name = raw.component_name
    CROSS JOIN run_config AS cfg
    LEFT JOIN currency_rules AS currency
        ON currency.currency_code = upper(nullif(trim(raw.currency_code), ''))
),
signed AS (
    SELECT
        *,
        CASE
            WHEN trimmed_amount LIKE '(%)'
                THEN '-' || substring(trimmed_amount, 2, length(trimmed_amount) - 2)
            ELSE trimmed_amount
        END AS signed_amount
    FROM selected
),
separators_removed AS (
    SELECT
        *,
        CASE
            WHEN thousands_separator IS NULL THEN signed_amount
            ELSE replace(signed_amount, thousands_separator, '')
        END AS ungrouped_amount
    FROM signed
),
canonical AS (
    SELECT
        *,
        replace(ungrouped_amount, decimal_separator, '.') AS canonical_amount
    FROM separators_removed
),
validated AS (
    SELECT
        *,
        raw_amount IS NULL OR trimmed_amount = '' AS amount_missing,
        raw_amount_type IN ('float') AS amount_is_float,
        regexp_full_match(canonical_amount, '^[+-]?[0-9]+([.][0-9]+)?$')
            AS amount_syntax_valid,
        CASE
            WHEN strpos(canonical_amount, '.') > 0
                THEN length(split_part(canonical_amount, '.', 2))
            ELSE 0
        END AS amount_scale,
        length(
            regexp_replace(
                replace(replace(canonical_amount, '-', ''), '+', ''),
                '[.]',
                '',
                'g'
            )
        ) AS amount_precision
    FROM canonical
)
SELECT
    *,
    CASE
        WHEN amount_missing OR amount_is_float OR NOT currency_rule_found
            OR NOT amount_syntax_valid OR amount_scale > decimal_scale
            OR amount_precision > decimal_precision
            THEN NULL
        ELSE TRY_CAST(canonical_amount AS DECIMAL(38,12)) * auxiliary_multiplier
    END AS parsed_amount,
    NOT amount_missing
        AND NOT amount_is_float
        AND currency_rule_found
        AND amount_syntax_valid
        AND amount_scale <= decimal_scale
        AND amount_precision <= decimal_precision
        AND TRY_CAST(canonical_amount AS DECIMAL(38,12)) IS NOT NULL
        AS component_valid
FROM validated;

CREATE OR REPLACE TEMP VIEW normalized_subledger AS
WITH component_totals AS (
    SELECT
        row_ref,
        count(*) AS selected_component_count,
        bool_and(component_valid) AS all_components_valid,
        bool_or(amount_missing) AS has_missing_component,
        bool_or(amount_is_float) AS has_float_component,
        sum(parsed_amount) FILTER (WHERE component_valid) AS amount,
        max(expected_sign) AS expected_sign
    FROM selected_subledger_components
    GROUP BY row_ref
),
base AS (
    SELECT
        raw.row_ref,
        raw.source_record_reference,
        nullif(trim(raw.record_id), '') AS record_id,
        nullif(trim(raw.loan_id), '') AS loan_id,
        nullif(trim(raw.accounting_account), '') AS accounting_account_original,
        upper(nullif(trim(raw.accounting_account), '')) AS accounting_account,
        raw.accounting_account_type,
        upper(nullif(trim(raw.product_code), '')) AS product_code,
        upper(nullif(trim(raw.portfolio_type), '')) AS portfolio_type,
        upper(nullif(trim(raw.currency_code), '')) AS currency_code,
        upper(nullif(trim(raw.branch_code), '')) AS branch_code,
        upper(nullif(trim(raw.cost_center), '')) AS cost_center,
        upper(nullif(trim(raw.component_type), '')) AS component_type,
        upper(nullif(trim(raw.loan_status), '')) AS loan_status,
        TRY_CAST(nullif(trim(raw.as_of_date), '') AS DATE) AS as_of_date,
        raw.source_system,
        totals.selected_component_count,
        totals.all_components_valid,
        totals.has_missing_component,
        totals.has_float_component,
        totals.amount,
        totals.expected_sign,
        count(*) OVER (
            PARTITION BY coalesce(
                nullif(trim(raw.record_id), ''),
                raw.source_record_reference
            )
        ) AS duplicate_count,
        row_number() OVER (
            PARTITION BY coalesce(
                nullif(trim(raw.record_id), ''),
                raw.source_record_reference
            )
            ORDER BY raw.row_ref
        ) AS duplicate_rank
    FROM raw_subledger AS raw
    LEFT JOIN component_totals AS totals ON totals.row_ref = raw.row_ref
),
eligibility AS (
    SELECT
        base.*,
        currency.currency_code IS NOT NULL AS currency_valid,
        NOT EXISTS (
            SELECT 1 FROM excluded_statuses AS status
            WHERE status.status_value = base.loan_status
        )
        AND (
            NOT EXISTS (SELECT 1 FROM allowed_statuses)
            OR EXISTS (
                SELECT 1 FROM allowed_statuses AS status
                WHERE status.status_value = base.loan_status
            )
        ) AS status_in_scope,
        CASE
            WHEN base.expected_sign = 'nonnegative' AND base.amount < 0 THEN TRUE
            WHEN base.expected_sign = 'nonpositive' AND base.amount > 0 THEN TRUE
            ELSE FALSE
        END AS unexpected_sign
    FROM base
    LEFT JOIN currency_rules AS currency
        ON currency.currency_code = base.currency_code
)
SELECT
    eligibility.*,
    eligibility.selected_component_count
        = (SELECT count(*) FROM auxiliary_amount_components)
        AND eligibility.all_components_valid
        AND eligibility.currency_valid
        AND eligibility.as_of_date = cfg.cutoff_date
        AND eligibility.duplicate_rank = 1
        AND eligibility.status_in_scope
        AND (cfg.include_zero_balances OR eligibility.amount <> 0)
        AS record_valid
FROM eligibility
CROSS JOIN run_config AS cfg;

CREATE OR REPLACE TEMP VIEW normalized_ledger AS
WITH selected AS (
    SELECT
        raw.*,
        upper(nullif(trim(raw.currency_code), '')) AS normalized_currency,
        trim(raw.ending_balance) AS trimmed_amount,
        currency.decimal_separator,
        currency.thousands_separator,
        currency.expected_sign,
        currency.currency_code IS NOT NULL AS currency_rule_found,
        cfg.decimal_precision,
        cfg.decimal_scale,
        cfg.ledger_multiplier
    FROM raw_ledger AS raw
    CROSS JOIN run_config AS cfg
    LEFT JOIN currency_rules AS currency
        ON currency.currency_code = upper(nullif(trim(raw.currency_code), ''))
),
signed AS (
    SELECT
        *,
        CASE
            WHEN trimmed_amount LIKE '(%)'
                THEN '-' || substring(trimmed_amount, 2, length(trimmed_amount) - 2)
            ELSE trimmed_amount
        END AS signed_amount
    FROM selected
),
canonical AS (
    SELECT
        *,
        replace(
            CASE
                WHEN thousands_separator IS NULL THEN signed_amount
                ELSE replace(signed_amount, thousands_separator, '')
            END,
            decimal_separator,
            '.'
        ) AS canonical_amount
    FROM signed
),
parsed AS (
    SELECT
        *,
        ending_balance IS NULL OR trimmed_amount = '' AS amount_missing,
        ending_balance_type IN ('float') AS amount_is_float,
        regexp_full_match(canonical_amount, '^[+-]?[0-9]+([.][0-9]+)?$')
            AS amount_syntax_valid,
        CASE
            WHEN strpos(canonical_amount, '.') > 0
                THEN length(split_part(canonical_amount, '.', 2))
            ELSE 0
        END AS amount_scale,
        length(
            regexp_replace(
                replace(replace(canonical_amount, '-', ''), '+', ''),
                '[.]',
                '',
                'g'
            )
        ) AS amount_precision
    FROM canonical
),
normalized AS (
    SELECT
        row_ref,
        source_record_reference,
        nullif(trim(record_id), '') AS record_id,
        nullif(trim(accounting_account), '') AS accounting_account_original,
        upper(nullif(trim(accounting_account), '')) AS accounting_account,
        accounting_account_type,
        upper(nullif(trim(product_code), '')) AS product_code,
        upper(nullif(trim(portfolio_type), '')) AS portfolio_type,
        normalized_currency AS currency_code,
        upper(nullif(trim(branch_code), '')) AS branch_code,
        upper(nullif(trim(cost_center), '')) AS cost_center,
        upper(nullif(trim(component_type), '')) AS component_type,
        TRY_CAST(nullif(trim(as_of_date), '') AS DATE) AS as_of_date,
        source_system,
        amount_missing,
        amount_is_float,
        amount_syntax_valid,
        amount_scale,
        amount_precision,
        currency_rule_found,
        expected_sign,
        CASE
            WHEN amount_missing OR amount_is_float OR NOT currency_rule_found
                OR NOT amount_syntax_valid OR amount_scale > decimal_scale
                OR amount_precision > decimal_precision
                THEN NULL
            ELSE TRY_CAST(canonical_amount AS DECIMAL(38,12)) * ledger_multiplier
        END AS amount,
        count(*) OVER (
            PARTITION BY coalesce(nullif(trim(record_id), ''), source_record_reference)
        ) AS duplicate_count,
        row_number() OVER (
            PARTITION BY coalesce(nullif(trim(record_id), ''), source_record_reference)
            ORDER BY row_ref
        ) AS duplicate_rank
    FROM parsed
),
validated AS (
    SELECT
        normalized.*,
        CASE
            WHEN expected_sign = 'nonnegative' AND amount < 0 THEN TRUE
            WHEN expected_sign = 'nonpositive' AND amount > 0 THEN TRUE
            ELSE FALSE
        END AS unexpected_sign
    FROM normalized
)
SELECT
    validated.*,
    accounting_account IS NOT NULL
        AND accounting_account_type = 'str'
        AND amount IS NOT NULL
        AND currency_rule_found
        AND as_of_date = cfg.cutoff_date
        AND duplicate_rank = 1
        AND (cfg.include_zero_balances OR amount <> 0)
        AS record_valid
FROM validated
CROSS JOIN run_config AS cfg;

CREATE OR REPLACE TEMP VIEW normalized_mapping AS
WITH normalized AS (
    SELECT
        row_ref,
        source_record_reference,
        nullif(trim(mapping_id), '') AS mapping_id,
        upper(nullif(trim(source_account), '')) AS source_account,
        source_account_type,
        upper(nullif(trim(product_code), '')) AS product_code,
        upper(nullif(trim(portfolio_type), '')) AS portfolio_type,
        upper(nullif(trim(currency_code), '')) AS currency_code,
        upper(nullif(trim(branch_code), '')) AS branch_code,
        upper(nullif(trim(cost_center), '')) AS cost_center,
        upper(nullif(trim(component_type), '')) AS component_type,
        upper(nullif(trim(target_gl_account), '')) AS target_gl_account,
        target_gl_account_type,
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
        (
            source_account IS NOT NULL
                AND NOT EXISTS (
                    SELECT 1 FROM mapping_precedence
                    WHERE dimension_name = 'source_account'
                )
        ) OR (
            product_code IS NOT NULL
                AND NOT EXISTS (
                    SELECT 1 FROM mapping_precedence
                    WHERE dimension_name = 'product_code'
                )
        ) OR (
            portfolio_type IS NOT NULL
                AND NOT EXISTS (
                    SELECT 1 FROM mapping_precedence
                    WHERE dimension_name = 'portfolio_type'
                )
        ) OR (
            currency_code IS NOT NULL
                AND NOT EXISTS (
                    SELECT 1 FROM mapping_precedence
                    WHERE dimension_name = 'currency_code'
                )
        ) OR (
            branch_code IS NOT NULL
                AND NOT EXISTS (
                    SELECT 1 FROM mapping_precedence
                    WHERE dimension_name = 'branch_code'
                )
        ) OR (
            cost_center IS NOT NULL
                AND NOT EXISTS (
                    SELECT 1 FROM mapping_precedence
                    WHERE dimension_name = 'cost_center'
                )
        ) OR (
            component_type IS NOT NULL
                AND NOT EXISTS (
                    SELECT 1 FROM mapping_precedence
                    WHERE dimension_name = 'component_type'
                )
        ) AS uses_unconfigured_dimension
    FROM normalized
)
SELECT
    flags.*,
    count(*) OVER (
        PARTITION BY source_account, product_code, portfolio_type, currency_code,
            branch_code, cost_center, component_type, target_gl_account,
            effective_from, effective_to, priority
    ) AS duplicate_rule_count,
    mapping_id IS NOT NULL
        AND mapping_version IS NOT NULL
        AND target_gl_account IS NOT NULL
        AND target_gl_account_type = 'str'
        AND (source_account IS NULL OR source_account_type = 'str')
        AND enabled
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

CREATE OR REPLACE TEMP VIEW valid_subledger AS
SELECT * FROM normalized_subledger WHERE record_valid;

CREATE OR REPLACE TEMP VIEW valid_ledger AS
SELECT * FROM normalized_ledger WHERE record_valid;

CREATE OR REPLACE TEMP VIEW valid_mapping AS
SELECT * FROM normalized_mapping WHERE mapping_valid;

CREATE OR REPLACE TEMP VIEW mapping_candidates AS
WITH candidates AS (
    SELECT
        subledger.*,
        mapping.mapping_id,
        mapping.mapping_version,
        mapping.target_gl_account,
        mapping.priority,
        mapping.source_record_reference AS mapping_source_reference,
        coalesce(mapping.priority, 2147483647) AS priority_sort,
        (
            (mapping.source_account IS NOT NULL)::INTEGER
            + (mapping.product_code IS NOT NULL)::INTEGER
            + (mapping.portfolio_type IS NOT NULL)::INTEGER
            + (mapping.currency_code IS NOT NULL)::INTEGER
            + (mapping.branch_code IS NOT NULL)::INTEGER
            + (mapping.cost_center IS NOT NULL)::INTEGER
            + (mapping.component_type IS NOT NULL)::INTEGER
        ) AS specificity,
        coalesce((
            SELECT sum(1000 - precedence_rank)
            FROM mapping_precedence AS precedence
            WHERE
                (precedence.dimension_name = 'source_account'
                    AND mapping.source_account IS NOT NULL)
                OR (precedence.dimension_name = 'product_code'
                    AND mapping.product_code IS NOT NULL)
                OR (precedence.dimension_name = 'portfolio_type'
                    AND mapping.portfolio_type IS NOT NULL)
                OR (precedence.dimension_name = 'currency_code'
                    AND mapping.currency_code IS NOT NULL)
                OR (precedence.dimension_name = 'branch_code'
                    AND mapping.branch_code IS NOT NULL)
                OR (precedence.dimension_name = 'cost_center'
                    AND mapping.cost_center IS NOT NULL)
                OR (precedence.dimension_name = 'component_type'
                    AND mapping.component_type IS NOT NULL)
        ), 0) AS precedence_score
    FROM valid_subledger AS subledger
    INNER JOIN valid_mapping AS mapping
        ON (mapping.source_account IS NULL
            OR mapping.source_account = subledger.accounting_account)
        AND (mapping.product_code IS NULL
            OR mapping.product_code = subledger.product_code)
        AND (mapping.portfolio_type IS NULL
            OR mapping.portfolio_type = subledger.portfolio_type)
        AND (mapping.currency_code IS NULL
            OR mapping.currency_code = subledger.currency_code)
        AND (mapping.branch_code IS NULL
            OR mapping.branch_code = subledger.branch_code)
        AND (mapping.cost_center IS NULL
            OR mapping.cost_center = subledger.cost_center)
        AND (mapping.component_type IS NULL
            OR mapping.component_type = subledger.component_type)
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
        count(DISTINCT target_gl_account) AS target_account_count,
        max(target_gl_account) AS target_gl_account,
        string_agg(
            mapping_id || '@' || mapping_version,
            '|' ORDER BY mapping_id, mapping_version
        ) AS mapping_reference,
        string_agg(
            mapping_source_reference,
            '|' ORDER BY mapping_source_reference
        ) AS mapping_source_references
    FROM top_candidates
    GROUP BY row_ref
)
SELECT
    subledger.*,
    coalesce(resolution.top_candidate_count, 0) AS top_candidate_count,
    coalesce(resolution.target_account_count, 0) AS target_account_count,
    CASE
        WHEN resolution.target_account_count = 1 THEN resolution.target_gl_account
        ELSE NULL
    END AS target_gl_account,
    resolution.mapping_reference,
    resolution.mapping_source_references,
    CASE
        WHEN resolution.row_ref IS NULL THEN 'UNMAPPED'
        WHEN resolution.target_account_count > 1 THEN 'AMBIGUOUS'
        ELSE 'MAPPED'
    END AS mapping_status
FROM valid_subledger AS subledger
LEFT JOIN resolution ON resolution.row_ref = subledger.row_ref;

CREATE OR REPLACE TEMP VIEW mapped_subledger_groups AS
SELECT
    target_gl_account AS accounting_account,
    CASE WHEN flags.use_currency THEN currency_code END AS currency_code,
    CASE WHEN flags.use_branch THEN branch_code END AS branch_code,
    CASE WHEN flags.use_cost_center THEN cost_center END AS cost_center,
    CASE WHEN flags.use_product THEN product_code END AS product_code,
    CASE WHEN flags.use_portfolio THEN portfolio_type END AS portfolio_type,
    CASE WHEN flags.use_component THEN component_type END AS component_type,
    sum(amount)::DECIMAL(38,12) AS auxiliary_balance,
    count(*) AS auxiliary_record_count,
    string_agg(
        source_record_reference,
        '|' ORDER BY source_record_reference
    ) AS auxiliary_references,
    string_agg(
        mapping_reference,
        '|' ORDER BY mapping_reference
    ) AS mapping_references,
    string_agg(DISTINCT source_system, '|' ORDER BY source_system) AS source_systems
FROM mapping_resolution
CROSS JOIN configured_dimension_flags AS flags
WHERE mapping_status = 'MAPPED'
GROUP BY ALL;

CREATE OR REPLACE TEMP VIEW scoped_ledger AS
SELECT ledger.*
FROM valid_ledger AS ledger
WHERE EXISTS (
    SELECT 1
    FROM valid_mapping AS mapping
    WHERE mapping.target_gl_account = ledger.accounting_account
);

CREATE OR REPLACE TEMP VIEW ledger_groups AS
SELECT
    accounting_account,
    CASE WHEN flags.use_currency THEN currency_code END AS currency_code,
    CASE WHEN flags.use_branch THEN branch_code END AS branch_code,
    CASE WHEN flags.use_cost_center THEN cost_center END AS cost_center,
    CASE WHEN flags.use_product THEN product_code END AS product_code,
    CASE WHEN flags.use_portfolio THEN portfolio_type END AS portfolio_type,
    CASE WHEN flags.use_component THEN component_type END AS component_type,
    sum(amount)::DECIMAL(38,12) AS ledger_balance,
    count(*) AS ledger_record_count,
    string_agg(
        source_record_reference,
        '|' ORDER BY source_record_reference
    ) AS ledger_references,
    string_agg(DISTINCT source_system, '|' ORDER BY source_system) AS source_systems
FROM scoped_ledger
CROSS JOIN configured_dimension_flags AS flags
GROUP BY ALL;

CREATE OR REPLACE TEMP VIEW reconciliation_groups AS
WITH joined AS (
    SELECT
        coalesce(aux.accounting_account, ledger.accounting_account) AS accounting_account,
        coalesce(aux.currency_code, ledger.currency_code) AS currency_code,
        coalesce(aux.branch_code, ledger.branch_code) AS branch_code,
        coalesce(aux.cost_center, ledger.cost_center) AS cost_center,
        coalesce(aux.product_code, ledger.product_code) AS product_code,
        coalesce(aux.portfolio_type, ledger.portfolio_type) AS portfolio_type,
        coalesce(aux.component_type, ledger.component_type) AS component_type,
        aux.auxiliary_balance,
        ledger.ledger_balance,
        aux.auxiliary_record_count,
        ledger.ledger_record_count,
        aux.auxiliary_references,
        ledger.ledger_references,
        aux.mapping_references,
        aux.source_systems AS auxiliary_source_systems,
        ledger.source_systems AS ledger_source_systems,
        aux.accounting_account IS NOT NULL AS has_auxiliary,
        ledger.accounting_account IS NOT NULL AS has_ledger
    FROM mapped_subledger_groups AS aux
    FULL OUTER JOIN ledger_groups AS ledger
        ON aux.accounting_account = ledger.accounting_account
        AND aux.currency_code IS NOT DISTINCT FROM ledger.currency_code
        AND aux.branch_code IS NOT DISTINCT FROM ledger.branch_code
        AND aux.cost_center IS NOT DISTINCT FROM ledger.cost_center
        AND aux.product_code IS NOT DISTINCT FROM ledger.product_code
        AND aux.portfolio_type IS NOT DISTINCT FROM ledger.portfolio_type
        AND aux.component_type IS NOT DISTINCT FROM ledger.component_type
),
differences AS (
    SELECT
        *,
        (
            coalesce(auxiliary_balance, 0::DECIMAL(38,12))
            - coalesce(ledger_balance, 0::DECIMAL(38,12))
        )::DECIMAL(38,12) AS difference_amount,
        CASE
            WHEN ledger_balance IS NULL OR ledger_balance = 0 THEN NULL
            ELSE (
                abs(
                    coalesce(auxiliary_balance, 0::DECIMAL(38,12))
                    - ledger_balance
                ) / abs(ledger_balance)
            )::DECIMAL(38,12)
        END AS difference_ratio
    FROM joined
),
classified AS (
    SELECT
        differences.*,
        CASE
            WHEN NOT has_auxiliary THEN 'GL_BALANCE_WITHOUT_SUBLEDGER'
            WHEN NOT has_ledger THEN 'SUBLEDGER_BALANCE_WITHOUT_GL'
            WHEN cfg.tolerance_mode = 'absolute_only'
                AND abs(difference_amount) <= cfg.absolute_tolerance
                THEN 'RECONCILED'
            WHEN cfg.tolerance_mode = 'either'
                AND (
                    abs(difference_amount) <= cfg.absolute_tolerance
                    OR (
                        difference_ratio IS NOT NULL
                        AND difference_ratio <= cfg.relative_tolerance
                    )
                )
                THEN 'RECONCILED'
            WHEN cfg.tolerance_mode = 'both'
                AND abs(difference_amount) <= cfg.absolute_tolerance
                AND (
                    cfg.relative_tolerance IS NULL
                    OR (
                        difference_ratio IS NOT NULL
                        AND difference_ratio <= cfg.relative_tolerance
                    )
                )
                THEN 'RECONCILED'
            ELSE 'DIFFERENCE_ABOVE_TOLERANCE'
        END AS classification
    FROM differences
    CROSS JOIN run_config AS cfg
)
SELECT
    *,
    (difference_ratio * 100)::DECIMAL(38,12) AS difference_percentage
FROM classified
ORDER BY
    accounting_account,
    currency_code NULLS FIRST,
    branch_code NULLS FIRST,
    cost_center NULLS FIRST,
    product_code NULLS FIRST,
    portfolio_type NULLS FIRST,
    component_type NULLS FIRST;

CREATE OR REPLACE TEMP VIEW c30_quality_issues AS
SELECT
    'INVALID_AMOUNT' AS code,
    'amount' AS category,
    'loan_portfolio_subledger' AS source,
    'El importe conciliable del auxiliar no es un DECIMAL válido con la precisión y escala configuradas.'
        AS description,
    count(*)::BIGINT AS affected_count,
    NULL::DECIMAL(38,12) AS affected_amount,
    min(source_record_reference) AS example_reference,
    'Corregir el importe o la regla de formato de su moneda.' AS recommended_review
FROM normalized_subledger
WHERE NOT all_components_valid AND NOT has_missing_component
HAVING count(*) > 0
UNION ALL
SELECT
    'NULL_AMOUNT', 'amount', 'loan_portfolio_subledger',
    'Falta uno o más componentes requeridos del importe conciliable.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Completar los componentes definidos o aprobar otra definición de importe.'
FROM normalized_subledger
WHERE has_missing_component
HAVING count(*) > 0
UNION ALL
SELECT
    'EMPTY_SUBLEDGER_ACCOUNT', 'account', 'loan_portfolio_subledger',
    'El auxiliar no informa cuenta de origen; solo puede mapearse por otras dimensiones.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Confirmar que el mapa aprobado no requiere cuenta de origen.'
FROM normalized_subledger
WHERE accounting_account IS NULL
HAVING count(*) > 0
UNION ALL
SELECT
    'EMPTY_CURRENCY', 'currency', 'loan_portfolio_subledger',
    'Existen registros del auxiliar sin moneda.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Completar la moneda antes de conciliar.'
FROM normalized_subledger
WHERE currency_code IS NULL
HAVING count(*) > 0
UNION ALL
SELECT
    'INVALID_CURRENCY', 'currency', 'loan_portfolio_subledger',
    'La moneda no tiene formato válido o no posee regla configurada.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Corregir el código o añadir una regla de moneda aprobada.'
FROM normalized_subledger
WHERE currency_code IS NOT NULL AND NOT currency_valid
HAVING count(*) > 0
UNION ALL
SELECT
    'INVALID_AS_OF_DATE', 'temporal', 'loan_portfolio_subledger',
    'La fecha de saldo del auxiliar es nula o inválida.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Corregir la fecha del registro.'
FROM normalized_subledger
WHERE as_of_date IS NULL
HAVING count(*) > 0
UNION ALL
SELECT
    'CUTOFF_MISMATCH', 'temporal', 'loan_portfolio_subledger',
    'La fecha de saldo del auxiliar difiere del corte oficial.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Obtener el auxiliar al corte o aprobar expresamente el tratamiento temporal.'
FROM normalized_subledger, run_config AS cfg
WHERE as_of_date IS NOT NULL AND as_of_date <> cfg.cutoff_date
HAVING count(*) > 0
UNION ALL
SELECT
    'DUPLICATE_RECORD', 'duplicate', 'loan_portfolio_subledger',
    'Existen identificadores o referencias duplicadas en el auxiliar.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Confirmar unicidad y retirar duplicados antes de concluir.'
FROM normalized_subledger
WHERE duplicate_rank > 1
HAVING count(*) > 0
UNION ALL
SELECT
    'UNEXPECTED_SIGN', 'sign', 'loan_portfolio_subledger',
    'El saldo del auxiliar contradice la expectativa de signo configurada.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Confirmar la naturaleza del saldo y la convención de signos.'
FROM normalized_subledger
WHERE unexpected_sign
HAVING count(*) > 0
UNION ALL
SELECT
    'STATUS_OUT_OF_SCOPE', 'status', 'loan_portfolio_subledger',
    'El estado del préstamo está vacío, excluido o fuera del vocabulario permitido.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Confirmar el estado y la población de préstamos incluida.'
FROM normalized_subledger
WHERE NOT status_in_scope OR loan_status IS NULL
HAVING count(*) > 0
UNION ALL
SELECT
    'INCOMPLETE_RECONCILIATION_DIMENSION', 'dimension', 'loan_portfolio_subledger',
    'Falta una dimensión configurada en uno o más registros del auxiliar.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Completar la dimensión o retirar su uso mediante configuración aprobada.'
FROM normalized_subledger
CROSS JOIN configured_dimension_flags AS flags
WHERE (flags.use_currency AND currency_code IS NULL)
    OR (flags.use_branch AND branch_code IS NULL)
    OR (flags.use_cost_center AND cost_center IS NULL)
    OR (flags.use_product AND product_code IS NULL)
    OR (flags.use_portfolio AND portfolio_type IS NULL)
    OR (flags.use_component AND component_type IS NULL)
HAVING count(*) > 0
UNION ALL
SELECT
    'NUMERIC_ACCOUNT_CODE', 'account', 'general_ledger_balances',
    'Una cuenta contable llegó como tipo numérico y pudo perder ceros iniciales.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Reexportar la cuenta como texto preservando su representación.'
FROM normalized_ledger
WHERE accounting_account IS NOT NULL AND accounting_account_type <> 'str'
HAVING count(*) > 0
UNION ALL
SELECT
    'EMPTY_GL_ACCOUNT', 'account', 'general_ledger_balances',
    'Existen saldos del mayor sin cuenta contable.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Completar la cuenta antes de conciliar.'
FROM normalized_ledger
WHERE accounting_account IS NULL
HAVING count(*) > 0
UNION ALL
SELECT
    'INVALID_AMOUNT', 'amount', 'general_ledger_balances',
    'El saldo final del mayor no es un DECIMAL válido con la precisión y escala configuradas.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Corregir el importe o la regla de formato de su moneda.'
FROM normalized_ledger
WHERE amount IS NULL AND NOT amount_missing
HAVING count(*) > 0
UNION ALL
SELECT
    'NULL_AMOUNT', 'amount', 'general_ledger_balances',
    'Falta el saldo final requerido del mayor.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Completar el saldo final o proveer un extracto previamente agregado.'
FROM normalized_ledger
WHERE amount_missing
HAVING count(*) > 0
UNION ALL
SELECT
    'EMPTY_CURRENCY', 'currency', 'general_ledger_balances',
    'Existen registros del mayor sin moneda.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Completar la moneda antes de conciliar.'
FROM normalized_ledger
WHERE currency_code IS NULL
HAVING count(*) > 0
UNION ALL
SELECT
    'INVALID_CURRENCY', 'currency', 'general_ledger_balances',
    'La moneda no tiene formato válido o no posee regla configurada.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Corregir el código o añadir una regla de moneda aprobada.'
FROM normalized_ledger
WHERE currency_code IS NOT NULL AND NOT currency_rule_found
HAVING count(*) > 0
UNION ALL
SELECT
    'INVALID_AS_OF_DATE', 'temporal', 'general_ledger_balances',
    'La fecha de saldo del mayor es nula o inválida.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Corregir la fecha del registro.'
FROM normalized_ledger
WHERE as_of_date IS NULL
HAVING count(*) > 0
UNION ALL
SELECT
    'CUTOFF_MISMATCH', 'temporal', 'general_ledger_balances',
    'La fecha de saldo del mayor difiere del corte oficial.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Obtener el mayor al corte o aprobar expresamente el tratamiento temporal.'
FROM normalized_ledger, run_config AS cfg
WHERE as_of_date IS NOT NULL AND as_of_date <> cfg.cutoff_date
HAVING count(*) > 0
UNION ALL
SELECT
    'DUPLICATE_RECORD', 'duplicate', 'general_ledger_balances',
    'Existen identificadores o referencias duplicadas en el mayor.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Confirmar unicidad y retirar duplicados antes de concluir.'
FROM normalized_ledger
WHERE duplicate_rank > 1
HAVING count(*) > 0
UNION ALL
SELECT
    'UNEXPECTED_SIGN', 'sign', 'general_ledger_balances',
    'El saldo del mayor contradice la expectativa de signo configurada.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Confirmar la naturaleza del saldo y la convención de signos.'
FROM normalized_ledger
WHERE unexpected_sign
HAVING count(*) > 0
UNION ALL
SELECT
    'INCOMPLETE_RECONCILIATION_DIMENSION', 'dimension', 'general_ledger_balances',
    'Falta una dimensión configurada en uno o más registros del mayor.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Completar la dimensión o retirar su uso mediante configuración aprobada.'
FROM normalized_ledger
CROSS JOIN configured_dimension_flags AS flags
WHERE (flags.use_currency AND currency_code IS NULL)
    OR (flags.use_branch AND branch_code IS NULL)
    OR (flags.use_cost_center AND cost_center IS NULL)
    OR (flags.use_product AND product_code IS NULL)
    OR (flags.use_portfolio AND portfolio_type IS NULL)
    OR (flags.use_component AND component_type IS NULL)
HAVING count(*) > 0
UNION ALL
SELECT
    'MISSING_TARGET_GL_ACCOUNT', 'mapping', 'account_mapping',
    'Una regla no contiene cuenta destino.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Completar o desactivar la regla.'
FROM normalized_mapping
WHERE target_gl_account IS NULL
HAVING count(*) > 0
UNION ALL
SELECT
    'INVALID_MAPPING_ACCOUNT_CODE', 'mapping', 'account_mapping',
    'Una cuenta del mapa llegó como tipo numérico y pudo perder ceros iniciales.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Reexportar las cuentas del mapa como texto.'
FROM normalized_mapping
WHERE target_gl_account_type <> 'str'
    OR (source_account IS NOT NULL AND source_account_type <> 'str')
HAVING count(*) > 0
UNION ALL
SELECT
    'INVALID_MAPPING_DATE', 'mapping', 'account_mapping',
    'Una regla contiene fechas de vigencia inválidas o invertidas.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Corregir la vigencia de la regla.'
FROM normalized_mapping
WHERE invalid_effective_from OR invalid_effective_to
    OR (effective_from IS NOT NULL AND effective_to IS NOT NULL
        AND effective_to < effective_from)
HAVING count(*) > 0
UNION ALL
SELECT
    'INACTIVE_MAPPING', 'mapping', 'account_mapping',
    'Una regla del mapa está inactiva o no declara un estado válido.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Confirmar si la regla debe activarse.'
FROM normalized_mapping
WHERE enabled IS NULL OR NOT enabled
HAVING count(*) > 0
UNION ALL
SELECT
    'MAPPING_OUT_OF_EFFECT', 'mapping', 'account_mapping',
    'Una regla está fuera de vigencia para el corte.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Usar la versión del mapa vigente al corte.'
FROM normalized_mapping, run_config AS cfg
WHERE (effective_from IS NOT NULL AND effective_from > cfg.cutoff_date)
    OR (effective_to IS NOT NULL AND effective_to < cfg.cutoff_date)
HAVING count(*) > 0
UNION ALL
SELECT
    'DUPLICATE_MAPPING_RULE', 'mapping', 'account_mapping',
    'Existen reglas de mapeo duplicadas.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Depurar la versión aprobada del mapa.'
FROM normalized_mapping
WHERE duplicate_rule_count > 1
HAVING count(*) > 0
UNION ALL
SELECT
    'MAPPING_DIMENSION_NOT_CONFIGURED', 'mapping', 'account_mapping',
    'Una regla usa una dimensión no incluida en mapping_precedence.',
    count(*)::BIGINT, NULL::DECIMAL(38,12), min(source_record_reference),
    'Aprobar la dimensión o corregir la regla.'
FROM normalized_mapping
WHERE uses_unconfigured_dimension
HAVING count(*) > 0
UNION ALL
SELECT
    'UNMAPPED_SUBLEDGER_RECORDS', 'mapping', 'loan_portfolio_subledger',
    'Registros válidos del auxiliar no encontraron una regla de mapeo.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Completar o corregir el mapa contable aprobado.'
FROM mapping_resolution
WHERE mapping_status = 'UNMAPPED'
HAVING count(*) > 0
UNION ALL
SELECT
    'AMBIGUOUS_MAPPING', 'mapping', 'loan_portfolio_subledger',
    'Más de una cuenta destino tiene la misma precedencia para el registro.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Resolver la ambigüedad; la biblioteca no seleccionó una cuenta.'
FROM mapping_resolution
WHERE mapping_status = 'AMBIGUOUS'
HAVING count(*) > 0
UNION ALL
SELECT
    'GL_ACCOUNT_OUT_OF_SCOPE', 'scope', 'general_ledger_balances',
    'La cuenta del mayor no aparece como destino en el mapa vigente.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Confirmar las cuentas incluidas y el mapa contable aprobado.'
FROM valid_ledger AS ledger
WHERE NOT EXISTS (
    SELECT 1 FROM valid_mapping AS mapping
    WHERE mapping.target_gl_account = ledger.accounting_account
)
HAVING count(*) > 0
UNION ALL
SELECT
    'MULTIPLE_AS_OF_DATES', 'temporal', 'loan_portfolio_subledger',
    'El auxiliar contiene más de una fecha de saldo.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Separar o corregir los períodos antes de conciliar.'
FROM normalized_subledger
HAVING count(DISTINCT as_of_date) > 1
UNION ALL
SELECT
    'MULTIPLE_AS_OF_DATES', 'temporal', 'general_ledger_balances',
    'El mayor contiene más de una fecha de saldo.',
    count(*)::BIGINT, sum(amount)::DECIMAL(38,12), min(source_record_reference),
    'Separar o corregir los períodos antes de conciliar.'
FROM normalized_ledger
HAVING count(DISTINCT as_of_date) > 1;

CREATE OR REPLACE TEMP VIEW c30_cross_source_quality AS
SELECT
    'CURRENCY_DIFFERENCE' AS code,
    'currency' AS category,
    'loan_portfolio_subledger|general_ledger_balances' AS source,
    'La misma cuenta y demás dimensiones presenta monedas diferentes entre fuentes.'
        AS description,
    count(*)::BIGINT AS affected_count,
    sum(abs(aux.auxiliary_balance))::DECIMAL(38,12) AS affected_amount,
    min(aux.auxiliary_references) AS example_reference,
    'Confirmar la moneda, el mapa y cualquier conversión aprobada.' AS recommended_review
FROM mapped_subledger_groups AS aux
INNER JOIN ledger_groups AS ledger
    ON aux.accounting_account = ledger.accounting_account
    AND aux.currency_code IS DISTINCT FROM ledger.currency_code
    AND aux.branch_code IS NOT DISTINCT FROM ledger.branch_code
    AND aux.cost_center IS NOT DISTINCT FROM ledger.cost_center
    AND aux.product_code IS NOT DISTINCT FROM ledger.product_code
    AND aux.portfolio_type IS NOT DISTINCT FROM ledger.portfolio_type
    AND aux.component_type IS NOT DISTINCT FROM ledger.component_type
HAVING count(*) > 0
UNION ALL
SELECT
    'DIMENSION_MISMATCH', 'dimension',
    'loan_portfolio_subledger|general_ledger_balances',
    'La cuenta y moneda coinciden, pero difieren otras dimensiones configuradas.',
    count(*)::BIGINT,
    sum(abs(aux.auxiliary_balance))::DECIMAL(38,12),
    min(aux.auxiliary_references),
    'Revisar la granularidad y los valores dimensionales de ambas fuentes.'
FROM mapped_subledger_groups AS aux
INNER JOIN ledger_groups AS ledger
    ON aux.accounting_account = ledger.accounting_account
    AND aux.currency_code IS NOT DISTINCT FROM ledger.currency_code
    AND (
        aux.branch_code IS DISTINCT FROM ledger.branch_code
        OR aux.cost_center IS DISTINCT FROM ledger.cost_center
        OR aux.product_code IS DISTINCT FROM ledger.product_code
        OR aux.portfolio_type IS DISTINCT FROM ledger.portfolio_type
        OR aux.component_type IS DISTINCT FROM ledger.component_type
    )
HAVING count(*) > 0
UNION ALL
SELECT
    'RECEIVED_ACCEPTED_TOTAL_DIFFERENCE', 'control_total',
    'loan_portfolio_subledger',
    'El total de importes convertibles recibido difiere del total aceptado.',
    count(*) FILTER (WHERE NOT record_valid)::BIGINT,
    coalesce(
        sum(amount) FILTER (WHERE amount IS NOT NULL AND NOT record_valid),
        0
    )::DECIMAL(38,12),
    min(source_record_reference) FILTER (WHERE NOT record_valid),
    'Explicar cada exclusión y confirmar que el total aceptado es completo.'
FROM normalized_subledger
HAVING count(*) FILTER (WHERE NOT record_valid) > 0
UNION ALL
SELECT
    'RECEIVED_ACCEPTED_TOTAL_DIFFERENCE', 'control_total',
    'general_ledger_balances',
    'El total de importes convertibles recibido difiere del total aceptado.',
    count(*) FILTER (WHERE NOT record_valid)::BIGINT,
    coalesce(
        sum(amount) FILTER (WHERE amount IS NOT NULL AND NOT record_valid),
        0
    )::DECIMAL(38,12),
    min(source_record_reference) FILTER (WHERE NOT record_valid),
    'Explicar cada exclusión y confirmar que el total aceptado es completo.'
FROM normalized_ledger
HAVING count(*) FILTER (WHERE NOT record_valid) > 0;
