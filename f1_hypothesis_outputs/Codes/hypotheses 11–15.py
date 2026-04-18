import requests
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

BASE_URL = "https://api.openf1.org/v1"
YEAR = 2025           # đổi thành 2024 nếu nhóm bạn muốn
MAX_RACES = None      # ví dụ 5 để test nhanh; None = lấy cả mùa
OUTPUT_DIR = Path("f1_hypothesis_outputs")
OUTPUT_DIR.mkdir(exist_ok=True)

SESSION_ENDPOINTS = ["laps", "pit", "intervals", "race_control", "session_result", "drivers"]

# ----------------------------
# Helpers
# ----------------------------
def fetch_endpoint(endpoint: str, params: dict | None = None) -> pd.DataFrame:
    """Fetch one OpenF1 endpoint safely. Return empty DataFrame on 404/empty."""
    url = f"{BASE_URL}/{endpoint}"
    try:
        r = requests.get(url, params=params, timeout=30)
        if r.status_code != 200:
            print(f"Skip {endpoint} {params} -> HTTP {r.status_code}")
            return pd.DataFrame()
        data = r.json()
        if not data:
            return pd.DataFrame()
        return pd.DataFrame(data)
    except requests.RequestException as e:
        print(f"Request failed for {endpoint} {params}: {e}")
        return pd.DataFrame()

def safe_numeric(series: pd.Series) -> pd.Series:
    """Convert numeric-like strings to float; keep NaN otherwise."""
    return pd.to_numeric(series, errors="coerce")

def parse_interval_value(value):
    """
    Convert interval/gap values to seconds when possible.
    Handles numbers, '+1 LAP', null, strings.
    """
    if pd.isna(value):
        return np.nan
    s = str(value).strip().upper()
    if "LAP" in s:
        return np.nan
    s = s.replace("+", "")
    try:
        return float(s)
    except ValueError:
        return np.nan

def save_csv(df: pd.DataFrame, name: str):
    path = OUTPUT_DIR / f"{name}.csv"
    df.to_csv(path, index=False)
    print(f"Saved: {path}")

def save_plot(fig, name: str):
    path = OUTPUT_DIR / f"{name}.png"
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {path}")

# ----------------------------
# 1) Get race sessions for one season
# ----------------------------
sessions = fetch_endpoint("sessions", {"session_name": "Race", "year": YEAR})

if sessions.empty:
    raise RuntimeError(f"No race sessions found for YEAR={YEAR}")

sessions = sessions.sort_values("date_start").reset_index(drop=True)

if MAX_RACES is not None:
    sessions = sessions.head(MAX_RACES).copy()

print("\nRace sessions selected:")
print(sessions[["session_key", "country_name", "location", "date_start", "year"]])

session_keys = sessions["session_key"].dropna().astype(int).tolist()

# ----------------------------
# 2) Download needed tables
# ----------------------------
laps_list = []
pit_list = []
intervals_list = []
race_control_list = []
session_result_list = []
drivers_list = []

for sk in session_keys:
    print(f"\nFetching session_key={sk} ...")

    laps_df = fetch_endpoint("laps", {"session_key": sk})
    if not laps_df.empty:
        laps_list.append(laps_df)

    pit_df = fetch_endpoint("pit", {"session_key": sk})
    if not pit_df.empty:
        pit_list.append(pit_df)

    intervals_df = fetch_endpoint("intervals", {"session_key": sk})
    if not intervals_df.empty:
        intervals_list.append(intervals_df)

    rc_df = fetch_endpoint("race_control", {"session_key": sk})
    if not rc_df.empty:
        race_control_list.append(rc_df)

    result_df = fetch_endpoint("session_result", {"session_key": sk})
    if not result_df.empty:
        session_result_list.append(result_df)

    drivers_df = fetch_endpoint("drivers", {"session_key": sk})
    if not drivers_df.empty:
        drivers_list.append(drivers_df)

laps = pd.concat(laps_list, ignore_index=True) if laps_list else pd.DataFrame()
pit = pd.concat(pit_list, ignore_index=True) if pit_list else pd.DataFrame()
intervals = pd.concat(intervals_list, ignore_index=True) if intervals_list else pd.DataFrame()
race_control = pd.concat(race_control_list, ignore_index=True) if race_control_list else pd.DataFrame()
session_result = pd.concat(session_result_list, ignore_index=True) if session_result_list else pd.DataFrame()
drivers = pd.concat(drivers_list, ignore_index=True) if drivers_list else pd.DataFrame()

