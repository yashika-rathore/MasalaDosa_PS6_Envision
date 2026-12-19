"""
run_pipeline.py
---------------
One command that re-creates every generated file from the CSV:

    python -m src.run_pipeline

It writes:
  data/SolarShield_prepared_2015_2025.csv      (new file; the original is untouched)
  outputs/*.csv                                (quality report, yearly summary, events, ...)
  docs/findings_and_insights.md                (every number comes from the data)
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

if __package__ in (None, ""):          # allow "python src/run_pipeline.py" too
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "src"

from .data_preparation import (
    DATA_DIR, DOCS_DIR, OUTPUT_DIR, PREPARED_FILENAME, RAW_FILENAME, VARIABLE_INFO,
    file_sha256, find_dataset_path, load_dataset, save_prepared,
)
from .data_validation import build_quality_report, missing_summary, outlier_summary
from .event_analysis import (
    category_feature_summary, correlation_matrix, find_storm_periods, top_correlations,
    yearly_activity_summary,
)


def md_table(df: pd.DataFrame) -> str:
    """Tiny Markdown table writer (avoids needing extra libraries)."""
    head = "| " + " | ".join(map(str, df.columns)) + " |"
    sep = "| " + " | ".join("---" for _ in df.columns) + " |"
    body = ["| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([head, sep] + body)


def build_findings(df: pd.DataFrame, events: pd.DataFrame, yearly: pd.DataFrame,
                   cat_summary: pd.DataFrame, corr: pd.DataFrame) -> str:
    n = len(df)
    storm_hours = int((df["kp_raw"] >= 50).sum())
    counts = df["activity_category"].value_counts()
    pct = lambda k: 100 * counts.get(k, 0) / n
    by_hours = events.sort_values("storm_level_hours", ascending=False).head(5)
    by_dst = events.sort_values("min_dst_nT").head(5)
    top_years = yearly.sort_values("storm_level_hours", ascending=False).head(3)
    low_year = yearly.sort_values("storm_level_hours").iloc[0]

    def fmt_events(e: pd.DataFrame) -> str:
        t = pd.DataFrame({
            "Start (UTC)": e["start_utc"].dt.strftime("%Y-%m-%d %H:%M"),
            "End (UTC)": e["end_utc"].dt.strftime("%Y-%m-%d %H:%M"),
            "Storm-level hours": e["storm_level_hours"],
            "Max Kp": e["max_kp"].round(1),
            "Min Dst (nT)": e["min_dst_nT"].round(0).astype("Int64"),
        })
        return md_table(t)

    yt = yearly[["year", "observed_hours", "storm_level_hours", "storm_level_pct", "max_kp",
                 "min_dst_nT", "storm_level_periods_started"]].copy()
    yt["max_kp"] = yt["max_kp"].round(1)
    yt["min_dst_nT"] = yt["min_dst_nT"].round(0).astype(int)
    yt.columns = ["Year", "Observed hours", "Storm-level hours", "% storm-level", "Max Kp",
                  "Min Dst (nT)", "Periods started"]

    med = cat_summary.pivot(index="variable", columns="activity_category", values="median")
    med = med[["Quiet", "Elevated", "Storm"]]
    med.insert(0, "Variable", [f"{VARIABLE_INFO[v]['label']} ({VARIABLE_INFO[v]['unit']})" for v in med.index])
    med = med.reset_index(drop=True)

    kp_top = top_correlations(corr, "kp", 3)
    dst_top = top_correlations(corr, "dst", 3)
    name = lambda c: VARIABLE_INFO[c]["label"]

    # Kp and Dst measure different things: how often do they agree?
    dst100 = df["dst"] <= -100
    dst50 = df["dst"] <= -50
    storm = df["kp_raw"] >= 50
    share_storm_with_dst50 = 100 * (storm & dst50).sum() / max(storm.sum(), 1)
    share_dst100_with_storm = 100 * (storm & dst100).sum() / max(dst100.sum(), 1)

    south = df["imf_bz_gsm"] < 0
    valid_bz = df["imf_bz_gsm"].notna()
    south_share = {c: 100 * (south & (df["activity_category"] == c)).sum() / max((valid_bz & (df["activity_category"] == c)).sum(), 1)
                   for c in ["Quiet", "Elevated", "Storm"]}

    longest = events.loc[events["storm_level_hours"].idxmax()]
    deepest = events.loc[events["min_dst_nT"].idxmin()]

    lines = [
        "# Findings and Insights",
        "",
        "_Every number below was computed from the attached dataset by `python -m src.run_pipeline`. "
        "Nothing is typed in by hand. Re-run the command to refresh this file._",
        "",
        "## 1. Dataset at a glance",
        f"- Observation window: **{df['timestamp'].min():%Y-%m-%d %H:%M} to {df['timestamp'].max():%Y-%m-%d %H:%M} UTC**, "
        f"**{n:,}** hourly rows with no duplicate timestamps and no missing hours.",
        f"- Highest Kp: **{df['kp'].max():.1f}**. Lowest Dst: **{df['dst'].min():.0f} nT** "
        f"({df.loc[df['dst'].idxmin(), 'timestamp']:%Y-%m-%d %H:%M} UTC).",
        f"- Storm-level hours (Kp \u2265 5): **{storm_hours:,}** ({100 * storm_hours / n:.2f}% of rows).",
        f"- Activity categories: Quiet {counts.get('Quiet', 0):,} h ({pct('Quiet'):.1f}%), "
        f"Elevated {counts.get('Elevated', 0):,} h ({pct('Elevated'):.1f}%), "
        f"Storm {counts.get('Storm', 0):,} h ({pct('Storm'):.1f}%).",
        f"- The Round 1 `storm` label agrees with Kp \u2265 5 in **{int(df['storm_label_matches_kp'].sum()):,} of {n:,}** rows.",
        "",
        "## 2. Contiguous storm-level periods",
        f"Consecutive hours with Kp \u2265 5 form **{len(events)}** contiguous storm-level periods. "
        "These are groupings of the hourly table, **not** independently identified physical storms. "
        "Kp updates every 3 hours, so the shortest possible period is 3 hours "
        f"(median period: {events['storm_level_hours'].median():.0f} h).",
        "",
        "Longest periods:",
        "",
        fmt_events(by_hours),
        "",
        "Lowest Dst inside a period:",
        "",
        fmt_events(by_dst),
        "",
        f"The longest period ({int(longest['storm_level_hours'])} h) began {longest['start_utc']:%Y-%m-%d} "
        f"and the lowest Dst inside any period ({deepest['min_dst_nT']:.0f} nT) occurred in the period starting "
        f"{deepest['start_utc']:%Y-%m-%d}.",
        "",
        "## 3. Year by year",
        "",
        md_table(yt),
        "",
        "Years with the most storm-level hours: "
        + ", ".join(f"**{int(r.year)}** ({int(r.storm_level_hours)} h, {r.storm_level_pct:.2f}%)" for r in top_years.itertuples())
        + f". Fewest: **{int(low_year['year'])}** ({int(low_year['storm_level_hours'])} h).",
        "",
        "These are descriptive counts for an 11-year window. They are **not** evidence of a long-term trend "
        "(no statistical trend test was performed, and 11 years covers only about one ~11-year solar cycle).",
        "",
        "## 4. What the measurements look like in each category (medians)",
        "",
        md_table(med),
        "",
        f"Share of valid hours with southward IMF Bz (< 0): Quiet {south_share['Quiet']:.1f}%, "
        f"Elevated {south_share['Elevated']:.1f}%, Storm {south_share['Storm']:.1f}%. "
        "Southward Bz is common in every category, so a single negative reading is not a storm signal.",
        "",
        "## 5. Kp and Dst do not always agree",
        f"- {share_storm_with_dst50:.1f}% of storm-level (Kp \u2265 5) hours also have Dst \u2264 \u221250 nT.",
        f"- {share_dst100_with_storm:.1f}% of hours with Dst \u2264 \u2212100 nT are also storm-level by Kp.",
        "Kp (a 3-hourly, mid-latitude disturbance index) and Dst (an hourly ring-current index) measure different "
        "aspects of geomagnetic activity, and Dst typically responds with a delay. The dashboard therefore keeps "
        "the Kp categories and the Dst reference lines separate.",
        "",
        "## 6. Correlations (Pearson, pairwise complete hourly data)",
        "- Strongest with Kp: " + "; ".join(f"{name(c)} (r = {v:+.2f})" for c, v in kp_top) + ".",
        "- Strongest with Dst: " + "; ".join(f"{name(c)} (r = {v:+.2f})" for c, v in dst_top) + ".",
        "Correlation describes association only. It does not show that one variable causes another, and because "
        "neighbouring hours are not independent (Kp is repeated for 3 hours), no significance claim is made.",
        "",
        "## 7. Data-quality notes that affect interpretation",
        f"- Missing values: speed {df['solar_wind_speed'].isna().sum():,}, density {df['proton_density'].isna().sum():,}, "
        f"Bz {df['imf_bz_gsm'].isna().sum():,}, |B| {df['magnetic_field'].isna().sum():,}, "
        f"pressure {df['flow_pressure'].isna().sum():,}, temperature {df['proton_temperature'].isna().sum():,} hours. "
        "Kp and Dst have none. Missing values are shown as gaps, never as zero.",
        "- Unusual values were flagged, not removed (see `outputs/outlier_summary.csv`).",
        "",
        "_See `docs/limitations.md` for what these results can and cannot support._",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    path = find_dataset_path()
    if path is None:
        raise SystemExit(f"Dataset not found. Put {RAW_FILENAME} inside {DATA_DIR} and run again.")
    print(f"Reading {path}")
    raw_path = DATA_DIR / RAW_FILENAME
    sha_before = file_sha256(raw_path) if raw_path.exists() else None

    df, log = load_dataset(path)
    events = find_storm_periods(df)
    yearly = yearly_activity_summary(df, events)
    cat_summary = category_feature_summary(df)
    corr = correlation_matrix(df)

    OUTPUT_DIR.mkdir(exist_ok=True)
    DOCS_DIR.mkdir(exist_ok=True)
    save_prepared(df)
    build_quality_report(df, log).to_csv(OUTPUT_DIR / "data_quality_report.csv", index=False)
    missing_summary(df).to_csv(OUTPUT_DIR / "missing_values_summary.csv", index=False)
    outlier_summary(df).to_csv(OUTPUT_DIR / "outlier_summary.csv", index=False)
    yearly.to_csv(OUTPUT_DIR / "yearly_activity_summary.csv", index=False)
    events.to_csv(OUTPUT_DIR / "historical_event_summary.csv", index=False)
    cat_summary.to_csv(OUTPUT_DIR / "category_feature_summary.csv", index=False)
    corr.round(4).to_csv(OUTPUT_DIR / "correlation_matrix_pearson.csv")
    (DOCS_DIR / "findings_and_insights.md").write_text(
        build_findings(df, events, yearly, cat_summary, corr), encoding="utf-8")

    if raw_path.exists():
        assert file_sha256(raw_path) == sha_before, "The original CSV changed - this must never happen."
        print(f"Original CSV unchanged. SHA-256: {sha_before}")
    print(f"Rows: {len(df):,} | storm-level hours: {int((df['kp_raw'] >= 50).sum()):,} | "
          f"contiguous storm-level periods: {len(events)}")
    print("Done. Files written to data/, outputs/ and docs/.")


if __name__ == "__main__":
    main()
