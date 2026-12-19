"""
data_validation.py
------------------
Builds the data-quality report. These functions only INSPECT the data;
they never delete or change any observation (outliers are counted, not removed).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data_preparation import (
    CATEGORY_ORDER, KP_RAW_STORM, MEASUREMENT_COLUMNS, REQUIRED_COLUMNS, VARIABLE_INFO,
)

# The 28 official OMNI Kp codes (Kp x 10, rounded: thirds such as 2.33 -> 23)
VALID_KP_RAW_CODES = {0, 3, 7, 10, 13, 17, 20, 23, 27, 30, 33, 37, 40, 43, 47,
                      50, 53, 57, 60, 63, 67, 70, 73, 77, 80, 83, 87, 90}

# Figures quoted in the project brief (used ONLY to compare, never to calculate)
BRIEF_REPORTED = {"rows": 96432, "storm_hours": 2232, "storm_pct": 2.31, "dst_min": -406}


def longest_run(mask: pd.Series) -> tuple[int, int]:
    """Return (number_of_runs, longest_run_length) of consecutive True values."""
    if not mask.any():
        return 0, 0
    groups = (mask != mask.shift()).cumsum()
    sizes = mask.groupby(groups).agg(["first", "size"])
    runs = sizes[sizes["first"]]["size"]
    return int(len(runs)), int(runs.max())


def missing_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for col in MEASUREMENT_COLUMNS + ["kp_raw", "dst"]:
        miss = df[col].isna()
        n_runs, longest = longest_run(miss)
        rows.append({
            "column": col,
            "unit": VARIABLE_INFO.get(col, {}).get("unit", ""),
            "missing_count": int(miss.sum()),
            "missing_pct": round(100 * miss.mean(), 3),
            "number_of_missing_stretches": n_runs,
            "longest_missing_stretch_hours": longest,
        })
    return pd.DataFrame(rows)


def outlier_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Count unusual values with the IQR rule. Nothing is removed."""
    rows = []
    active = df["activity_category"].isin(["Elevated", "Storm"])
    for col in MEASUREMENT_COLUMNS + ["dst"]:
        s = df[col].dropna()
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        lo15, hi15 = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        lo3, hi3 = q1 - 3 * iqr, q3 + 3 * iqr
        beyond15 = (df[col] < lo15) | (df[col] > hi15)
        beyond3 = (df[col] < lo3) | (df[col] > hi3)
        rows.append({
            "column": col,
            "unit": VARIABLE_INFO[col]["unit"],
            "min": round(float(s.min()), 3),
            "max": round(float(s.max()), 3),
            "q1": round(float(q1), 3),
            "q3": round(float(q3), 3),
            "beyond_1.5_IQR_count": int(beyond15.sum()),
            "beyond_3_IQR_count": int(beyond3.sum()),
            "pct_of_3_IQR_values_in_Elevated_or_Storm": (
                round(100 * float(active[beyond3].mean()), 1) if beyond3.any() else None
            ),
            "treatment": "kept (flagged only)",
        })
    return pd.DataFrame(rows)


