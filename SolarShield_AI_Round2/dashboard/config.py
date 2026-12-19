"""
config.py
---------
Settings, wording and styling for the dashboard. Change text or colours here,
not inside app.py.
"""
from __future__ import annotations

from src.data_preparation import (   # re-exported so app.py has one import point
    DATA_DIR, PROJECT_ROOT, RAW_FILENAME, PREPARED_FILENAME,
)
from src.visualizations import BG, PANEL, TEXT, ACCENT, COLORS

APP_TITLE = "SOLARSHIELD AI"
APP_SUBTITLE = "Geomagnetic Activity and Risk Monitoring Dashboard"

PAGES = [
    "1 \u00b7 Overview",
    "2 \u00b7 Solar Wind Monitoring",
    "3 \u00b7 Geomagnetic Activity",
    "4 \u00b7 Comparative Analysis",
    "5 \u00b7 Risk Monitoring",
    "6 \u00b7 Data & Methodology",
]

PLOT_CONFIG = {
    "displaylogo": False,
    "modeBarButtonsToRemove": ["lasso2d", "select2d"],
    "toImageButtonOptions": {"format": "png", "scale": 2},
}

HISTORICAL_BANNER = (
    "<b>Historical data only.</b> Every value in this dashboard comes from the Round 1 dataset "
    "(NASA OMNI, 2015\u20132025). It is <b>not</b> live space-weather data and the dashboard "
    "<b>does not forecast</b> future geomagnetic storms."
)

INTRO = (
    "SolarShield AI lets you explore 11 years of hourly solar-wind and geomagnetic measurements. "
    "You can follow how the solar wind and the interplanetary magnetic field changed over time, "
    "see when geomagnetic activity reached storm level (Kp \u2265 5), and compare conditions across "
    "Quiet, Elevated and Storm hours. All results describe the past; none is a prediction."
)

# Short plain-language notes shown under each chart (page 2 and 3)
EXPLAIN = {
    "solar_wind_speed": "Speed of the solar wind at the L1 point. Fast streams (roughly above 500 km/s) are common "
                        "in the Elevated and Storm hours of this dataset, but fast wind alone does not decide the activity level.",
    "proton_density": "Number of protons per cubic centimetre. It is strongly skewed: most hours are low, with brief spikes "
                      "(often when a disturbance passes). Use the log toggle to see the full range.",
    "imf_bz_gsm": "North\u2013south component of the interplanetary magnetic field (GSM). Southward (negative) Bz can link the solar wind "
                  "more strongly to Earth's magnetic field, especially when it is sustained for hours. A single negative hour does not "
                  "guarantee a storm \u2014 Bz is negative about half of the time in this data.",
    "magnetic_field": "Strength of the interplanetary magnetic field. Stronger fields accompany many disturbed periods, "
                      "but direction (Bz) also matters.",
    "flow_pressure": "Dynamic pressure of the solar wind. Sudden jumps compress Earth's magnetosphere; the log toggle helps with the wide range.",
    "proton_temperature": "Temperature of solar-wind protons. Values span two orders of magnitude, so the log toggle is useful.",
    "kp": "Kp is reported every 3 hours (0\u20139). The dashed line marks Kp = 5, the project's storm-level threshold. "
          "Red markers are hours at or above it.",
    "dst": "Dst (nT) measures the hourly strength of the ring current; more negative means stronger disturbance. "
           "The \u221250 and \u2212100 nT lines are reference levels on the Dst scale and are NOT the same as the Kp \u2265 5 rule.",
}

CATEGORY_RULES = [
    ("Quiet", "Kp < 3", "Background conditions"),
    ("Elevated", "3 \u2264 Kp < 5", "Active, below storm level"),
    ("Storm", "Kp \u2265 5", "Storm-level activity (project definition)"),
]

LIMITATIONS = [
    "**Descriptive, not predictive.** Nothing here forecasts future storms. No model, probability or risk score is computed.",
    "**Historical, not real-time.** The newest value is simply the last row of the CSV, not live data.",
    "**Kp categories are a project classification.** Quiet / Elevated / Storm are simple Kp cut-offs chosen for this project, "
    "not official NOAA scale levels.",
    "**Kp is 3-hourly.** The hourly table repeats each Kp value for 3 hours, so 'storm-level hours' are really whole 3-hour intervals "
    "counted hour by hour.",
    "**Kp is rounded.** kp_raw / 10 turns codes such as 23 into 2.3, although the underlying value is 2\u2154 (2.33).",
    "**Kp and Dst measure different things.** Kp \u2265 5 and Dst \u2264 \u221250/\u2212100 nT often differ in timing and do not always agree.",
    "**Contiguous storm-level periods are not independent storms.** They are runs of consecutive hours with Kp \u2265 5.",
    "**Correlation is not causation.** Heatmap values describe association in this sample only.",
    "**Missing data.** A small share of hours lack some solar-wind values (exact figures: Data & Methodology page). Gaps are shown as gaps; nothing is filled with zero.",
    "**Eleven years is short.** The window covers about one solar cycle, so it cannot support long-term trend claims.",
    "**Unusual values were kept.** Extreme readings can be real during storms; they were flagged, not verified against NASA source files here.",
]

CSS = f"""
<style>
.block-container {{ padding-top: 1.4rem; padding-bottom: 2rem; max-width: 1500px; }}
h1, h2, h3 {{ letter-spacing: 0.2px; }}
.brand {{ font-size: 1.35rem; font-weight: 800; letter-spacing: 2px; color: {ACCENT}; margin-bottom: 0; }}
.brand-sub {{ font-size: 0.8rem; color: #9FB0D9; margin-top: 0; }}
.hero-title {{ font-size: 2.1rem; font-weight: 800; letter-spacing: 3px; color: {TEXT}; margin: 0; }}
.hero-sub {{ font-size: 1.1rem; color: {ACCENT}; margin: 0 0 0.6rem 0; }}
.banner {{ background: rgba(255,191,60,0.10); border: 1px solid rgba(255,191,60,0.45); color: #FFE3A3;
           padding: 0.6rem 0.9rem; border-radius: 8px; font-size: 0.9rem; margin: 0.4rem 0 1rem 0; }}
.kpi {{ background: {PANEL}; border-radius: 10px; padding: 0.75rem 0.9rem; min-height: 96px;
        border: 1px solid rgba(160,174,208,0.18); margin-bottom: 0.5rem; }}
.kpi-label {{ font-size: 0.72rem; text-transform: uppercase; letter-spacing: 1px; color: #9FB0D9; }}
.kpi-value {{ font-size: 1.55rem; font-weight: 700; color: {TEXT}; line-height: 1.25; }}
.kpi-sub {{ font-size: 0.74rem; color: #8F9FC8; }}
.badge {{ display: inline-block; padding: 0.15rem 0.7rem; border-radius: 999px; font-weight: 700; color: #0B1226; }}
.section-label {{ font-size: 0.8rem; text-transform: uppercase; letter-spacing: 1.5px; color: #9FB0D9; margin: 0.8rem 0 0.3rem 0; }}
.note {{ font-size: 0.85rem; color: #AEBBE0; }}
</style>
"""