print("\nDownloaded table sizes:")
for name, df in {
    "laps": laps,
    "pit": pit,
    "intervals": intervals,
    "race_control": race_control,
    "session_result": session_result,
    "drivers": drivers
}.items():
    print(f"{name}: {df.shape}")

# ----------------------------
# 3) Basic cleaning
# ----------------------------
if not laps.empty:
    for col in ["session_key", "meeting_key", "driver_number", "lap_number", "lap_duration", "st_speed"]:
        if col in laps.columns:
            laps[col] = safe_numeric(laps[col])

if not pit.empty:
    for col in ["session_key", "meeting_key", "driver_number", "lap_number", "lane_duration", "pit_duration", "stop_duration"]:
        if col in pit.columns:
            pit[col] = safe_numeric(pit[col])

    # prefer lane_duration; fallback to pit_duration if needed
    if "lane_duration" not in pit.columns and "pit_duration" in pit.columns:
        pit["lane_duration"] = pit["pit_duration"]
    elif "lane_duration" in pit.columns and "pit_duration" in pit.columns:
        pit["lane_duration"] = pit["lane_duration"].fillna(pit["pit_duration"])

if not intervals.empty:
    for col in ["session_key", "meeting_key", "driver_number"]:
        if col in intervals.columns:
            intervals[col] = safe_numeric(intervals[col])
    if "interval" in intervals.columns:
        intervals["interval_seconds"] = intervals["interval"].apply(parse_interval_value)
    if "gap_to_leader" in intervals.columns:
        intervals["gap_to_leader_seconds"] = intervals["gap_to_leader"].apply(parse_interval_value)

    # try to derive lap_number by merging with nearest known lap from laps if not present
    if "lap_number" not in intervals.columns:
        intervals["lap_number"] = np.nan

if not race_control.empty:
    for col in ["session_key", "meeting_key", "driver_number"]:
        if col in race_control.columns:
            race_control[col] = safe_numeric(race_control[col])

if not session_result.empty:
    for col in ["session_key", "meeting_key", "driver_number", "position", "points"]:
        if col in session_result.columns:
            session_result[col] = safe_numeric(session_result[col])

if not drivers.empty:
    for col in ["session_key", "meeting_key", "driver_number"]:
        if col in drivers.columns:
            drivers[col] = safe_numeric(drivers[col])

# merge driver/team info into results if needed
if not session_result.empty and not drivers.empty:
    driver_info_cols = [c for c in ["session_key", "driver_number", "full_name", "team_name", "name_acronym"] if c in drivers.columns]
    session_result = session_result.merge(
        drivers[driver_info_cols].drop_duplicates(),
        on=["session_key", "driver_number"],
        how="left"
    )

save_csv(sessions, "sessions_selected")
if not laps.empty: save_csv(laps, "laps_raw")
if not pit.empty: save_csv(pit, "pit_raw")
if not intervals.empty: save_csv(intervals, "intervals_raw")
if not race_control.empty: save_csv(race_control, "race_control_raw")
if not session_result.empty: save_csv(session_result, "session_result_raw")

# ----------------------------
# 4) Hypothesis 11
# Do top drivers exhibit lower lap time variance compared to lower-ranked drivers?
# ----------------------------
print("\n=== Hypothesis 11 ===")
h11_detail = pd.DataFrame()
h11_summary = pd.DataFrame()

