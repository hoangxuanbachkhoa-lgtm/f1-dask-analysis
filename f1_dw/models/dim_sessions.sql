SELECT
    CAST(session_key AS INTEGER) AS session_key,
    CAST(meeting_key AS INTEGER) AS meeting_key,
    session_name,
    session_type,
    CAST(date_start AS TIMESTAMP) AS date_start,
    CAST(date_end AS TIMESTAMP) AS date_end,
    CAST(year AS INTEGER) AS year,
    country_name,
    location
FROM {{ source('raw', 'raw_sessions') }}
WHERE session_key IS NOT NULL