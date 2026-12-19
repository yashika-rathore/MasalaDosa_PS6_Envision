# Findings and Insights

_Every number below was computed from the attached dataset by `python -m src.run_pipeline`. Nothing is typed in by hand. Re-run the command to refresh this file._

## 1. Dataset at a glance
- Observation window: **2015-01-01 00:00 to 2025-12-31 23:00 UTC**, **96,432** hourly rows with no duplicate timestamps and no missing hours.
- Highest Kp: **9.0**. Lowest Dst: **-406 nT** (2024-05-11 02:00 UTC).
- Storm-level hours (Kp ≥ 5): **2,232** (2.31% of rows).
- Activity categories: Quiet 76,872 h (79.7%), Elevated 17,328 h (18.0%), Storm 2,232 h (2.3%).
- The Round 1 `storm` label agrees with Kp ≥ 5 in **96,432 of 96,432** rows.

## 2. Contiguous storm-level periods
Consecutive hours with Kp ≥ 5 form **373** contiguous storm-level periods. These are groupings of the hourly table, **not** independently identified physical storms. Kp updates every 3 hours, so the shortest possible period is 3 hours (median period: 3 h).

Longest periods:

| Start (UTC) | End (UTC) | Storm-level hours | Max Kp | Min Dst (nT) |
| --- | --- | --- | --- | --- |
| 2024-05-10 15:00 | 2024-05-12 05:00 | 39 | 9.0 | -406 |
| 2025-06-02 06:00 | 2025-06-03 17:00 | 36 | 7.0 | -109 |
| 2023-02-26 18:00 | 2023-02-28 02:00 | 33 | 6.7 | -132 |
| 2025-09-30 00:00 | 2025-10-01 05:00 | 30 | 7.0 | -106 |
| 2015-06-22 15:00 | 2015-06-23 14:00 | 24 | 8.3 | -198 |

Lowest Dst inside a period:

| Start (UTC) | End (UTC) | Storm-level hours | Max Kp | Min Dst (nT) |
| --- | --- | --- | --- | --- |
| 2024-05-10 15:00 | 2024-05-12 05:00 | 39 | 9.0 | -406 |
| 2024-10-10 15:00 | 2024-10-11 14:00 | 24 | 8.7 | -333 |
| 2015-03-17 06:00 | 2015-03-18 02:00 | 21 | 7.7 | -234 |
| 2025-11-12 00:00 | 2025-11-12 14:00 | 15 | 8.7 | -217 |
| 2023-04-23 15:00 | 2023-04-24 11:00 | 21 | 8.3 | -213 |

The longest period (39 h) began 2024-05-10 and the lowest Dst inside any period (-406 nT) occurred in the period starting 2024-05-10.

## 3. Year by year

| Year | Observed hours | Storm-level hours | % storm-level | Max Kp | Min Dst (nT) | Periods started |
| --- | --- | --- | --- | --- | --- | --- |
| 2015 | 8760 | 387 | 4.42 | 8.3 | -234 | 59 |
| 2016 | 8784 | 234 | 2.66 | 6.3 | -116 | 47 |
| 2017 | 8760 | 219 | 2.5 | 8.3 | -148 | 41 |
| 2018 | 8760 | 78 | 0.89 | 7.3 | -176 | 15 |
| 2019 | 8760 | 63 | 0.72 | 6.3 | -68 | 12 |
| 2020 | 8784 | 9 | 0.1 | 5.7 | -68 | 3 |
| 2021 | 8760 | 78 | 0.89 | 7.7 | -105 | 17 |
| 2022 | 8760 | 162 | 1.85 | 6.7 | -92 | 36 |
| 2023 | 8760 | 243 | 2.77 | 8.3 | -213 | 40 |
| 2024 | 8784 | 291 | 3.31 | 9.0 | -406 | 36 |
| 2025 | 8760 | 468 | 5.34 | 8.7 | -217 | 67 |

Years with the most storm-level hours: **2025** (468 h, 5.34%), **2015** (387 h, 4.42%), **2024** (291 h, 3.31%). Fewest: **2020** (9 h).

These are descriptive counts for an 11-year window. They are **not** evidence of a long-term trend (no statistical trend test was performed, and 11 years covers only about one ~11-year solar cycle).

## 4. What the measurements look like in each category (medians)

| Variable | Quiet | Elevated | Storm |
| --- | --- | --- | --- |
| Dst index (nT) | -6.0 | -22.0 | -53.0 |
| Flow pressure (nPa) | 1.5 | 2.47 | 4.425 |
| IMF Bz (GSM) (nT) | 0.1 | -1.4 | -4.0 |
| Magnetic field magnitude (nT) | 4.8 | 6.9 | 11.7 |
| Proton density (cm⁻³) | 5.0 | 4.8 | 7.7 |
| Proton temperature (K) | 57011.0 | 142882.0 | 189602.0 |
| Solar wind speed (km/s) | 388.0 | 499.0 | 528.0 |

Share of valid hours with southward IMF Bz (< 0): Quiet 46.7%, Elevated 68.9%, Storm 79.8%. Southward Bz is common in every category, so a single negative reading is not a storm signal.

## 5. Kp and Dst do not always agree
- 54.2% of storm-level (Kp ≥ 5) hours also have Dst ≤ −50 nT.
- 78.4% of hours with Dst ≤ −100 nT are also storm-level by Kp.
Kp (a 3-hourly, mid-latitude disturbance index) and Dst (an hourly ring-current index) measure different aspects of geomagnetic activity, and Dst typically responds with a delay. The dashboard therefore keeps the Kp categories and the Dst reference lines separate.

## 6. Correlations (Pearson, pairwise complete hourly data)
- Strongest with Kp: Solar wind speed (r = +0.57); Dst index (r = -0.56); Magnetic field magnitude (r = +0.55).
- Strongest with Dst: Kp index (r = -0.56); Solar wind speed (r = -0.46); Magnetic field magnitude (r = -0.34).
Correlation describes association only. It does not show that one variable causes another, and because neighbouring hours are not independent (Kp is repeated for 3 hours), no significance claim is made.

## 7. Data-quality notes that affect interpretation
- Missing values: speed 721, density 862, Bz 432, |B| 406, pressure 870, temperature 768 hours. Kp and Dst have none. Missing values are shown as gaps, never as zero.
- Unusual values were flagged, not removed (see `outputs/outlier_summary.csv`).

_See `docs/limitations.md` for what these results can and cannot support._
