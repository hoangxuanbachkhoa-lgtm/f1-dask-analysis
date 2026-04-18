import duckdb

con = duckdb.connect("f1_warehouse.duckdb")

# Drop old raw tables if they exist
con.execute("DROP TABLE IF EXISTS raw_laps")
con.execute("DROP TABLE IF EXISTS raw_pit")
con.execute("DROP TABLE IF EXISTS raw_intervals")
con.execute("DROP TABLE IF EXISTS raw_race_control")
con.execute("DROP TABLE IF EXISTS raw_session_result")
con.execute("DROP TABLE IF EXISTS raw_sessions")

# Load CSV files into DuckDB
con.execute("""
    CREATE TABLE raw_laps AS
    SELECT * FROM read_csv_auto('raw/laps_raw.csv')
""")

con.execute("""
    CREATE TABLE raw_pit AS
    SELECT * FROM read_csv_auto('raw/pit_raw.csv')
""")

con.execute("""
    CREATE TABLE raw_intervals AS
    SELECT * FROM read_csv_auto(
        'raw/intervals_raw.csv',
        types = {
            'interval': 'VARCHAR',
            'gap_to_leader': 'VARCHAR'
        }
    )
""")

con.execute("""
    CREATE TABLE raw_race_control AS
    SELECT * FROM read_csv_auto('raw/race_control_raw.csv')
""")

con.execute("""
    CREATE TABLE raw_session_result AS
    SELECT * FROM read_csv_auto('raw/session_result_raw.csv')
""")

con.execute("""
    CREATE TABLE raw_sessions AS
    SELECT * FROM read_csv_auto('raw/sessions_selected.csv')
""")

print(con.execute("SHOW TABLES").fetchdf())
print(con.execute("SELECT COUNT(*) AS laps_rows FROM raw_laps").fetchdf())
print(con.execute("SELECT COUNT(*) AS pit_rows FROM raw_pit").fetchdf())
print(con.execute("SELECT COUNT(*) AS interval_rows FROM raw_intervals").fetchdf())
print(con.execute("SELECT COUNT(*) AS race_control_rows FROM raw_race_control").fetchdf())
print(con.execute("SELECT COUNT(*) AS session_result_rows FROM raw_session_result").fetchdf())
print(con.execute("SELECT COUNT(*) AS session_rows FROM raw_sessions").fetchdf())

con.close()