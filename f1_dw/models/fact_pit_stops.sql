SELECT
    CAST(session_key AS INTEGER) AS session_key,
    CAST(driver_number AS INTEGER) AS driver_number,
    CAST(lap_number AS INTEGER) AS lap_number,
    CAST(lane_duration AS DOUBLE) AS lane_duration,
    CAST(date AS TIMESTAMP) AS date
FROM {{ source('raw', 'raw_pit') }}
WHERE session_key IS NOT NULL
  AND driver_number IS NOT NULL