if not laps.empty and not session_result.empty and {"lap_duration", "session_key", "driver_number"}.issubset(laps.columns):
    lap_stats = (
        laps.dropna(subset=["lap_duration", "session_key", "driver_number"])
            .groupby(["session_key", "driver_number"], as_index=False)
            .agg(
                lap_time_std=("lap_duration", "std"),
                lap_time_mean=("lap_duration", "mean"),
                lap_count=("lap_duration", "count")
            )
    )

    result_cols = [c for c in ["session_key", "driver_number", "position", "full_name", "team_name"] if c in session_result.columns]
    h11_detail = lap_stats.merge(
        session_result[result_cols].drop_duplicates(),
        on=["session_key", "driver_number"],
        how="inner"
    )

    # Remove drivers with too few laps for stable std
    h11_detail = h11_detail[h11_detail["lap_count"] >= 10].copy()

    if not h11_detail.empty:
        max_pos_by_race = h11_detail.groupby("session_key")["position"].transform("max")
        h11_detail["rank_group"] = np.where(
            h11_detail["position"] <= 5,
            "Top 5",
            np.where(h11_detail["position"] >= max_pos_by_race - 4, "Bottom 5", "Middle")
        )

        h11_summary = (
            h11_detail[h11_detail["rank_group"].isin(["Top 5", "Bottom 5"])]
            .groupby("rank_group", as_index=False)
            .agg(
                avg_lap_time_std=("lap_time_std", "mean"),
                median_lap_time_std=("lap_time_std", "median"),
                driver_count=("driver_number", "nunique")
            )
        )
        print(h11_summary)
        save_csv(h11_detail, "h11_driver_lap_variance_detail")
        save_csv(h11_summary, "h11_summary")

        plot_df = h11_detail[h11_detail["rank_group"].isin(["Top 5", "Bottom 5"])]
        fig, ax = plt.subplots(figsize=(6, 4))
        means = plot_df.groupby("rank_group")["lap_time_std"].mean().reindex(["Top 5", "Bottom 5"])
        means.plot(kind="bar", ax=ax)
        ax.set_title("H11: Average Lap Time Variance")
        ax.set_ylabel("Std. Dev. of Lap Time (seconds)")
        ax.set_xlabel("")
        save_plot(fig, "h11_bar_lap_variance")
else:
    print("Not enough data for H11")

# ----------------------------
# 5) Hypothesis 12
# Do teams with better pit stop efficiency achieve higher average finishing positions?
# ----------------------------
print("\n=== Hypothesis 12 ===")
h12_detail = pd.DataFrame()

if not pit.empty and not session_result.empty and "lane_duration" in pit.columns and "position" in session_result.columns:
    # build team finish position
    if "team_name" in session_result.columns:
        team_finish = (
            session_result.dropna(subset=["team_name", "position"])
            .groupby(["session_key", "team_name"], as_index=False)
            .agg(avg_finish_position=("position", "mean"))
        )

        pit_team = pit.merge(
            session_result[[c for c in ["session_key", "driver_number", "team_name"] if c in session_result.columns]].drop_duplicates(),
            on=["session_key", "driver_number"],
            how="left"
        )

        h12_detail = (
            pit_team.dropna(subset=["team_name", "lane_duration"])
            .groupby(["session_key", "team_name"], as_index=False)
            .agg(
                avg_lane_duration=("lane_duration", "mean"),
                median_lane_duration=("lane_duration", "median"),
                pit_stop_count=("lane_duration", "count")
            )
            .merge(team_finish, on=["session_key", "team_name"], how="inner")
        )

        corr = h12_detail["avg_lane_duration"].corr(h12_detail["avg_finish_position"])
        print(f"Correlation (avg pit lane duration vs avg finish position): {corr:.3f}")
        print(h12_detail.head())
        save_csv(h12_detail, "h12_team_pit_vs_finish")

        fig, ax = plt.subplots(figsize=(6, 4))
        ax.scatter(h12_detail["avg_lane_duration"], h12_detail["avg_finish_position"])
        ax.set_title("H12: Pit Efficiency vs Finish Position")
        ax.set_xlabel("Average Pit Lane Duration (seconds)")
        ax.set_ylabel("Average Finish Position")
        save_plot(fig, "h12_scatter_pit_vs_finish")
    else:
        print("team_name missing from session_result/drivers; cannot complete H12 cleanly")
else:
    print("Not enough data for H12")

# ----------------------------
# 6) Hypothesis 13
# Do races with more incidents exhibit greater variability in final results?
# ----------------------------
print("\n=== Hypothesis 13 ===")
h13_detail = pd.DataFrame()

