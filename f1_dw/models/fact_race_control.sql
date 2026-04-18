SELECT
    CAST(session_key AS INTEGER) AS session_key,
    CAST(driver_number AS INTEGER) AS driver_number,
    category,
    flag,
    message,
    CAST(lap_number AS INTEGER) AS lap_number,
    CAST(date AS TIMESTAMP) AS date
FROM {{ source('raw', 'raw_race_control') }}
WHERE session_key IS NOT NULL