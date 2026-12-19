# SolarShield AI - Round 2: Geomagnetic Activity and Risk Monitoring Dashboard

## What is SolarShield AI?
A Streamlit + Plotly dashboard for **Problem Statement 6 (Solar-Wind / Geomagnetic Storm Analysis)**. It explores 11 years
(2015-2025) of hourly NASA OMNI solar-wind and geomagnetic measurements prepared in Round 1.

> **It is historical analysis only.** It does not use live data and does not predict future storms.

## What Round 2 asks for, and where it is in the dashboard
| Round 2 requirement | Where to find it |
| --- | --- |
| Plot solar-wind and magnetic-field measurements over time | Page 2 (speed, density, Bz, field, pressure, temperature) |
| Visualise geomagnetic activity levels and historical event periods | Page 3 (Kp, Dst, category share, yearly chart, period table, period deep-dive) |
| Compare measurements across activity categories | Page 4 (box/violin plots, correlation heatmap, data-driven observations) |
| Interactive timeline and risk-monitoring dashboard | Date/category/resolution filters, zoom and range slider, Page 5 |
| Highlight patterns and explain limitations | Page 4 observations, Page 6 limitations, `docs/` |

## Project contents
```
SolarShield_AI_Round2/
  README.md  requirements.txt  run_dashboard.bat  run_dashboard.sh
  .streamlit/config.toml        dark theme
  data/                         original CSV (unchanged), prepared CSV, README_DATA.md
  dashboard/                    app.py, config.py, interpretation.py
  src/                          data_preparation, data_validation, event_analysis, visualizations, run_pipeline
  outputs/                      generated CSV reports (from the real data)
  notebooks/round2_analysis.ipynb
  docs/                         methodology, findings_and_insights, limitations, presentation_script
  tests/test_data_pipeline.py
```

## Run it (beginner steps)
1. **Install Python 3.10 or newer** from https://www.python.org/downloads/ . On Windows, tick **"Add python.exe to PATH"** in the installer.
3. **Start the dashboard**
   * **Windows:** double-click `run_dashboard.bat`.
   * **macOS / Linux:** open a terminal in the folder and run `bash run_dashboard.sh`.

   The first run creates a private environment and installs the packages (a few minutes, internet needed). A browser tab opens at `http://localhost:8501`.
   If Streamlit asks for an email address, just press Enter.
4. **Stop it** by closing the black window (or Ctrl+C).

### Manual way (if you prefer)
```
cd SolarShield_AI_Round2
python -m venv .venv
.venv\Scripts\activate          (Windows)      source .venv/bin/activate   (macOS/Linux)
pip install -r requirements.txt
python -m streamlit run dashboard/app.py
```

### Regenerate the outputs and tests (optional)
```
python -m src.run_pipeline                  # rebuilds data/ prepared CSV, outputs/*.csv, docs/findings_and_insights.md
python -m unittest discover -s tests -v     # runs the 25 tests
```

## Navigating the dashboard
* **Sidebar:** page menu, date range (UTC), activity categories, chart time resolution, **Reset filters**.
* **Resolution:** Daily is the default because it loads fastest. Switch to Hourly and narrow the date range to see full detail.
* **Charts:** drag to zoom, hover for exact values, double-click to reset zoom, use the 1M/6M/1Y/All buttons and the range slider under the long timelines. Pressure, density and temperature charts have a Linear/Log toggle.
* **Downloads:** page 3 (event summary) and page 6 "Downloads" tab (filtered data and event summary).
* **KPI labels:** "Whole dataset" cards never change; cards starting with "Selected" follow your filters.

## How to read each visualisation
| Chart | How to read it |
| --- | --- |
| Solar wind speed | Higher = faster wind (km/s). Fast streams are common in disturbed hours but speed alone does not decide activity. |
| IMF Bz | Orange = southward (negative), blue = northward. The white dashed line is zero. Long southward stretches matter more than single hours. |
| Proton density, field, pressure, temperature | Context for solar-wind conditions; spikes often mark passing disturbances. Use the log toggle for wide ranges. |
| Kp timeline | 3-hourly index 0-9. Dashed line = Kp 5. Red dots and shading = storm-level hours. |
| Dst timeline | Hourly ring-current index; more negative = stronger disturbance. -50/-100 nT lines are Dst reference levels, **not** the Kp rule. |
| Category donut/bar | Share of hours that are Quiet / Elevated / Storm. |
| Yearly chart | Storm-level hours per year (bars) and their share of observed hours (line). Not a trend test. |
| Period table / timeline | Each row/dot is a contiguous run of Kp >= 5 hours. Dot size = hours, colour = max Kp. |
| Box / violin plots | Distribution of each variable inside each category. |
| Correlation heatmap | Strength of association (-1 to +1). Association is not causation. |
| Risk Monitoring | Describes one historical observation against the dataset's own history. |

## Troubleshooting
| Problem | Fix |
| --- | --- |
| "Python was not found" | Re-install Python and tick **Add python.exe to PATH**; reopen the folder and run again. |
| Package installation fails | Check your internet connection; try again. Corporate/college networks may block `pip`. |
| "Dataset not found" in the browser | Copy `SolarShield_Master_2015_2025.csv` into the `data` folder, then refresh. |
| "No module named ..." | You are not using the project's environment. Use `run_dashboard.bat/.sh`, or activate `.venv` first. |
| Port already in use | Close other dashboards, or run `python -m streamlit run dashboard/app.py --server.port 8502`. |
| Charts feel slow | Choose Daily or Weekly resolution, or select a shorter date range. |
| Browser does not open | Open `http://localhost:8501` yourself. |
| Error mentioning `width="stretch"` | Your Streamlit is too old: `pip install --upgrade streamlit`. |

## Testing status (please read)
Verified in the build environment, using your real CSV:
* all Python files compile; the data pipeline, validation, event detection and yearly summaries ran on the full dataset;
* 25 unit tests pass (Kp conversion, categories, UTC parsing, duplicates, missing values, label check, event detection, filters, real-data checks);
* the dashboard code was executed page by page with stand-in versions of Streamlit and Plotly (27 page and filter scenarios, including empty selections) to catch logic errors.

**Not verified:** the build environment had no internet, so real Streamlit and Plotly could not be installed. **The live dashboard UI and the Plotly charts have not been rendered or visually checked.** The first run on your laptop is the real test; use the checklist in the hand-over message and report any error text.
