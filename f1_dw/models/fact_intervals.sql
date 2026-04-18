SELECT
    CAST(session_key AS INTEGER) AS session_key,
    CAST(driver_number AS INTEGER) AS driver_number,
    interval,
    gap_to_leader,
    CAST(date AS TIMESTAMP) AS date
FROM {{ source('raw', 'raw_intervals') }}
WHERE session_key IS NOT NULL
  AND driver_number IS NOT NULL