"""
visualizations.py
-----------------
All Plotly figures used by the dashboard and the notebook.
Each function takes a pandas table and returns a plotly Figure.
Time is always UTC.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .data_preparation import CATEGORY_ORDER, VARIABLE_INFO

# --------------------------------------------------------------------------
# Visual identity: deep-space navy with one fixed colour per activity category
# --------------------------------------------------------------------------
COLORS = {
    "Quiet": "#2EC4B6",
    "Elevated": "#FFBF3C",
    "Storm": "#FF4D6D",
    "Unclassified": "#8892A6",
}
BG = "#0B1226"
PANEL = "#111B36"
GRID = "rgba(160,174,208,0.15)"
TEXT = "#E6ECFF"
ACCENT = "#5CC8FF"
SERIES_COLORS = {
    "solar_wind_speed": "#5CC8FF",
    "proton_density": "#B794F6",
    "magnetic_field": "#F6AD55",
    "flow_pressure": "#68D391",
    "proton_temperature": "#FC8181",
    "kp": "#FFBF3C",
    "dst": "#63B3ED",
}
NORTH_COLOR = "#5CC8FF"
SOUTH_COLOR = "#FF8A5C"

# How hourly data is shrunk for faster charts (Kp keeps its MAX, Dst its MIN)
AGGREGATION = {
    "solar_wind_speed": "mean", "proton_density": "mean", "imf_bz_gsm": "mean",
    "magnetic_field": "mean", "flow_pressure": "mean", "proton_temperature": "mean",
    "kp": "max", "dst": "min",
}
RESOLUTIONS = {"Hourly (full detail)": None, "Daily": "D", "Weekly": "W"}


def aggregation_note(resolution: str) -> str:
    if RESOLUTIONS.get(resolution) is None:
        return ""
    unit = "daily" if RESOLUTIONS[resolution] == "D" else "weekly"
    return f" ({unit} values: mean; Kp = maximum; Dst = minimum)"


def aggregate_for_display(df: pd.DataFrame, resolution: str) -> pd.DataFrame:
    """Return the table at the chosen time resolution (hourly = unchanged)."""
    rule = RESOLUTIONS.get(resolution)
    if rule is None or df.empty:
        return df
    cols = [c for c in AGGREGATION if c in df.columns]
    out = (df.set_index("timestamp")[cols]
             .resample(rule).agg({c: AGGREGATION[c] for c in cols})
             .reset_index())
    return out


def mask_to_categories(df: pd.DataFrame, categories: list[str]) -> pd.DataFrame:
    """Blank out measurements in hours whose category is not selected (keeps time gaps visible)."""
    if df.empty or set(categories) >= set(df["activity_category"].astype(str).unique()):
        return df
    out = df.copy()
    hide = ~out["activity_category"].astype(str).isin(categories)
    value_cols = [c for c in AGGREGATION if c in out.columns] + ["kp_raw"]
    out.loc[hide, [c for c in value_cols if c in out.columns]] = np.nan
    return out


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def _x(df: pd.DataFrame) -> pd.Series:
    """Timestamps without the timezone tag (they are all UTC) so Plotly shows them plainly."""
    ts = df["timestamp"]
    return ts.dt.tz_localize(None) if getattr(ts.dt, "tz", None) is not None else ts


def _naive(t) -> pd.Timestamp:
    t = pd.Timestamp(t)
    return t.tz_convert("UTC").tz_localize(None) if t.tzinfo is not None else t


def _style(fig: go.Figure, title: str, height: int = 380) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, x=0.01, font=dict(size=16, color=TEXT)),
        template="plotly_dark",
        paper_bgcolor=BG, plot_bgcolor=PANEL,
        font=dict(color=TEXT, family="Inter, Segoe UI, Arial, sans-serif", size=12),
        height=height, margin=dict(l=60, r=25, t=60, b=45),
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1.0),
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


def _time_controls(fig: go.Figure, slider: bool = True) -> go.Figure:
    buttons = [
        dict(count=1, label="1M", step="month", stepmode="backward"),
        dict(count=6, label="6M", step="month", stepmode="backward"),
        dict(count=1, label="1Y", step="year", stepmode="backward"),
        dict(step="all", label="All"),
    ]
    fig.update_xaxes(
        rangeselector=dict(buttons=buttons, bgcolor=PANEL, activecolor="#24366B", font=dict(color=TEXT)),
        rangeslider=dict(visible=slider, thickness=0.06, bgcolor=PANEL),
        title_text="Time (UTC)",
    )
    # extra headroom so the title, the range buttons and any toggle never overlap
    fig.update_layout(margin=dict(l=60, r=25, t=105, b=45), title=dict(y=0.96, yanchor="top"))
    return fig


def empty_figure(message: str = "No data for the current selection") -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=message, x=0.5, y=0.5, xref="paper", yref="paper",
                       showarrow=False, font=dict(size=16, color=TEXT))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _style(fig, "", height=260)


def _has_values(df: pd.DataFrame, col: str) -> bool:
    return (not df.empty) and bool(df[col].notna().any())


def _label(col: str) -> str:
    info = VARIABLE_INFO[col]
    return f"{info['label']} ({info['unit']})" if info["unit"] else info["label"]


# --------------------------------------------------------------------------
# A-H: time series
# --------------------------------------------------------------------------
def time_series_figure(df: pd.DataFrame, column: str, note: str = "", slider: bool = False,
                       height: int = 340) -> go.Figure:
    """Generic interactive line chart for one measurement (A, E, F, G, H)."""
    if not _has_values(df, column):
        return empty_figure(f"No {VARIABLE_INFO[column]['label']} values in this selection")
    info = VARIABLE_INFO[column]
    unit = f" {info['unit']}" if info["unit"] else ""
    fig = go.Figure(go.Scattergl(
        x=_x(df), y=df[column], mode="lines", name=info["label"],
        line=dict(color=SERIES_COLORS.get(column, ACCENT), width=1),
        connectgaps=False,
        hovertemplate="%{y:,.2f}" + unit + "<extra>" + info["label"] + "</extra>",
    ))
    fig.update_yaxes(title_text=_label(column))
    if column in ("proton_temperature", "proton_density", "flow_pressure"):
        # These variables span orders of magnitude; the toggle lets users switch to a log axis.
        fig.update_layout(updatemenus=[dict(
            type="buttons", direction="left", x=1.0, y=1.0, xanchor="right", yanchor="bottom", showactive=True,
            bgcolor=PANEL, font=dict(color=TEXT, size=11),
            buttons=[dict(label="Linear", method="relayout", args=[{"yaxis.type": "linear"}]),
                     dict(label="Log scale", method="relayout", args=[{"yaxis.type": "log"}])],
        )])
    _style(fig, info["label"] + note, height=height)
    return _time_controls(fig, slider=slider)


def bz_figure(df: pd.DataFrame, note: str = "", slider: bool = False, height: int = 360) -> go.Figure:
    """B: IMF Bz with a zero line. Southward (negative) and northward (positive) are coloured differently."""
    if not _has_values(df, "imf_bz_gsm"):
        return empty_figure("No IMF Bz values in this selection")
    bz = df["imf_bz_gsm"]
    x = _x(df)
    fig = go.Figure()
    fig.add_trace(go.Scattergl(x=x, y=bz.where(bz >= 0), mode="lines", name="Northward (Bz \u2265 0)",
                               line=dict(color=NORTH_COLOR, width=1), connectgaps=False,
                               hovertemplate="%{y:.2f} nT<extra>Northward</extra>"))
    fig.add_trace(go.Scattergl(x=x, y=bz.where(bz < 0), mode="lines", name="Southward (Bz < 0)",
                               line=dict(color=SOUTH_COLOR, width=1), connectgaps=False,
                               hovertemplate="%{y:.2f} nT<extra>Southward</extra>"))
    fig.add_hline(y=0, line_dash="dash", line_color="#FFFFFF", line_width=1, opacity=0.7)
    fig.update_yaxes(title_text="IMF Bz, GSM (nT)")
    _style(fig, "IMF Bz (GSM)" + note, height=height)
    return _time_controls(fig, slider=slider)


def kp_figure(df: pd.DataFrame, events: pd.DataFrame | None = None, note: str = "",
              slider: bool = True, height: int = 400) -> go.Figure:
    """C: Kp timeline with the Kp = 5 threshold and storm-level hours highlighted."""
    if not _has_values(df, "kp"):
        return empty_figure("No Kp values in this selection")
    x = _x(df)
    kp = df["kp"]
    fig = go.Figure()
    fig.add_trace(go.Scattergl(x=x, y=kp, mode="lines", name="Kp",
                               line=dict(color=SERIES_COLORS["kp"], width=1, shape="hv"),
                               connectgaps=False, hovertemplate="Kp %{y:.1f}<extra></extra>"))
    storm = kp.where(kp >= 5)
    fig.add_trace(go.Scattergl(x=x, y=storm, mode="markers", name="Storm-level (Kp \u2265 5)",
                               marker=dict(color=COLORS["Storm"], size=4),
                               hovertemplate="Kp %{y:.1f} (storm-level)<extra></extra>"))
    if events is not None and 0 < len(events) <= 80:
        for _, ev in events.iterrows():
            fig.add_vrect(x0=_naive(ev["start_utc"]), x1=_naive(ev["end_utc"]) + pd.Timedelta(hours=1),
                          fillcolor=COLORS["Storm"], opacity=0.18, line_width=0, layer="below")
    fig.add_hline(y=5, line_dash="dash", line_color=COLORS["Storm"], line_width=1.5,
                  annotation_text="Kp = 5 (storm-level threshold)", annotation_position="top left")
    fig.update_yaxes(title_text="Kp index", range=[0, 9.4], dtick=1)
    _style(fig, "Kp index timeline" + note, height=height)
    return _time_controls(fig, slider=slider)


def dst_figure(df: pd.DataFrame, note: str = "", slider: bool = True, height: int = 400) -> go.Figure:
    """D: Dst timeline with the -50 nT and -100 nT reference lines."""
    if not _has_values(df, "dst"):
        return empty_figure("No Dst values in this selection")
    fig = go.Figure(go.Scattergl(
        x=_x(df), y=df["dst"], mode="lines", name="Dst",
        line=dict(color=SERIES_COLORS["dst"], width=1), connectgaps=False,
        hovertemplate="Dst %{y:.0f} nT<extra></extra>"))
    fig.add_hline(y=-50, line_dash="dash", line_color="#FFBF3C", line_width=1.2,
                  annotation_text="Dst = \u221250 nT", annotation_position="bottom left")
    fig.add_hline(y=-100, line_dash="dash", line_color="#FF4D6D", line_width=1.2,
                  annotation_text="Dst = \u2212100 nT", annotation_position="bottom left")
    fig.update_yaxes(title_text="Dst index (nT)")
    _style(fig, "Dst index timeline (separate from Kp categories)" + note, height=height)
    return _time_controls(fig, slider=slider)


# --------------------------------------------------------------------------
# I: category distribution
# --------------------------------------------------------------------------
def category_distribution_figure(df: pd.DataFrame, kind: str = "donut") -> go.Figure:
    if df.empty:
        return empty_figure()
    counts = df["activity_category"].astype(str).value_counts()
    cats = [c for c in CATEGORY_ORDER + ["Unclassified"] if c in counts.index]
    values = [int(counts[c]) for c in cats]
    colors = [COLORS[c] for c in cats]
    if kind == "bar":
        total = sum(values)
        fig = go.Figure(go.Bar(
            x=cats, y=values, marker_color=colors,
            text=[f"{v:,}<br>{100 * v / total:.1f}%" for v in values], textposition="outside",
            hovertemplate="%{x}: %{y:,} hours<extra></extra>"))
        fig.update_yaxes(title_text="Hours", type="log" if min(values) > 0 and max(values) / max(min(values), 1) > 100 else "linear")
        fig.update_layout(hovermode="closest")
        return _style(fig, "Activity category distribution (hours)", height=360)
    fig = go.Figure(go.Pie(labels=cats, values=values, hole=0.58, marker=dict(colors=colors),
                           sort=False, textinfo="label+percent",
                           hovertemplate="%{label}: %{value:,} hours (%{percent})<extra></extra>"))
    fig.update_layout(showlegend=False, hovermode="closest")
    return _style(fig, "Activity category distribution (share of hours)", height=360)


# --------------------------------------------------------------------------
# J: feature comparison across categories
# --------------------------------------------------------------------------
COMPARE_VARIABLES = ["solar_wind_speed", "imf_bz_gsm", "proton_density",
                     "magnetic_field", "flow_pressure", "dst"]


def category_comparison_figure(df: pd.DataFrame, kind: str = "box", max_violin_points: int = 20000) -> go.Figure:
    if df.empty:
        return empty_figure()
    titles = [_label(v) for v in COMPARE_VARIABLES]
    fig = make_subplots(rows=2, cols=3, subplot_titles=titles, vertical_spacing=0.16, horizontal_spacing=0.07)
    cats = [c for c in CATEGORY_ORDER if (df["activity_category"] == c).any()]
    for i, var in enumerate(COMPARE_VARIABLES):
        r, c = divmod(i, 3)
        for cat in cats:
            vals = df.loc[df["activity_category"] == cat, var].dropna()
            if vals.empty:
                continue
            if kind == "violin":
                if len(vals) > max_violin_points:   # fixed seed: same picture every time
                    vals = vals.sample(max_violin_points, random_state=0)
                trace = go.Violin(y=vals, name=cat, legendgroup=cat, showlegend=(i == 0),
                                  line_color=COLORS[cat], fillcolor=COLORS[cat], opacity=0.6,
                                  meanline_visible=True, points=False)
            else:
                trace = go.Box(y=vals, name=cat, legendgroup=cat, showlegend=(i == 0),
                               marker_color=COLORS[cat], line_color=COLORS[cat], boxpoints=False)
            fig.add_trace(trace, row=r + 1, col=c + 1)
        if var == "imf_bz_gsm":
            fig.add_hline(y=0, line_dash="dot", line_color="#FFFFFF", opacity=0.5, row=r + 1, col=c + 1)
    fig.update_layout(hovermode="closest")
    fig = _style(fig, "Measurements by activity category", height=620)
    fig.update_layout(hovermode="closest", margin=dict(l=60, r=25, t=90, b=45))
    return fig


# --------------------------------------------------------------------------
# K: correlation heatmap
# --------------------------------------------------------------------------
def correlation_heatmap(corr: pd.DataFrame, method: str = "pearson") -> go.Figure:
    names = {c: VARIABLE_INFO[c]["label"] for c in corr.columns}
    labels = [names[c] for c in corr.columns]
    z = corr.values
    fig = go.Figure(go.Heatmap(
        z=z, x=labels, y=labels, zmin=-1, zmax=1, colorscale="RdBu",
        text=np.round(z, 2), texttemplate="%{text}", textfont=dict(size=11),
        hovertemplate="%{y} vs %{x}: %{z:.2f}<extra></extra>",
        colorbar=dict(title=f"{method.title()} r")))
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(hovermode="closest")
    return _style(fig, f"Correlation heatmap ({method.title()}) \u2014 association, not causation", height=520)


# --------------------------------------------------------------------------
# Yearly summaries and historical periods
# --------------------------------------------------------------------------
def yearly_storm_figure(yearly: pd.DataFrame) -> go.Figure:
    if yearly.empty:
        return empty_figure()
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=yearly["year"].astype(str), y=yearly["storm_level_hours"],
                         name="Storm-level hours", marker_color=COLORS["Storm"],
                         hovertemplate="%{x}: %{y:,} storm-level hours<extra></extra>"), secondary_y=False)
    fig.add_trace(go.Scatter(x=yearly["year"].astype(str), y=yearly["storm_level_pct"], mode="lines+markers",
                             name="% of observed hours", line=dict(color=ACCENT),
                             hovertemplate="%{x}: %{y:.2f}% of observed hours<extra></extra>"), secondary_y=True)
    fig.update_yaxes(title_text="Storm-level hours", secondary_y=False)
    fig.update_yaxes(title_text="% of observed hours", secondary_y=True, showgrid=False)
    fig.update_layout(hovermode="x unified")
    return _style(fig, "Storm-level hours per year (Kp \u2265 5)", height=380)


def event_timeline_figure(events: pd.DataFrame) -> go.Figure:
    """Each dot is one contiguous storm-level period: x = start, y = lowest Dst, size = hours."""
    if events.empty:
        return empty_figure("No storm-level periods in this selection")
    ev = events.dropna(subset=["min_dst_nT"])
    fig = go.Figure(go.Scatter(
        x=ev["start_utc"].dt.tz_localize(None), y=ev["min_dst_nT"], mode="markers",
        marker=dict(size=np.clip(ev["storm_level_hours"] * 1.6 + 5, 6, 40), color=ev["max_kp"],
                    colorscale="YlOrRd", cmin=5, cmax=9, line=dict(width=0.5, color="#0B1226"),
                    colorbar=dict(title="Max Kp")),
        customdata=np.stack([ev["storm_level_hours"], ev["max_kp"], ev["end_utc"].dt.strftime("%Y-%m-%d %H:%M")], axis=-1),
        hovertemplate=("Start: %{x|%Y-%m-%d %H:%M} UTC<br>End: %{customdata[2]} UTC<br>"
                       "Storm-level hours: %{customdata[0]}<br>Max Kp: %{customdata[1]:.1f}<br>"
                       "Lowest Dst: %{y:.0f} nT<extra></extra>")))
    fig.add_hline(y=-100, line_dash="dash", line_color="#FF4D6D", line_width=1)
    fig.add_hline(y=-50, line_dash="dash", line_color="#FFBF3C", line_width=1)
    fig.update_yaxes(title_text="Lowest Dst in the period (nT)")
    fig.update_xaxes(title_text="Period start (UTC)")
    fig.update_layout(hovermode="closest")
    return _style(fig, "Contiguous storm-level periods (size = storm-level hours, colour = max Kp)", height=420)


def window_panels_figure(df: pd.DataFrame, start, end, shade_start=None, shade_end=None,
                         mark=None, title: str = "") -> go.Figure:
    """Four stacked panels (speed, Bz, Kp, Dst) for a time window; used for event deep-dives."""
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    w = df[(df["timestamp"] >= start) & (df["timestamp"] <= end)]
    if w.empty:
        return empty_figure("No data in this window")
    x = _x(w)
    panels = [("solar_wind_speed", "Speed (km/s)", SERIES_COLORS["solar_wind_speed"]),
              ("imf_bz_gsm", "IMF Bz (nT)", SOUTH_COLOR),
              ("kp", "Kp", SERIES_COLORS["kp"]),
              ("dst", "Dst (nT)", SERIES_COLORS["dst"])]
    fig = make_subplots(rows=4, cols=1, shared_xaxes=True, vertical_spacing=0.04)
    for i, (col, ylabel, color) in enumerate(panels, start=1):
        shape = "hv" if col == "kp" else "linear"
        fig.add_trace(go.Scatter(x=x, y=w[col], mode="lines", name=ylabel, showlegend=False,
                                 line=dict(color=color, width=1.6, shape=shape), connectgaps=False,
                                 hovertemplate="%{y:.2f}<extra>" + ylabel + "</extra>"), row=i, col=1)
        fig.update_yaxes(title_text=ylabel, row=i, col=1)
        if shade_start is not None and shade_end is not None:
            fig.add_vrect(x0=_naive(shade_start), x1=_naive(shade_end) + pd.Timedelta(hours=1),
                          fillcolor=COLORS["Storm"], opacity=0.15, line_width=0, row=i, col=1)
        if mark is not None:
            fig.add_vrect(x0=_naive(mark), x1=_naive(mark) + pd.Timedelta(hours=1),
                          fillcolor="#FFFFFF", opacity=0.35, line_width=0, row=i, col=1)
    fig.add_hline(y=0, line_dash="dash", line_color="#FFFFFF", opacity=0.5, row=2, col=1)
    fig.add_hline(y=5, line_dash="dash", line_color=COLORS["Storm"], row=3, col=1)
    fig.add_hline(y=-50, line_dash="dash", line_color="#FFBF3C", row=4, col=1)
    fig.add_hline(y=-100, line_dash="dash", line_color="#FF4D6D", row=4, col=1)
    fig.update_xaxes(title_text="Time (UTC)", row=4, col=1)
    return _style(fig, title, height=640)


def missing_data_figure(missing: pd.DataFrame) -> go.Figure:
    labels = [VARIABLE_INFO.get(c, {}).get("label", c) for c in missing["column"]]
    fig = go.Figure(go.Bar(x=missing["missing_pct"], y=labels, orientation="h",
                           marker_color=ACCENT, text=[f"{v:.2f}%" for v in missing["missing_pct"]],
                           textposition="outside", hovertemplate="%{y}: %{x:.3f}% missing<extra></extra>"))
    fig.update_xaxes(title_text="% of hours missing")
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(hovermode="closest")
    return _style(fig, "Missing data by variable (selected period)", height=340)
