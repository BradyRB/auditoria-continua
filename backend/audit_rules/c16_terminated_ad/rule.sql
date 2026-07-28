WITH candidate_matches AS (
    SELECT
        hr.row_ref AS hr_ref,
        ad.row_ref AS ad_ref,
        'employee_id' AS match_key,
        cfg.priority_employee_id AS match_priority
    FROM hr_rows AS hr
    INNER JOIN ad_rows AS ad
        ON hr.employee_id = ad.employee_id
    CROSS JOIN run_config AS cfg
    WHERE
        cfg.use_employee_id
        AND hr.employee_id IS NOT NULL
        AND hr.termination_at <= cfg.cutoff_at

    UNION ALL

    SELECT
        hr.row_ref AS hr_ref,
        ad.row_ref AS ad_ref,
        'national_id' AS match_key,
        cfg.priority_national_id AS match_priority
    FROM hr_rows AS hr
    INNER JOIN ad_rows AS ad
        ON hr.national_id = ad.national_id
    CROSS JOIN run_config AS cfg
    WHERE
        cfg.use_national_id
        AND hr.national_id IS NOT NULL
        AND hr.termination_at <= cfg.cutoff_at

    UNION ALL

    SELECT
        hr.row_ref AS hr_ref,
        ad.row_ref AS ad_ref,
        'username' AS match_key,
        cfg.priority_username AS match_priority
    FROM hr_rows AS hr
    INNER JOIN ad_rows AS ad
        ON hr.username = ad.username
    CROSS JOIN run_config AS cfg
    WHERE
        cfg.use_username
        AND hr.username IS NOT NULL
        AND hr.termination_at <= cfg.cutoff_at
),
best_key_per_pair AS (
    SELECT hr_ref, ad_ref, match_key, match_priority
    FROM candidate_matches
    QUALIFY
        ROW_NUMBER() OVER (
            PARTITION BY hr_ref, ad_ref
            ORDER BY match_priority, match_key
        ) = 1
),
account_candidate_counts AS (
    SELECT ad_ref, COUNT(DISTINCT hr_ref) AS employee_candidates
    FROM best_key_per_pair
    GROUP BY ad_ref
),
resolved_pairs AS (
    SELECT
        pair.hr_ref,
        pair.ad_ref,
        pair.match_key,
        CASE
            WHEN counts.employee_candidates > 1 THEN 'AMBIGUOUS'
            ELSE 'MATCHED'
        END AS match_status
    FROM best_key_per_pair AS pair
    INNER JOIN account_candidate_counts AS counts USING (ad_ref)
),
matched_account_counts AS (
    SELECT hr_ref, COUNT(DISTINCT ad_ref) AS account_count
    FROM resolved_pairs
    WHERE match_status = 'MATCHED'
    GROUP BY hr_ref
),
pair_details AS (
    SELECT
        pairs.hr_ref,
        pairs.ad_ref,
        pairs.match_key,
        pairs.match_status,
        hr.employee_id,
        hr.national_id,
        hr.username AS hr_username,
        hr.termination_at,
        hr.termination_date,
        hr.termination_precision,
        hr.source_system AS hr_source_system,
        ad.username AS ad_username,
        ad.employee_id AS ad_employee_id,
        ad.national_id AS ad_national_id,
        ad.enabled,
        ad.account_status,
        ad.last_logon_at,
        ad.last_logon_source,
        ad.source_as_of,
        ad.source_as_of_date,
        ad.source_system AS ad_source_system,
        COALESCE(accounts.account_count, 0) AS account_count
    FROM resolved_pairs AS pairs
    INNER JOIN hr_rows AS hr ON hr.row_ref = pairs.hr_ref
    INNER JOIN ad_rows AS ad ON ad.row_ref = pairs.ad_ref
    LEFT JOIN matched_account_counts AS accounts ON accounts.hr_ref = pairs.hr_ref
),
post_termination_events AS (
    SELECT
        details.hr_ref,
        details.ad_ref,
        event.row_ref AS event_ref,
        event.event_at,
        event.source_system AS event_source_system
    FROM pair_details AS details
    INNER JOIN auth_events AS event
        ON (
            event.username IS NOT NULL
            AND details.ad_username IS NOT NULL
            AND event.username = details.ad_username
        )
        OR (
            event.username IS NULL
            AND details.account_count = 1
            AND (
                (
                    event.employee_id IS NOT NULL
                    AND event.employee_id = details.employee_id
                )
                OR (
                    event.national_id IS NOT NULL
                    AND event.national_id = details.national_id
                )
            )
        )
    CROSS JOIN run_config AS cfg
    WHERE
        details.match_status = 'MATCHED'
        AND event.authentication_success
        AND event.event_at <= cfg.cutoff_at
        AND (
            (
                details.termination_precision = 'date'
                AND event.event_local_date
                    > details.termination_date + cfg.grace_period_days
            )
            OR (
                details.termination_precision = 'datetime'
                AND event.event_at
                    > details.termination_at
                        + cfg.grace_period_days * INTERVAL '1 day'
            )
        )
),
event_evidence AS (
    SELECT
        hr_ref,
        ad_ref,
        COUNT(*) AS post_event_count,
        MAX(event_at) AS last_post_event_at,
        LIST(event_ref ORDER BY event_ref) AS event_refs,
        LIST(DISTINCT event_source_system ORDER BY event_source_system) AS event_systems
    FROM post_termination_events
    GROUP BY hr_ref, ad_ref
),
classified AS (
    SELECT
        details.*,
        COALESCE(events.post_event_count, 0) AS post_event_count,
        events.last_post_event_at,
        events.event_refs,
        events.event_systems,
        CASE
            WHEN details.match_status = 'AMBIGUOUS'
                THEN 'INSUFFICIENT_LINKAGE_DATA'
            WHEN COALESCE(events.post_event_count, 0) > 0
                THEN 'ACTIVITY_AFTER_TERMINATION'
            WHEN
                details.enabled
                AND details.source_as_of <= cfg.cutoff_at
                AND (
                    (
                        details.termination_precision = 'date'
                        AND details.source_as_of_date
                            >= details.termination_date + cfg.grace_period_days
                    )
                    OR (
                        details.termination_precision = 'datetime'
                        AND details.source_as_of
                            >= details.termination_at
                                + cfg.grace_period_days * INTERVAL '1 day'
                    )
                )
                THEN 'ENABLED_AFTER_TERMINATION'
            WHEN NOT details.enabled
                THEN 'DISABLED_AS_EXPECTED'
            WHEN details.source_as_of > cfg.cutoff_at
                OR (
                    details.termination_precision = 'date'
                    AND details.source_as_of_date
                        < details.termination_date + cfg.grace_period_days
                )
                OR (
                    details.termination_precision = 'datetime'
                    AND details.source_as_of
                        < details.termination_at
                            + cfg.grace_period_days * INTERVAL '1 day'
                )
                THEN 'STALE_OR_INCONSISTENT_SOURCE'
            ELSE 'NO_FINDING'
        END AS classification
    FROM pair_details AS details
    LEFT JOIN event_evidence AS events
        ON events.hr_ref = details.hr_ref
        AND events.ad_ref = details.ad_ref
    CROSS JOIN run_config AS cfg
)
SELECT
    hr_ref,
    ad_ref,
    match_key,
    match_status,
    employee_id,
    national_id,
    hr_username,
    termination_at,
    termination_date,
    termination_precision,
    hr_source_system,
    ad_username,
    ad_employee_id,
    ad_national_id,
    enabled,
    account_status,
    last_logon_at,
    last_logon_source,
    source_as_of,
    source_as_of_date,
    ad_source_system,
    account_count,
    post_event_count,
    last_post_event_at,
    event_refs,
    event_systems,
    classification
FROM classified
ORDER BY hr_ref, ad_ref, match_key;