def build_quality_report(df: pd.DataFrame, log: dict) -> pd.DataFrame:
    """One row per check: what was checked, what we found, and PASS/INFO/WARN/FAIL."""
    rows: list[dict] = []

    def add(group, check, result, status, detail=""):
        rows.append({"group": group, "check": check, "result": result,
                     "status": status, "detail": detail})

    # ---- Structure ---------------------------------------------------------
    present = [c for c in REQUIRED_COLUMNS if c in log["columns_in"]]
    add("Structure", "Required columns present", f"{len(present)}/{len(REQUIRED_COLUMNS)}",
        "PASS" if len(present) == len(REQUIRED_COLUMNS) else "FAIL")
    add("Structure", "Columns in the original CSV", len(log["columns_in"]), "INFO",
        ", ".join(log["columns_in"]))

    # ---- Time axis ---------------------------------------------------------
    ts = df["timestamp"]
    add("Time", "Rows in the original CSV", log["rows_in"], "INFO")
    add("Time", "First timestamp (UTC)", str(ts.min()), "INFO")
    add("Time", "Last timestamp (UTC)", str(ts.max()), "INFO")
    add("Time", "Timestamps carry a UTC marker", log["all_timestamps_carry_utc_marker"],
        "PASS" if log["all_timestamps_carry_utc_marker"] else "WARN",
        "Every timestamp in the CSV ends in +00:00 (UTC).")
    add("Time", "Unparseable timestamps", log["unparseable_timestamps_dropped"],
        "PASS" if log["unparseable_timestamps_dropped"] == 0 else "WARN")
    add("Time", "Duplicate timestamps", log["duplicate_timestamps_dropped"],
        "PASS" if log["duplicate_timestamps_dropped"] == 0 else "WARN",
        "Duplicates would be dropped (first kept).")
    add("Time", "Rows already in chronological order", log["input_was_sorted"],
        "PASS" if log["input_was_sorted"] else "INFO")
    steps = ts.diff().dropna()
    one_hour = pd.Timedelta(hours=1)
    expected_rows = int((ts.max() - ts.min()) / one_hour) + 1
    add("Time", "Expected hourly rows for this date range", expected_rows, "INFO")
    add("Time", "Rows present", len(df), "PASS" if len(df) == expected_rows else "WARN")
    add("Time", "Time steps that are not exactly 1 hour", int((steps != one_hour).sum()),
        "PASS" if (steps != one_hour).sum() == 0 else "WARN",
        f"Largest gap between rows: {steps.max()}")
    add("Time", "'year' column agrees with timestamp", log["year_column_mismatches"],
        "PASS" if log["year_column_mismatches"] in (0, None) else "WARN",
        "Number of rows where they disagree.")

    # ---- Kp ----------------------------------------------------------------
    raw_codes = df["kp_raw"].dropna()
    bad_codes = int((~raw_codes.round().astype(int).isin(VALID_KP_RAW_CODES)).sum())
    add("Kp", "kp_raw values that are not valid OMNI Kp codes", bad_codes,
        "PASS" if bad_codes == 0 else "WARN", "Valid codes are 0, 3, 7, 10 ... 87, 90.")
    add("Kp", "Kp range after dividing by 10", f"{df['kp'].min():.1f} to {df['kp'].max():.1f}",
        "PASS" if df["kp"].between(0, 9).all() else "WARN", "Kp scale runs 0 to 9.")
    thirds = np.round(df["kp"] * 3) / 3
    add("Kp", "Largest difference between kp_raw/10 and exact thirds",
        round(float((df["kp"] - thirds).abs().max()), 4), "INFO",
        "kp_raw/10 is the project convention. Codes such as 23 stand for 2+ (2.33), so 2.3 is a rounded value.")
    block = df["timestamp"].dt.floor("3h")
    inconsistent = int((df.groupby(block)["kp_raw"].nunique() > 1).sum())
    add("Kp", "3-hour blocks containing more than one Kp value", inconsistent,
        "PASS" if inconsistent == 0 else "WARN",
        "Kp is published every 3 hours; the hourly table repeats the same value.")
    add("Kp", "Distinct 3-hour Kp intervals", int(block.nunique()), "INFO")

    # ---- Storm label -------------------------------------------------------
    mism = int((~df["storm_label_matches_kp"]).sum())
    add("Storm label", "Rows where 'storm' disagrees with Kp >= 5", mism,
        "PASS" if mism == 0 else "FAIL")
    add("Storm label", "Rows with storm = 1", int((df["storm"] == 1).sum()), "INFO")
    add("Storm label", "Rows with Kp >= 5 (recomputed)", int((df["kp_raw"] >= KP_RAW_STORM).sum()), "INFO")

    # ---- Missing data ------------------------------------------------------
    total_missing = int(df[MEASUREMENT_COLUMNS + ["kp_raw", "dst"]].isna().sum().sum())
    add("Missing data", "Total missing cells in measurement columns", total_missing, "INFO",
        "See missing_values_summary.csv. Missing values are left empty, never replaced with 0.")
    complete = int(df[MEASUREMENT_COLUMNS + ["kp_raw", "dst"]].notna().all(axis=1).sum())
    add("Missing data", "Rows with every measurement present", complete, "INFO",
        f"{100 * complete / len(df):.2f}% of rows")

    # ---- Dst / extremes ----------------------------------------------------
    add("Dst", "Dst range (nT)", f"{df['dst'].min():.0f} to {df['dst'].max():.0f}", "INFO")
    add("Dst", "Hours with Dst <= -50 nT", int((df["dst"] <= -50).sum()), "INFO")
    add("Dst", "Hours with Dst <= -100 nT", int((df["dst"] <= -100).sum()), "INFO")
    add("Outliers", "Unusual values", "flagged, not removed", "INFO",
        "See outlier_summary.csv. Extreme values can be real during storms.")

    # ---- Category counts ---------------------------------------------------
    counts = df["activity_category"].value_counts()
    for cat in CATEGORY_ORDER:
        n = int(counts.get(cat, 0))
        add("Categories", f"Hours classified {cat}", n, "INFO", f"{100 * n / len(df):.2f}%")

    # ---- Comparison with figures quoted in the brief --------------------------
    storm_hours = int((df["kp_raw"] >= KP_RAW_STORM).sum())
    recomputed = {
        "rows": len(df),
        "storm_hours": storm_hours,
        "storm_pct": round(100 * storm_hours / len(df), 2),
        "dst_min": int(df["dst"].min()),
    }
    for key, value in BRIEF_REPORTED.items():
        add("Round 1 comparison", f"{key}: recomputed vs figure quoted in the brief",
            f"{recomputed[key]} vs {value}", "PASS" if recomputed[key] == value else "WARN",
            "Recomputed from the CSV. The brief's figure is only a cross-check.")
    return pd.DataFrame(rows)
