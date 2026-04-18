SELECT
    CAST(session_key AS INTEGER) AS session_key,
    CAST(driver_number AS INTEGER) AS driver_number,
    CAST(lap_number AS INTEGER) AS lap_number,
    CAST(lap_duration AS DOUBLE) AS lap_duration,
    CAST(st_speed AS INTEGER) AS st_speed,
    CAST(is_pit_out_lap AS BOOLEAN) AS is_pit_out_lap
FROM {{ source('raw', 'raw_laps') }}
WHERE session_key IS NOT NULL
  AND driver_number IS NOT NULL
  AND lap_number IS NOT NULL