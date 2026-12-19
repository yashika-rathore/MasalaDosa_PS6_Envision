"""
data_preparation.py
-------------------
Loads the Round 1 CSV and turns it into a clean, analysis-ready table.

What this file does (every step is documented, nothing is hidden):
  1. Parses timestamps as UTC and sorts the rows in time order.
  2. Drops exact duplicate timestamps (keeps the first one) and counts them.
  3. Converts measurement columns to numbers. Missing values stay missing (NaN).
     We NEVER replace missing measurements with zero.
  4. Converts kp_raw to the real Kp:  Kp = kp_raw / 10.
  5. Adds an activity category from Kp:
        Quiet    : Kp < 3
        Elevated : 3 <= Kp < 5
        Storm    : Kp >= 5
  6. Checks the Round 1 'storm' label against the rule Kp >= 5.
  7. Adds a Dst intensity level (a SEPARATE scale from the Kp categories).

The original CSV is only read. It is never modified or overwritten.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------
# Paths (all relative to the project folder, so the project can be moved)
# --------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
DOCS_DIR = PROJECT_ROOT / "docs"

RAW_FILENAME = "SolarShield_Master_2015_2025.csv"
PREPARED_FILENAME = "SolarShield_prepared_2015_2025.csv"

# --------------------------------------------------------------------------
# Scientific conventions used by the project
# --------------------------------------------------------------------------
KP_RAW_STORM = 50       # kp_raw >= 50  <=>  Kp >= 5   (storm-level, project definition)
KP_RAW_ELEVATED = 30    # kp_raw >= 30  <=>  Kp >= 3
DST_MODERATE_NT = -50   # reference level: Dst <= -50 nT
DST_INTENSE_NT = -100   # reference level: Dst <= -100 nT

CATEGORY_ORDER = ["Quiet", "Elevated", "Storm"]
DST_LEVEL_LABELS = {
    "above_50": "Above -50 nT",
    "50_to_100": "-50 to -100 nT",
    "100_or_lower": "-100 nT or lower",
}

MEASUREMENT_COLUMNS = [
    "solar_wind_speed",
    "proton_density",
    "imf_bz_gsm",
    "magnetic_field",
    "flow_pressure",
    "proton_temperature",
]
NUMERIC_COLUMNS = MEASUREMENT_COLUMNS + ["kp_raw", "dst", "storm"]
REQUIRED_COLUMNS = ["timestamp"] + NUMERIC_COLUMNS
DERIVED_COLUMNS = [
    "kp", "activity_category", "dst_level", "storm_from_kp", "storm_label_matches_kp",
]

# Display names and units for every variable (used in charts and tables)
VARIABLE_INFO = {
    "solar_wind_speed":   {"label": "Solar wind speed",        "unit": "km/s"},
    "proton_density":     {"label": "Proton density",          "unit": "cm\u207b\u00b3"},
    "imf_bz_gsm":         {"label": "IMF Bz (GSM)",            "unit": "nT"},
    "magnetic_field":     {"label": "Magnetic field magnitude", "unit": "nT"},
    "flow_pressure":      {"label": "Flow pressure",           "unit": "nPa"},
    "proton_temperature": {"label": "Proton temperature",      "unit": "K"},
    "kp":                 {"label": "Kp index",                "unit": ""},
    "dst":                {"label": "Dst index",               "unit": "nT"},
}


class DataFormatError(Exception):
    """Raised when the CSV does not have the columns the project needs."""


def file_sha256(path: Path) -> str:
    """Fingerprint of a file; lets us prove the original CSV was not changed."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def prepare_dataset(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Clean and enrich the raw table. Returns (prepared_table, processing_log)."""
    missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing:
        raise DataFormatError(
            "The CSV is missing required column(s): " + ", ".join(missing)
            + ". Expected columns: " + ", ".join(REQUIRED_COLUMNS) + "."
        )

    log: dict = {"rows_in": int(len(raw)), "columns_in": list(raw.columns)}
    df = raw.drop(columns=[c for c in DERIVED_COLUMNS if c in raw.columns]).copy()

    # 1. Timestamps -> UTC ------------------------------------------------
    ts_text = df["timestamp"].astype(str)
    log["all_timestamps_carry_utc_marker"] = bool(
        ts_text.str.endswith(("+00:00", "Z")).all()
    )
    parsed = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    bad = parsed.isna()
    log["unparseable_timestamps_dropped"] = int(bad.sum())
    df["timestamp"] = parsed
    df = df.loc[~bad]

    # 2. Order and duplicates ----------------------------------------------
    log["input_was_sorted"] = bool(df["timestamp"].is_monotonic_increasing)
    df = df.sort_values("timestamp", kind="mergesort")
    dup = df.duplicated("timestamp", keep="first")
    log["duplicate_timestamps_dropped"] = int(dup.sum())
    df = df.loc[~dup].reset_index(drop=True)

    # 3. Numeric conversion (missing stays missing) --------------------------
    coerced = {}
    for col in NUMERIC_COLUMNS:
        was_missing = df[col].isna()
        df[col] = pd.to_numeric(df[col], errors="coerce")
        coerced[col] = int((df[col].isna() & ~was_missing).sum())
    log["non_numeric_values_turned_missing"] = coerced

    # 4. Kp conversion --------------------------------------------------------
    df["kp"] = df["kp_raw"] / 10.0

    # 5. Activity category (uses the integer raw code to avoid float rounding) -
    kp_raw = df["kp_raw"]
    category = np.select(
        [kp_raw >= KP_RAW_STORM, kp_raw >= KP_RAW_ELEVATED, kp_raw < KP_RAW_ELEVATED],
        ["Storm", "Elevated", "Quiet"],
        default="Unclassified",
    )
    categories = CATEGORY_ORDER + (["Unclassified"] if (category == "Unclassified").any() else [])
    df["activity_category"] = pd.Categorical(category, categories=categories, ordered=True)

    # 6. Dst intensity level (separate from Kp categories) ----------------------
    dst = df["dst"]
    level = np.select(
        [dst <= DST_INTENSE_NT, dst <= DST_MODERATE_NT, dst > DST_MODERATE_NT],
        [DST_LEVEL_LABELS["100_or_lower"], DST_LEVEL_LABELS["50_to_100"], DST_LEVEL_LABELS["above_50"]],
        default="Unknown",
    )
    df["dst_level"] = level

    # 7. Check the Round 1 storm label against Kp >= 5 ---------------------------
    df["storm_from_kp"] = (kp_raw >= KP_RAW_STORM).astype(int)
    df["storm_label_matches_kp"] = df["storm"] == df["storm_from_kp"]

    # 8. Year (recomputed from the timestamp; compare with the supplied column) ---
    year_from_ts = df["timestamp"].dt.year
    if "year" in df.columns:
        log["year_column_mismatches"] = int((pd.to_numeric(df["year"], errors="coerce") != year_from_ts).sum())
    else:
        log["year_column_mismatches"] = None
    df["year"] = year_from_ts

    ordered = (
        ["timestamp", "year"] + MEASUREMENT_COLUMNS
        + ["kp_raw", "kp", "dst", "activity_category", "dst_level",
           "storm", "storm_from_kp", "storm_label_matches_kp"]
    )
    extras = [c for c in df.columns if c not in ordered]
    log["extra_columns_kept"] = extras
    df = df[ordered + extras]
    log["rows_out"] = int(len(df))
    return df, log