if not race_control.empty and not session_result.empty and "position" in session_result.columns:
    # incident identification
    text_cols = [c for c in ["category", "message", "flag", "scope"] if c in race_control.columns]
    if text_cols:
        # combine available text columns into one searchable field
        race_control["incident_text"] = ""
        for c in text_cols:
            race_control["incident_text"] = race_control["incident_text"] + " " + race_control[c].astype(str).str.upper()

        incident_keywords = ["YELLOW", "SAFETY CAR", "COLLISION", "INCIDENT", "RED FLAG", "VSC"]
        pattern = "|".join(incident_keywords)

        incident_counts = (
            race_control[race_control["incident_text"].str.contains(pattern, na=False)]
            .groupby("session_key", as_index=False)
            .size()
            .rename(columns={"size": "incident_count"})
        )

        result_var = (
            session_result.dropna(subset=["position"])
            .groupby("session_key", as_index=False)
            .agg(
                finish_position_std=("position", "std"),
                field_size=("driver_number", "nunique")
            )
        )

        h13_detail = incident_counts.merge(result_var, on="session_key", how="inner")
        corr = h13_detail["incident_count"].corr(h13_detail["finish_position_std"])
        print(f"Correlation (incident count vs result variability): {corr:.3f}")
        print(h13_detail.head())
        save_csv(h13_detail, "h13_incidents_vs_result_variability")

        fig, ax = plt.subplots(figsize=(6, 4))
        ax.scatter(h13_detail["incident_count"], h13_detail["finish_position_std"])
        ax.set_title("H13: Incidents vs Result Variability")
        ax.set_xlabel("Incident Count")
        ax.set_ylabel("Std. Dev. of Finish Position")
        save_plot(fig, "h13_scatter_incidents_vs_variability")
    else:
        print("No usable text columns found in race_control")
else:
    print("Not enough data for H13")

# ----------------------------
# 7) Hypothesis 14
# Does lap time improve progressively due to decreasing fuel load?
# ----------------------------
print("\n=== Hypothesis 14 ===")
h14_detail = pd.DataFrame()

if not laps.empty and {"lap_duration", "lap_number"}.issubset(laps.columns):
    # filter out weird values and pit-out laps when possible
    h14_source = laps.dropna(subset=["lap_duration", "lap_number"]).copy()

    if "is_pit_out_lap" in h14_source.columns:
        h14_source = h14_source[h14_source["is_pit_out_lap"] != True].copy()

    h14_detail = (
        h14_source.groupby("lap_number", as_index=False)
        .agg(
            avg_lap_time=("lap_duration", "mean"),
            median_lap_time=("lap_duration", "median"),
            lap_count=("lap_duration", "count")
        )
        .sort_values("lap_number")
    )

    # early / middle / late summary
    q1 = h14_detail["lap_number"].quantile(0.33)
    q2 = h14_detail["lap_number"].quantile(0.66)

    early = h14_detail[h14_detail["lap_number"] <= q1]["avg_lap_time"].mean()
    middle = h14_detail[(h14_detail["lap_number"] > q1) & (h14_detail["lap_number"] <= q2)]["avg_lap_time"].mean()
    late = h14_detail[h14_detail["lap_number"] > q2]["avg_lap_time"].mean()

    print(f"Early avg lap time:  {early:.3f}")
    print(f"Middle avg lap time: {middle:.3f}")
    print(f"Late avg lap time:   {late:.3f}")
    save_csv(h14_detail, "h14_avg_lap_time_by_lap")

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(h14_detail["lap_number"], h14_detail["avg_lap_time"])
    ax.set_title("H14: Average Lap Time by Lap Number")
    ax.set_xlabel("Lap Number")
    ax.set_ylabel("Average Lap Time (seconds)")
    save_plot(fig, "h14_line_lap_time_trend")
else:
    print("Not enough data for H14")

# ----------------------------
# 8) Hypothesis 15
# Do time gaps between drivers widen as the race progresses?
# ----------------------------
print("\n=== Hypothesis 15 ===")
h15_detail = pd.DataFrame()

