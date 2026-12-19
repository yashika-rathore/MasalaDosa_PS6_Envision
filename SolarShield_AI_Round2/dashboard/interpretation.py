"""
interpretation.py
-----------------
Turns numbers into short, careful sentences for the Risk Monitoring page and the
Comparative Analysis page. All sentences are DESCRIPTIVE: they state what was
observed in the historical data and never predict anything.
"""
from __future__ import annotations

import pandas as pd

from src.data_preparation import VARIABLE_INFO
from src.event_analysis import top_correlations


def _fmt(value, unit: str, digits: int = 1) -> str:
    if value is None or pd.isna(value):
        return "no value recorded"
    return f"{value:,.{digits}f} {unit}".strip()


def _percentile_text(series: pd.Series, value: float) -> str:
    s = series.dropna()
    if s.empty or pd.isna(value):
        return ""
    share = 100 * float((s < value).mean())
    return f"higher than {share:.0f}% of all hours in the dataset (median {s.median():,.1f})"


def category_meaning(category: str) -> str:
    return {
        "Quiet": "Kp is below 3: background conditions.",
        "Elevated": "Kp is from 3 up to (but not including) 5: active, below storm level.",
        "Storm": "Kp is 5 or higher: storm-level activity by the project's definition.",
    }.get(category, "Kp is not available for this hour.")


def dst_meaning(dst: float) -> str:
    if pd.isna(dst):
        return "no Dst value recorded."
    if dst <= -100:
        return "at or below the \u2212100 nT reference level (strong depression of the Dst index)."
    if dst <= -50:
        return "at or below the \u221250 nT reference level but above \u2212100 nT."
    return "above the \u221250 nT reference level."


def describe_observation(df: pd.DataFrame, row: pd.Series, window_hours: int = 24) -> list[str]:
    """Plain-language bullets for one hourly observation."""
    t = row["timestamp"]
    lines = []
    block = t.floor("3h")
    lines.append(
        f"**Kp {row['kp']:.1f}** (3-hour interval starting {block:%H:%M} UTC) \u2192 **{row['activity_category']}**. "
        + category_meaning(str(row["activity_category"]))
        if pd.notna(row["kp"]) else "**Kp:** no value recorded for this hour."
    )
    lines.append(f"**Dst {_fmt(row['dst'], 'nT', 0)}** is " + dst_meaning(row["dst"])
                 + " Dst is a separate index from Kp.")

    speed = row["solar_wind_speed"]
    if pd.notna(speed):
        lines.append(f"**Solar wind speed {speed:,.0f} km/s**, " + _percentile_text(df["solar_wind_speed"], speed) + ".")
    else:
        lines.append("**Solar wind speed:** no value recorded for this hour.")

    bz = row["imf_bz_gsm"]
    window = df[(df["timestamp"] > t - pd.Timedelta(hours=window_hours)) & (df["timestamp"] <= t)]
    bz_window = window["imf_bz_gsm"].dropna()
    if pd.notna(bz):
        direction = "southward (negative)" if bz < 0 else "northward (positive or zero)"
        extra = ""
        if len(bz_window):
            extra = (f" In the previous {window_hours} hours, {int((bz_window < 0).sum())} of {len(bz_window)} valid hours were "
                     f"southward and the lowest value was {bz_window.min():.1f} nT.")
        lines.append(f"**IMF Bz {bz:.1f} nT** is {direction}." + extra
                     + " Southward Bz can support stronger coupling when sustained, but one reading does not indicate a storm.")
    else:
        lines.append("**IMF Bz:** no value recorded for this hour.")

    others = [
        ("proton_density", "Proton density"), ("magnetic_field", "Magnetic field"),
        ("flow_pressure", "Flow pressure"), ("proton_temperature", "Proton temperature"),
    ]
    parts = []
    for col, label in others:
        info = VARIABLE_INFO[col]
        val = row[col]
        if pd.isna(val):
            parts.append(f"{label}: no value recorded")
        else:
            digits = 0 if col == "proton_temperature" else 1
            parts.append(f"{label} {val:,.{digits}f} {info['unit']} ({_percentile_text(df[col], val)})")
    lines.append("**Other measurements:** " + "; ".join(parts) + ".")

    if len(window):
        lines.append(f"**Previous {window_hours} h context:** highest Kp {window['kp'].max():.1f}, "
                     f"lowest Dst {window['dst'].min():.0f} nT.")
    return lines


def category_observations(summary: pd.DataFrame, corr: pd.DataFrame | None) -> list[str]:
    """Bullets comparing medians across categories, built from the selected data."""
    out = []
    for var in ["solar_wind_speed", "imf_bz_gsm", "proton_density", "magnetic_field", "flow_pressure", "dst"]:
        sub = summary[summary["variable"] == var].dropna(subset=["median"])
        sub = sub[sub["valid_values"] > 0]
        if sub.empty:
            continue
        info = VARIABLE_INFO[var]
        vals = " \u00b7 ".join(f"{r.activity_category} {r.median:,.1f}" for r in sub.itertuples())
        medians = list(sub["median"])
        trend = ""
        if len(medians) >= 3:
            if medians == sorted(medians):
                trend = " (rises from Quiet to Storm)"
            elif medians == sorted(medians, reverse=True):
                trend = " (falls from Quiet to Storm)"
        out.append(f"**{info['label']}** median ({info['unit']}): {vals}{trend}.")
    if corr is not None and not corr.empty:
        for target, label in (("kp", "Kp"), ("dst", "Dst")):
            tops = top_correlations(corr, target, 3)
            if tops:
                txt = "; ".join(f"{VARIABLE_INFO[c]['label']} (r = {v:+.2f})" for c, v in tops)
                out.append(f"Strongest correlations with **{label}** in this selection: {txt}.")
    out.append("These differences describe the selected hours only. They do not show that one variable causes another.")
    return out
