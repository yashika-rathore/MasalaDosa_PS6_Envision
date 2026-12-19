# Methodology

## 1. Data source
The dashboard uses only the Round 1 file `SolarShield_Master_2015_2025.csv`, built in the Round 1 notebook
from NASA OMNI hourly CDF files (2015 to 2025). No Kaggle, synthetic or downloaded replacement data is used.
The original file is only ever **read**; `python -m src.run_pipeline` checks its SHA-256 fingerprint before and after to prove it did not change.

## 2. Processing steps (`src/data_preparation.py`)
| Step | What is done | Why |
| --- | --- | --- |
| 1 | Parse `timestamp` as UTC | The CSV timestamps end in `+00:00` |
| 2 | Sort chronologically | Time-series charts and period detection need order |
| 3 | Drop duplicate timestamps (keep first), count them | None found in this dataset; the check protects other inputs |
| 4 | Convert measurement columns to numbers | Text would break statistics |
| 5 | Keep missing values empty (NaN) | Zero is a real physical value, so filling gaps with 0 would be wrong |
| 6 | `kp = kp_raw / 10` | OMNI stores Kp x 10 |
| 7 | `activity_category` from Kp | Quiet < 3, Elevated 3 to <5, Storm >= 5 (uses the integer raw code, so no float rounding issues) |
| 8 | `dst_level` | Reference bands: above -50 nT, -50 to -100 nT, -100 nT or lower |
| 9 | Compare the Round 1 `storm` label with Kp >= 5 | Confirms the label is consistent |
| 10 | Recompute `year` from the timestamp | Cross-check against the supplied column |

Running the pipeline twice on the same file gives identical results (covered by a unit test).

## 3. Validation (`src/data_validation.py`)
Checks: required columns, UTC marker, duplicates, hourly continuity (expected rows vs present rows), valid OMNI Kp codes,
Kp constant inside each 3-hour block, storm-label agreement, missing-value stretches, IQR-based unusual values,
and a comparison with the headline figures quoted in the project brief. Results: `outputs/data_quality_report.csv`,
`outputs/missing_values_summary.csv`, `outputs/outlier_summary.csv`.
Unusual values are **flagged, never removed**.

## 4. Contiguous storm-level periods (`src/event_analysis.py`)
A period is a maximal run of consecutive hourly rows where Kp >= 5. A time gap between rows ends a period.
For each period the table stores start, last storm-level hour, storm-level hours, number of 3-hour Kp intervals,
maximum Kp, minimum Dst (and when), maximum solar-wind speed and minimum Bz **inside the period**.
These are called *contiguous storm-level periods*, not storms: no independent physical event-identification method is used.

## 5. Yearly summary
Per calendar year: observed hours, hours per category, mean/max Kp, min/mean Dst, hours at Dst <= -50 and <= -100 nT,
mean speed and Bz, periods started and the longest period. "Most active years" are ranked by storm-level hours.
This is a description of observed counts, not a trend analysis.

## 6. Visualisation choices (`src/visualizations.py`)
* Line charts use WebGL (`Scattergl`) so 96,432 points stay responsive.
* The sidebar can show Hourly, Daily or Weekly values. For Daily/Weekly: mean for most variables, **maximum for Kp**, **minimum for Dst**, so storm peaks are not averaged away.
* Bz is split into northward and southward traces with a zero line.
* Kp chart: step line, a dashed Kp = 5 line, red markers for storm-level hours.
* Dst chart: reference lines at -50 and -100 nT, titled as separate from the Kp categories.
* Category comparison: box (default) or violin plots (sampled to 20,000 points per category with a fixed seed).
* Correlation heatmap: Pearson or Spearman, pairwise-complete observations.
* Category filter: unselected hours are blanked in line charts (gaps stay visible) and removed from statistics.

## 7. Filters and statistics
Global figures always use the full dataset. Figures labelled "Selected" use the chosen date range and categories.
Periods that overlap the chosen dates are shown in full (not cut at the boundaries).

## 8. Risk Monitoring page
Descriptive only. It shows the last row of the dataset (or any timestamp the user picks), compares each value with the
dataset's own distribution (percentiles) and the previous 24 hours, and states the Kp category. It does not compute a score,
probability or forecast.
