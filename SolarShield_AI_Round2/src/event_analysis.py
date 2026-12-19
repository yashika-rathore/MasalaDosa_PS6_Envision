"""
event_analysis.py
-----------------
Finds "contiguous storm-level periods" (runs of consecutive hours with Kp >= 5)
and builds yearly and per-category summaries.

IMPORTANT: these periods are a descriptive grouping of the hourly table.
They are NOT independently identified physical geomagnetic storms.
Kp is published every 3 hours, so every period is made of whole 3-hour blocks.
"""
from __future__ import annotations

import pandas as pd

from .data_preparation import (
    CATEGORY_ORDER, DST_INTENSE_NT, DST_MODERATE_NT, KP_RAW_STORM, MEASUREMENT_COLUMNS,
)

EVENT_COLUMNS = [
    "period_id", "start_utc", "end_utc", "year", "storm_level_hours", "kp_3h_intervals",
    "max_kp", "min_dst_nT", "min_dst_time_utc", "max_solar_wind_speed_kms", "min_imf_bz_nT",
]


def find_storm_periods(df: pd.DataFrame) -> pd.DataFrame:
    """Group consecutive hourly rows with Kp >= 5 into periods."""
    cols = ["timestamp", "kp_raw", "kp", "dst", "solar_wind_speed", "imf_bz_gsm"]
    d = df[cols].sort_values("timestamp").reset_index(drop=True)
    if d.empty:
        return pd.DataFrame(columns=EVENT_COLUMNS)

    is_storm = d["kp_raw"] >= KP_RAW_STORM
    # A new period starts on a storm row when the previous row was not storm,
    # or when there is a time gap (the previous row is not exactly 1 hour earlier).
    consecutive = d["timestamp"].diff() == pd.Timedelta(hours=1)
    prev_storm = is_storm.shift(fill_value=False)
    starts = is_storm & ~(prev_storm & consecutive)
    group_id = starts.cumsum()

    records = []
    for _, g in d[is_storm].groupby(group_id[is_storm]):
        dst_valid = g["dst"].dropna()
        min_dst_time = g.loc[dst_valid.idxmin(), "timestamp"] if not dst_valid.empty else pd.NaT
        records.append({
            "start_utc": g["timestamp"].min(),
            "end_utc": g["timestamp"].max(),
            "year": int(g["timestamp"].min().year),
            "storm_level_hours": int(len(g)),
            "kp_3h_intervals": int(g["timestamp"].dt.floor("3h").nunique()),
            "max_kp": float(g["kp"].max()),
            "min_dst_nT": float(dst_valid.min()) if not dst_valid.empty else float("nan"),
            "min_dst_time_utc": min_dst_time,
            "max_solar_wind_speed_kms": round(float(g["solar_wind_speed"].max()), 1) if g["solar_wind_speed"].notna().any() else float("nan"),
            "min_imf_bz_nT": round(float(g["imf_bz_gsm"].min()), 2) if g["imf_bz_gsm"].notna().any() else float("nan"),
        })
    events = pd.DataFrame(records)
    if events.empty:
        return pd.DataFrame(columns=EVENT_COLUMNS)
    events.insert(0, "period_id", range(1, len(events) + 1))
    return events[EVENT_COLUMNS]


def events_overlapping(events: pd.DataFrame, start_utc, end_utc) -> pd.DataFrame:
    """Keep periods that overlap the time window [start_utc, end_utc]."""
    if events.empty:
        return events
    keep = (events["end_utc"] >= start_utc) & (events["start_utc"] <= end_utc)
    return events.loc[keep].reset_index(drop=True)


def yearly_activity_summary(df: pd.DataFrame, events: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per calendar year, using only values actually observed."""
    if events is None:
        events = find_storm_periods(df)
    g = df.groupby("year")
    out = pd.DataFrame({
        "observed_hours": g.size(),
        "storm_level_hours": g["kp_raw"].apply(lambda s: int((s >= KP_RAW_STORM).sum())),
        "elevated_hours": g["activity_category"].apply(lambda s: int((s == "Elevated").sum())),
        "quiet_hours": g["activity_category"].apply(lambda s: int((s == "Quiet").sum())),
        "mean_kp": g["kp"].mean().round(3),
        "max_kp": g["kp"].max(),
        "min_dst_nT": g["dst"].min(),
        "mean_dst_nT": g["dst"].mean().round(2),
        "hours_dst_le_minus50": g["dst"].apply(lambda s: int((s <= DST_MODERATE_NT).sum())),
        "hours_dst_le_minus100": g["dst"].apply(lambda s: int((s <= DST_INTENSE_NT).sum())),
        "mean_solar_wind_speed_kms": g["solar_wind_speed"].mean().round(1),
        "mean_imf_bz_nT": g["imf_bz_gsm"].mean().round(3),
    })
    out["storm_level_pct"] = (100 * out["storm_level_hours"] / out["observed_hours"]).round(2)
    if events.empty:
        out["storm_level_periods_started"] = 0
        out["longest_period_hours"] = 0
    else:
        out["storm_level_periods_started"] = events.groupby("year").size().reindex(out.index, fill_value=0)
        out["longest_period_hours"] = events.groupby("year")["storm_level_hours"].max().reindex(out.index, fill_value=0)
    out["rank_by_storm_level_hours"] = out["storm_level_hours"].rank(ascending=False, method="min").astype(int)
    out = out.reset_index().rename(columns={"year": "year"})
    return out


def category_feature_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Median, mean, quartiles and counts of each variable for every activity category."""
    variables = MEASUREMENT_COLUMNS + ["dst"]
    rows = []
    for cat in CATEGORY_ORDER:
        sub = df[df["activity_category"] == cat]
        for var in variables:
            s = sub[var].dropna()
            rows.append({
                "activity_category": cat, "variable": var,
                "hours_in_category": int(len(sub)), "valid_values": int(len(s)),
                "median": round(float(s.median()), 3) if len(s) else None,
                "mean": round(float(s.mean()), 3) if len(s) else None,
                "q1": round(float(s.quantile(0.25)), 3) if len(s) else None,
                "q3": round(float(s.quantile(0.75)), 3) if len(s) else None,
            })
    return pd.DataFrame(rows)


def correlation_matrix(df: pd.DataFrame, method: str = "pearson") -> pd.DataFrame:
    """Pairwise-complete correlations between the main numeric variables."""
    cols = MEASUREMENT_COLUMNS + ["kp", "dst"]
    return df[cols].corr(method=method)


def top_correlations(corr: pd.DataFrame, target: str, n: int = 3) -> list[tuple[str, float]]:
    """The n variables most strongly correlated (by absolute value) with `target`."""
    s = corr[target].drop(labels=[target]).dropna()
    s = s.reindex(s.abs().sort_values(ascending=False).index).head(n)
    return [(name, float(val)) for name, val in s.items()]