if not intervals.empty:
    # Prefer gap_to_leader because it exists clearly in docs
    metric_col = None
    if "gap_to_leader_seconds" in intervals.columns and intervals["gap_to_leader_seconds"].notna().any():
        metric_col = "gap_to_leader_seconds"
    elif "interval_seconds" in intervals.columns and intervals["interval_seconds"].notna().any():
        metric_col = "interval_seconds"

    if metric_col:
        # If intervals has no lap_number, approximate by time ordering inside each session
        h15_source = intervals.copy()

        if "lap_number" not in h15_source.columns or h15_source["lap_number"].isna().all():
            if "date" in h15_source.columns:
                h15_source["date"] = pd.to_datetime(h15_source["date"], errors="coerce")
                h15_source = h15_source.sort_values(["session_key", "date"])
                h15_source["race_progress_bin"] = (
                    h15_source.groupby("session_key").cumcount() + 1
                )
                progress_col = "race_progress_bin"
                xlabel = "Race Progress Bin"
            else:
                progress_col = None
                xlabel = None
        else:
            progress_col = "lap_number"
            xlabel = "Lap Number"

        if progress_col:
            h15_detail = (
                h15_source.dropna(subset=[metric_col, progress_col])
                .groupby(progress_col, as_index=False)
                .agg(
                    avg_gap=(metric_col, "mean"),
                    median_gap=(metric_col, "median"),
                    observation_count=(metric_col, "count")
                )
                .sort_values(progress_col)
            )

            q1 = h15_detail[progress_col].quantile(0.33)
            q2 = h15_detail[progress_col].quantile(0.66)

            early_gap = h15_detail[h15_detail[progress_col] <= q1]["avg_gap"].mean()
            late_gap = h15_detail[h15_detail[progress_col] > q2]["avg_gap"].mean()

            print(f"Using metric: {metric_col}")
            print(f"Early average gap: {early_gap:.3f}")
            print(f"Late average gap:  {late_gap:.3f}")
            print(f"Gap widening? {'Yes' if late_gap > early_gap else 'No'}")

            save_csv(h15_detail, "h15_gap_trend")

            fig, ax = plt.subplots(figsize=(8, 4))
            ax.plot(h15_detail[progress_col], h15_detail["avg_gap"])
            ax.set_title("H15: Gap Evolution Over Race Progress")
            ax.set_xlabel(xlabel)
            ax.set_ylabel("Average Gap (seconds)")
            save_plot(fig, "h15_line_gap_trend")
        else:
            print("Could not derive race progress for H15")
    else:
        print("No usable interval metric found")
else:
    print("Not enough data for H15")

# ----------------------------
# 9) Plain-English conclusion helper
# ----------------------------
print("\n=== Conclusions ===")

if not h11_summary.empty:
    top_std = h11_summary.loc[h11_summary["rank_group"] == "Top 5", "avg_lap_time_std"]
    bottom_std = h11_summary.loc[h11_summary["rank_group"] == "Bottom 5", "avg_lap_time_std"]
    if not top_std.empty and not bottom_std.empty:
        if float(top_std.iloc[0]) < float(bottom_std.iloc[0]):
            print("H11 supported: Top drivers showed lower lap time variance than lower-ranked drivers.")
        else:
            print("H11 not clearly supported: Top drivers did not show lower lap time variance.")

if not h12_detail.empty:
    corr = h12_detail["avg_lane_duration"].corr(h12_detail["avg_finish_position"])
    if pd.notna(corr) and corr > 0:
        print("H12 supported: Slower pit performance was associated with worse average finish positions.")
    else:
        print("H12 weak or unsupported: Pit efficiency alone did not strongly explain finishing position.")

if not h13_detail.empty:
    corr = h13_detail["incident_count"].corr(h13_detail["finish_position_std"])
    if pd.notna(corr) and corr > 0:
        print("H13 supported: More incidents were associated with greater variability in final results.")
    else:
        print("H13 weak or unsupported: More incidents did not clearly increase result variability.")

if not h14_detail.empty:
    if middle < early and (late >= middle):
        print("H14 supported in a non-linear way: lap times improved early/mid-race, then flattened or worsened later.")
    elif late < early:
        print("H14 supported: lap times generally improved as the race progressed.")
    else:
        print("H14 weak or unsupported: lap times did not show a clear improvement trend.")

if not h15_detail.empty:
    if late_gap > early_gap:
        print("H15 supported: time gaps widened as the race progressed.")
    else:
        print("H15 not clearly supported: time gaps did not widen over the race.")

print(f"\nDone. Check files in: {OUTPUT_DIR.resolve()}")