def find_dataset_path() -> Path | None:
    """Look for the CSV in the places described in data/README_DATA.md."""
    # The ORIGINAL file is preferred so that results never depend on a derived file.
    candidates = [
        DATA_DIR / RAW_FILENAME,
        PROJECT_ROOT / RAW_FILENAME,
        DATA_DIR / PREPARED_FILENAME,
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


def load_dataset(path: Path | str | None = None) -> tuple[pd.DataFrame, dict]:
    """Read a CSV (raw or prepared) and return (prepared_table, processing_log)."""
    if path is None:
        path = find_dataset_path()
    if path is None:
        raise FileNotFoundError(
            f"Could not find the dataset. Place {RAW_FILENAME} inside the 'data' folder: {DATA_DIR}"
        )
    raw = pd.read_csv(path)
    return prepare_dataset(raw)


def save_prepared(df: pd.DataFrame, path: Path | None = None) -> Path:
    """Write the prepared table to a NEW file (never over the original CSV)."""
    path = Path(path) if path else DATA_DIR / PREPARED_FILENAME
    if path.name == RAW_FILENAME:
        raise ValueError("Refusing to overwrite the original dataset file.")
    out = df.copy()
    out["timestamp"] = out["timestamp"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    out.to_csv(path, index=False)
    return path
