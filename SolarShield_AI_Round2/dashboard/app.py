"""
SolarShield AI - Geomagnetic Activity and Risk Monitoring Dashboard (Streamlit)

Run from the project folder with:
    python -m streamlit run dashboard/app.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Make "src" and "dashboard" importable no matter where the command is run from.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st

from dashboard import config as cfg
from dashboard.interpretation import category_observations, describe_observation
from src import data_preparation as prep
from src import visualizations as viz
from src.data_validation import build_quality_report, missing_summary, outlier_summary
from src.event_analysis import (
    category_feature_summary, correlation_matrix, events_overlapping, find_storm_periods,
    yearly_activity_summary,
)

st.set_page_config(page_title="SolarShield AI", page_icon="\u2600\ufe0f", layout="wide",
                   initial_sidebar_state="expanded")
st.markdown(cfg.CSS, unsafe_allow_html=True)

CATEGORIES = prep.CATEGORY_ORDER


# ==========================================================================
# Data loading (cached so the CSV is only processed once)
# ==========================================================================
@st.cache_data(show_spinner="Loading and checking the dataset ...")
def load_everything(path_str: str, modified: float) -> dict:
    df, log = prep.load_dataset(path_str)
    events = find_storm_periods(df)
    return {
        "df": df, "log": log, "events": events,
        "quality": build_quality_report(df, log),
        "missing_all": missing_summary(df),
        "outliers": outlier_summary(df),
    }


def show_missing_file_help() -> None:
    st.error("Dataset not found.")
    st.markdown(
        f"The dashboard needs the Round 1 CSV named **`{cfg.RAW_FILENAME}`**.\n\n"
        f"1. Copy the file into this folder: `{cfg.DATA_DIR}`\n"
        "2. Press **R** in this browser tab (or refresh the page).\n\n"
        "See `data/README_DATA.md` for details."
    )


dataset_path = prep.find_dataset_path()
if dataset_path is None:
    show_missing_file_help()
    st.stop()
try:
    bundle = load_everything(str(dataset_path), os.path.getmtime(dataset_path))
except prep.DataFormatError as exc:
    st.error(f"The CSV was found but its format is not what the dashboard expects.\n\n{exc}")
    st.stop()
except Exception as exc:   # unexpected problem: show it plainly instead of a crash page
    st.error(f"Could not load the dataset: {exc}")
    st.stop()

df: pd.DataFrame = bundle["df"]
events_all: pd.DataFrame = bundle["events"]
DATA_MIN = df["timestamp"].min()
DATA_MAX = df["timestamp"].max()
min_d, max_d = DATA_MIN.date(), DATA_MAX.date()


# ==========================================================================
# Small UI helpers
# ==========================================================================
def kpi(container, label: str, value: str, sub: str = "", accent: str = cfg.ACCENT) -> None:
    container.markdown(
        f'<div class="kpi" style="border-top:3px solid {accent}"><div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div><div class="kpi-sub">{sub}</div></div>',
        unsafe_allow_html=True)


def show(fig, key: str) -> None:
    st.plotly_chart(fig, width="stretch", config=cfg.PLOT_CONFIG, key=key)


def banner() -> None:
    st.markdown(f'<div class="banner">{cfg.HISTORICAL_BANNER}</div>', unsafe_allow_html=True)


def badge(category: str) -> str:
    color = cfg.COLORS.get(category, "#8892A6")
    return f'<span class="badge" style="background:{color}">{category}</span>'


def csv_bytes(table: pd.DataFrame) -> bytes:
    out = table.copy()
    for col in out.columns:
        if str(out[col].dtype).startswith("datetime64"):
            out[col] = out[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return out.to_csv(index=False).encode("utf-8")


def fmt_num(value, fmt: str = "{:,.1f}", unit: str = "") -> str:
    return "n/a" if value is None or pd.isna(value) else (fmt.format(value) + (f" {unit}" if unit else ""))


# ==========================================================================
# Sidebar: navigation and filters
# ==========================================================================
DEFAULT_RESOLUTION = "Daily"

if "date_range" not in st.session_state:
    st.session_state["date_range"] = (min_d, max_d)
if "categories" not in st.session_state:
    st.session_state["categories"] = list(CATEGORIES)
if "resolution" not in st.session_state:
    st.session_state["resolution"] = DEFAULT_RESOLUTION


def reset_filters() -> None:
    st.session_state["date_range"] = (min_d, max_d)
    st.session_state["categories"] = list(CATEGORIES)
    st.session_state["resolution"] = DEFAULT_RESOLUTION


st.sidebar.markdown('<p class="brand">\u2600\ufe0f SOLARSHIELD AI</p>'
                    '<p class="brand-sub">Geomagnetic Activity Monitor</p>', unsafe_allow_html=True)
page = st.sidebar.radio("Navigate", cfg.PAGES, label_visibility="collapsed")
st.sidebar.markdown("---")
st.sidebar.markdown("**Filters**")

picked = st.sidebar.date_input("Date range (UTC)", key="date_range", min_value=min_d, max_value=max_d)
if isinstance(picked, (tuple, list)):
    if len(picked) == 2:
        start_date, end_date = picked
    elif len(picked) == 1:
        start_date = end_date = picked[0]
        st.sidebar.caption("Pick an end date to complete the range.")
    else:
        start_date, end_date = min_d, max_d
else:
    start_date = end_date = picked

selected_categories = st.sidebar.multiselect("Activity categories", CATEGORIES, key="categories")
resolution = st.sidebar.selectbox("Chart time resolution", list(viz.RESOLUTIONS), key="resolution",
                                  help="Daily/Weekly values load faster. Kp shows the maximum and Dst the minimum "
                                       "of each period; other variables show the mean.")
st.sidebar.button("Reset filters", on_click=reset_filters)
st.sidebar.markdown("---")
st.sidebar.caption("All data are historical (2015\u20132025). Times are UTC. "
                   "Tip: double-click a chart to reset its zoom.")

# --- apply filters --------------------------------------------------------
start_ts = pd.Timestamp(start_date).tz_localize("UTC")
end_ts = pd.Timestamp(end_date).tz_localize("UTC") + pd.Timedelta(days=1)   # end date is inclusive
in_range = df[(df["timestamp"] >= start_ts) & (df["timestamp"] < end_ts)]
fdf = in_range[in_range["activity_category"].astype(str).isin(selected_categories)]          # rows kept
ts_df = viz.mask_to_categories(in_range, selected_categories)                                # for line charts
display_df = viz.aggregate_for_display(ts_df, resolution)
note = viz.aggregation_note(resolution)
events_in_range = events_overlapping(events_all, start_ts, end_ts - pd.Timedelta(hours=1))
events_view = events_in_range if "Storm" in selected_categories else events_in_range.iloc[0:0]
selection_label = (f"{start_date:%d %b %Y} \u2192 {end_date:%d %b %Y} \u00b7 "
                   f"{', '.join(selected_categories) if selected_categories else 'no categories'} \u00b7 "
                   f"{len(fdf):,} hours")


def has_data() -> bool:
    if fdf.empty:
        st.warning("No observations match the current filters. Widen the date range, select more activity "
                   "categories, or press **Reset filters** in the sidebar.")
        return False
    return True


def slow_hint() -> None:
    if viz.RESOLUTIONS[resolution] is None and len(in_range) > 30000:
        st.caption("Hourly detail for a long period sends a lot of data to the browser and may feel slow. "
                   "Choose Daily/Weekly in the sidebar, or narrow the date range.")


# ==========================================================================
# PAGE 1 - Overview
# ==========================================================================
def page_overview() -> None:
    st.markdown(f'<p class="hero-title">{cfg.APP_TITLE}</p><p class="hero-sub">{cfg.APP_SUBTITLE}</p>',
                unsafe_allow_html=True)
    banner()
    st.write(cfg.INTRO)

    storm_h = int((df["kp_raw"] >= prep.KP_RAW_STORM).sum())
    st.markdown('<p class="section-label">Whole dataset</p>', unsafe_allow_html=True)
    c = st.columns(6)
    kpi(c[0], "Date range (UTC)", f"{DATA_MIN:%Y} \u2013 {DATA_MAX:%Y}", f"{DATA_MIN:%d %b %Y} to {DATA_MAX:%d %b %Y}")
    kpi(c[1], "Observations", f"{len(df):,}", "hourly rows")
    kpi(c[2], "Maximum Kp", f"{df['kp'].max():.1f}", f"at {df.loc[df['kp'].idxmax(), 'timestamp']:%d %b %Y}", cfg.COLORS["Elevated"])
    kpi(c[3], "Minimum Dst", f"{df['dst'].min():.0f} nT", f"at {df.loc[df['dst'].idxmin(), 'timestamp']:%d %b %Y %H:%M}", "#63B3ED")
    kpi(c[4], "Storm-level hours", f"{storm_h:,}", "Kp \u2265 5", cfg.COLORS["Storm"])
    kpi(c[5], "Storm-level share", f"{100 * storm_h / len(df):.2f}%", "of all hours", cfg.COLORS["Storm"])

    st.markdown('<p class="section-label">Selected period and categories (from the sidebar)</p>', unsafe_allow_html=True)
    st.caption(selection_label)
    if has_data():
        sel_storm = int((fdf["kp_raw"] >= prep.KP_RAW_STORM).sum())
        c = st.columns(6)
        kpi(c[0], "Selected: observations", f"{len(fdf):,}", "hours in selection")
        kpi(c[1], "Selected: first \u2192 last", f"{fdf['timestamp'].min():%Y-%m-%d}", f"to {fdf['timestamp'].max():%Y-%m-%d}")
        kpi(c[2], "Selected: max Kp", fmt_num(fdf["kp"].max()), "", cfg.COLORS["Elevated"])
        kpi(c[3], "Selected: min Dst", fmt_num(fdf["dst"].min(), "{:,.0f}", "nT"), "", "#63B3ED")
        kpi(c[4], "Selected: storm-level hours", f"{sel_storm:,}", "Kp \u2265 5", cfg.COLORS["Storm"])
        kpi(c[5], "Selected: storm-level share", f"{100 * sel_storm / len(fdf):.2f}%", "of selected hours", cfg.COLORS["Storm"])

        left, right = st.columns(2)
        with left:
            show(viz.category_distribution_figure(fdf, "donut"), "ov_donut")
        with right:
            show(viz.category_distribution_figure(fdf, "bar"), "ov_bar")
        st.caption("Quiet: Kp < 3 \u00b7 Elevated: 3 \u2264 Kp < 5 \u00b7 Storm: Kp \u2265 5. "
                   "The bar chart uses a log scale when category sizes differ greatly.")

    with st.expander("How to use this dashboard"):
        st.markdown(
            "- Use the **sidebar** to change pages, the date range and the activity categories.\n"
            "- Charts are interactive: drag to zoom, hover for values, double-click to reset.\n"
            "- Start with **Geomagnetic Activity** to see storm-level periods, then **Comparative Analysis** to compare categories.\n"
            "- **Risk Monitoring** describes the last observation in the dataset (historical only).")


# ==========================================================================
# PAGE 2 - Solar wind monitoring
# ==========================================================================
SOLAR_CHOICES = {
    "Solar wind speed": "solar_wind_speed", "IMF Bz": "imf_bz_gsm", "Proton density": "proton_density",
    "Magnetic field": "magnetic_field", "Flow pressure": "flow_pressure", "Proton temperature": "proton_temperature",
}


def page_solar_wind() -> None:
    st.header("Solar Wind Monitoring")
    banner()
    st.caption(selection_label)
    chosen = st.multiselect("Variables to display", list(SOLAR_CHOICES), default=list(SOLAR_CHOICES))
    if not has_data():
        return
    if not chosen:
        st.info("Select at least one variable above.")
        return
    slow_hint()

    cols = st.columns(2)
    for i, name in enumerate(chosen):
        var = SOLAR_CHOICES[name]
        with cols[i % 2]:
            if var == "imf_bz_gsm":
                fig = viz.bz_figure(display_df, note)
            else:
                fig = viz.time_series_figure(display_df, var, note)
            show(fig, f"sw_{var}")
            miss = int(fdf[var].isna().sum())
            st.caption(f"{cfg.EXPLAIN[var]}  \n*Missing in the selected hours: {miss:,} "
                       f"({100 * miss / len(fdf):.2f}%) \u2014 shown as gaps.*")
    with st.expander("Why does a sustained southward IMF Bz matter?"):
        st.markdown(
            "Earth's magnetic field points north at the front of the magnetosphere. When the solar wind's magnetic field "
            "points south (negative Bz), the two fields can link up (magnetic reconnection), letting more solar-wind energy "
            "enter. The effect usually builds up when Bz stays southward for several hours, ideally together with fast wind. "
            "Negative Bz alone does **not** guarantee a geomagnetic storm \u2014 in this dataset Bz is negative in about "
            "half of all hours, including many Quiet ones.")


# ==========================================================================
# PAGE 3 - Geomagnetic activity
# ==========================================================================
def page_geomagnetic() -> None:
    st.header("Geomagnetic Activity")
    banner()
    st.caption(selection_label)
    if not has_data():
        return
    slow_hint()

    show(viz.kp_figure(display_df, events_view, note), "geo_kp")
    st.caption(cfg.EXPLAIN["kp"])
    show(viz.dst_figure(display_df, note), "geo_dst")
    st.caption(cfg.EXPLAIN["dst"])

    left, right = st.columns(2)
    with left:
        show(viz.category_distribution_figure(fdf, "donut"), "geo_donut")
    with right:
        yearly_sel = yearly_activity_summary(in_range, events_in_range)
        show(viz.yearly_storm_figure(yearly_sel), "geo_yearly")
        st.caption("Yearly bars use all hours in the selected date range (not filtered by category). "
                   "Partial years show fewer observed hours; the line gives the share.")

    st.subheader("Historical contiguous storm-level periods")
    st.caption("A period is a run of consecutive hours with Kp \u2265 5. These are groupings of the hourly table, "
               "**not** independently identified physical storms. Periods overlapping the selected dates are shown in full.")
    if "Storm" not in selected_categories:
        st.info("The Storm category is not selected, so periods are hidden. Add 'Storm' in the sidebar to see them.")
        return
    if events_view.empty:
        st.info("No storm-level periods in the selected date range.")
        return

    m = st.columns(4)
    kpi(m[0], "Periods in view", f"{len(events_view):,}", "contiguous, Kp \u2265 5", cfg.COLORS["Storm"])
    kpi(m[1], "Storm-level hours", f"{int(events_view['storm_level_hours'].sum()):,}", "inside these periods", cfg.COLORS["Storm"])
    kpi(m[2], "Longest period", f"{int(events_view['storm_level_hours'].max())} h", "storm-level hours")
    kpi(m[3], "Lowest Dst in a period", fmt_num(events_view["min_dst_nT"].min(), "{:,.0f}", "nT"), "", "#63B3ED")

    show(viz.event_timeline_figure(events_view), "geo_event_timeline")

    table = events_view.copy()
    for col in ("start_utc", "end_utc", "min_dst_time_utc"):
        table[col] = table[col].dt.strftime("%Y-%m-%d %H:%M")
    table = table.rename(columns={
        "period_id": "ID", "start_utc": "Start (UTC)", "end_utc": "Last storm-level hour (UTC)", "year": "Year",
        "storm_level_hours": "Storm-level hours", "kp_3h_intervals": "3-h Kp intervals", "max_kp": "Max Kp",
        "min_dst_nT": "Min Dst (nT)", "min_dst_time_utc": "Min Dst time (UTC)",
        "max_solar_wind_speed_kms": "Max speed (km/s)", "min_imf_bz_nT": "Min Bz (nT)"})
    st.dataframe(table, width="stretch", hide_index=True, height=340)
    st.download_button("Download historical event summary (CSV)", csv_bytes(events_view),
                       file_name="solarshield_historical_event_summary.csv", mime="text/csv")

    st.subheader("Look closely at one period")
    ordered = events_view.sort_values("storm_level_hours", ascending=False).head(200)
    labels = {int(r.period_id): f"#{int(r.period_id)} \u00b7 {r.start_utc:%Y-%m-%d %H:%M} UTC \u00b7 {int(r.storm_level_hours)} h \u00b7 max Kp {r.max_kp:.1f}"
              for r in ordered.itertuples()}
    chosen_id = st.selectbox("Period (longest first, top 200)", list(labels), format_func=lambda i: labels[i])
    ev = events_view[events_view["period_id"] == chosen_id].iloc[0]
    pad = pd.Timedelta(hours=48)
    show(viz.window_panels_figure(
        df, ev["start_utc"] - pad, ev["end_utc"] + pad, shade_start=ev["start_utc"], shade_end=ev["end_utc"],
        title=f"Period #{int(ev['period_id'])}: 48 hours before and after (shaded = storm-level hours)"), "geo_event_zoom")


# ==========================================================================
# PAGE 4 - Comparative analysis
# ==========================================================================
def page_comparative() -> None:
    st.header("Comparative Analysis")
    banner()
    st.caption(selection_label)
    if not has_data():
        return

    kind = st.radio("Chart type", ["Box plot", "Violin plot"], horizontal=True)
    st.caption("Box = median, quartiles and range of typical values. Violin = shape of the whole distribution "
               "(sampled to 20,000 hours per category for speed).")
    show(viz.category_comparison_figure(fdf, "violin" if kind == "Violin plot" else "box"), "cmp_box")

    st.subheader("Correlation heatmap")
    method = st.selectbox("Correlation method", ["pearson", "spearman"],
                          help="Pearson: straight-line association. Spearman: rank-based, less affected by extreme values.")
    corr = None
    if len(fdf) < 30:
        st.info("At least 30 selected hours are needed for a correlation heatmap.")
    else:
        corr = correlation_matrix(fdf, method)
        show(viz.correlation_heatmap(corr, method), "cmp_corr")
        st.caption("Correlation measures association, **not causation**. Consecutive hours are not independent "
                   "(and Kp repeats for 3 hours), so no statistical-significance claim is made.")

    st.subheader("Observations from the selected data")
    summary = category_feature_summary(fdf)
    for line in category_observations(summary, corr):
        st.markdown(f"- {line}")
    with st.expander("Table: median, mean and quartiles by category"):
        st.dataframe(summary, width="stretch", hide_index=True)


# ==========================================================================
# PAGE 5 - Risk monitoring (historical, descriptive)
# ==========================================================================
def page_risk() -> None:
    st.header("Risk Monitoring Panel")
    st.markdown(
        '<div class="banner"><b>HISTORICAL OBSERVATION \u2014 NOT LIVE.</b> The "latest" observation below is the last row of the '
        'uploaded 2015\u20132025 dataset. No live NASA/NOAA feed is connected, and this panel does <b>not</b> forecast '
        'future geomagnetic storms or compute a risk probability.</div>', unsafe_allow_html=True)

    inspect = st.checkbox("Inspect a different historical timestamp instead of the latest one")
    if inspect:
        c1, c2 = st.columns(2)
        day = c1.date_input("Date (UTC)", value=max_d, min_value=min_d, max_value=max_d, key="inspect_date")
        hour = c2.number_input("Hour (UTC)", min_value=0, max_value=23, value=0, step=1, key="inspect_hour")
        target = pd.Timestamp(day).tz_localize("UTC") + pd.Timedelta(hours=int(hour))
        candidates = df[df["timestamp"] <= target]
        row = candidates.iloc[-1] if len(candidates) else df.iloc[0]
        heading = "Selected historical observation"
    else:
        row = df.iloc[-1]
        heading = "Latest observation in the uploaded dataset"
    t = row["timestamp"]

    st.markdown(f'<p class="section-label">{heading}</p>', unsafe_allow_html=True)
    st.markdown(f"### {t:%d %B %Y, %H:%M} UTC &nbsp; {badge(str(row['activity_category']))}", unsafe_allow_html=True)

    r1 = st.columns(4)
    kpi(r1[0], "Kp index", fmt_num(row["kp"]), str(row["activity_category"]), cfg.COLORS.get(str(row["activity_category"]), cfg.ACCENT))
    kpi(r1[1], "Dst index", fmt_num(row["dst"], "{:,.0f}", "nT"), str(row["dst_level"]), "#63B3ED")
    kpi(r1[2], "Solar wind speed", fmt_num(row["solar_wind_speed"], "{:,.0f}", "km/s"))
    kpi(r1[3], "IMF Bz (GSM)", fmt_num(row["imf_bz_gsm"], "{:,.1f}", "nT"),
        "southward" if pd.notna(row["imf_bz_gsm"]) and row["imf_bz_gsm"] < 0 else "northward / zero", cfg.COLORS["Elevated"])
    r2 = st.columns(4)
    kpi(r2[0], "Proton density", fmt_num(row["proton_density"], "{:,.1f}", "cm\u207b\u00b3"))
    kpi(r2[1], "Magnetic field", fmt_num(row["magnetic_field"], "{:,.1f}", "nT"))
    kpi(r2[2], "Flow pressure", fmt_num(row["flow_pressure"], "{:,.2f}", "nPa"))
    kpi(r2[3], "Proton temperature", fmt_num(row["proton_temperature"], "{:,.0f}", "K"))

    st.subheader("What these measurements indicate")
    for line in describe_observation(df, row):
        st.markdown(f"- {line}")

    st.subheader("The 72 hours leading up to this observation")
    show(viz.window_panels_figure(df, t - pd.Timedelta(hours=72), t, mark=t,
                                  title="Speed, Bz, Kp and Dst (white band = the observation above)"), "risk_window")

    st.subheader("How the activity categories are defined")
    rules = pd.DataFrame(cfg.CATEGORY_RULES, columns=["Category", "Rule", "Meaning"])
    st.dataframe(rules, width="stretch", hide_index=True)
    st.caption("This panel is a descriptive status board. It uses simple historical thresholds, not a predictive model.")


# ==========================================================================
# PAGE 6 - Data and methodology
# ==========================================================================
def page_methodology() -> None:
    st.header("Data & Methodology")
    banner()
    log = bundle["log"]
    tabs = st.tabs(["Dataset", "Units", "Processing", "Classification", "Limitations", "Data quality", "Downloads"])

    with tabs[0]:
        st.markdown(
            f"- **Source:** NASA OMNI hourly solar-wind and geomagnetic data, assembled in Round 1.\n"
            f"- **File used:** `{dataset_path.name}`\n"
            f"- **Period:** {DATA_MIN:%Y-%m-%d %H:%M} to {DATA_MAX:%Y-%m-%d %H:%M} UTC\n"
            f"- **Rows:** {len(df):,} hourly observations\n"
            f"- **Time zone:** UTC (every timestamp carries a +00:00 marker)\n"
            f"- **Columns in the CSV:** {', '.join(log['columns_in'])}")
        st.dataframe(df.head(10).assign(timestamp=lambda d: d["timestamp"].dt.strftime("%Y-%m-%d %H:%M")),
                     width="stretch", hide_index=True)
        st.caption("First ten prepared rows.")

    with tabs[1]:
        units = pd.DataFrame([
            {"Variable": v["label"], "Column": k, "Unit": v["unit"] or "dimensionless"}
            for k, v in prep.VARIABLE_INFO.items()])
        st.dataframe(units, width="stretch", hide_index=True)
        st.caption("kp_raw is Kp \u00d7 10; Kp = kp_raw / 10.")

    with tabs[2]:
        st.markdown(
            "1. Timestamps parsed as UTC and sorted in time order.\n"
            f"2. Duplicate timestamps dropped: **{log['duplicate_timestamps_dropped']}**. Unparseable timestamps dropped: **{log['unparseable_timestamps_dropped']}**.\n"
            "3. Measurement columns converted to numbers. **Missing values stay missing (never replaced by 0).**\n"
            "4. Kp = kp_raw / 10.\n"
            "5. Activity category added from Kp (Quiet / Elevated / Storm).\n"
            "6. Round 1 `storm` label checked against Kp \u2265 5.\n"
            "7. Dst reference level added (separate from Kp categories).\n"
            "8. Contiguous storm-level periods found from consecutive hours with Kp \u2265 5.\n\n"
            "Outliers were flagged but **not removed**. The original CSV is never modified.")

    with tabs[3]:
        st.dataframe(pd.DataFrame(cfg.CATEGORY_RULES, columns=["Category", "Rule", "Meaning"]),
                     width="stretch", hide_index=True)
        st.markdown(
            "**Dst reference levels** (a different index and scale): Dst \u2264 \u221250 nT and Dst \u2264 \u2212100 nT. "
            "They are not used to define the Quiet / Elevated / Storm categories.")

    with tabs[4]:
        for item in cfg.LIMITATIONS:
            st.markdown(f"- {item}")

    with tabs[5]:
        st.subheader("Checks run on the whole dataset")
        st.dataframe(bundle["quality"], width="stretch", hide_index=True)
        st.subheader("Missing data (whole dataset)")
        st.dataframe(bundle["missing_all"], width="stretch", hide_index=True)
        if not fdf.empty:
            show(viz.missing_data_figure(missing_summary(fdf)), "meth_missing")
        st.subheader("Unusual values (flagged, kept)")
        st.dataframe(bundle["outliers"], width="stretch", hide_index=True)

    with tabs[6]:
        st.caption(f"Current selection: {selection_label}")
        if fdf.empty:
            st.warning("The current filters match no data, so there is nothing to download. Adjust the sidebar filters.")
        else:
            st.download_button("Download filtered data (CSV)", csv_bytes(fdf),
                               file_name="solarshield_filtered_data.csv", mime="text/csv")
        if events_view.empty:
            st.info("No storm-level periods in the current selection.")
        else:
            st.download_button("Download historical event summary (CSV)", csv_bytes(events_view),
                               file_name="solarshield_historical_event_summary.csv", mime="text/csv", key="dl_events_meth")


# ==========================================================================
# Router
# ==========================================================================
PAGE_FUNCTIONS = {
    cfg.PAGES[0]: page_overview, cfg.PAGES[1]: page_solar_wind, cfg.PAGES[2]: page_geomagnetic,
    cfg.PAGES[3]: page_comparative, cfg.PAGES[4]: page_risk, cfg.PAGES[5]: page_methodology,
}
PAGE_FUNCTIONS[page]()
