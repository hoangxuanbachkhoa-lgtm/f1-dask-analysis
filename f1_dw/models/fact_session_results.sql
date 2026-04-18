SELECT
    CAST(session_key AS INTEGER) AS session_key,
    CAST(driver_number AS INTEGER) AS driver_number,
    CAST(position AS INTEGER) AS position,
    CAST(points AS DOUBLE) AS points,
    team_name,
    CAST(duration AS DOUBLE) AS duration
FROM {{ source('raw', 'raw_session_result') }}
WHERE session_key IS NOT NULL
  AND driver_number IS NOT NULL