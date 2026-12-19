# Presentation / demo script (about 4 minutes)

_Numbers below come from `docs/findings_and_insights.md`. If you change the data, re-run `python -m src.run_pipeline` and update them._

## Suggested order of pages
Overview -> Geomagnetic Activity -> Solar Wind Monitoring -> Comparative Analysis -> Risk Monitoring -> Data & Methodology

## Script

**0:00 - Overview (30 s)**
"SolarShield AI is a Geomagnetic Activity and Risk Monitoring Dashboard built from our Round 1 NASA OMNI dataset: 96,432 hourly observations from 2015 to 2025.
It is a historical analysis tool. It does not use live data and does not forecast storms."
Point at the KPI cards: highest Kp 9.0, lowest Dst -406 nT, 2,232 storm-level hours (2.31%).

**0:30 - Geomagnetic Activity (60 s)**
"We define storm-level as Kp 5 or higher. The Kp chart shows these hours in red, and the Dst chart shows a different index with its own reference lines at -50 and -100 nT."
Scroll to the period table: "Consecutive storm-level hours form 373 contiguous storm-level periods. We deliberately do not call them independent storms."
Open the deep-dive for the longest one: 10 to 12 May 2024, 39 storm-level hours, max Kp 9.0, Dst down to -406 nT.
Mention the yearly chart: most storm-level hours in 2025, fewest in 2020 - "we describe this but do not claim a trend."

**1:30 - Solar Wind Monitoring (45 s)**
"Here are speed, density, Bz, field strength, pressure and temperature. Use the sidebar date range, set the resolution to Hourly and zoom into May 2024."
Explain Bz: "Sustained southward, negative Bz can support stronger coupling with Earth's magnetic field, but negative Bz alone does not guarantee a storm - it is negative in about half of all hours."

**2:15 - Comparative Analysis (45 s)**
"Across Quiet, Elevated and Storm hours, median speed rises from 388 to 499 to 528 km/s and median Bz moves from 0.1 to -1.4 to -4.0 nT."
Show the heatmap: "These are associations, not causes."

**3:00 - Risk Monitoring (30 s)**
"This panel describes the last observation in the file, 31 December 2025, 23:00 UTC. It is clearly labelled historical. It tells you the Kp category and how the values compare with the rest of the dataset, nothing more."

**3:30 - Methodology and limitations (30 s)**
"Missing values are shown as gaps, never zero; outliers are flagged, not deleted; the original CSV is untouched. The limitations are listed on the last page."

## Questions judges may ask
* **Is this a predictor?** No. It is descriptive monitoring of historical data.
* **Why Kp >= 5?** It is the project's storm-level definition; Round 1 labels used the same rule and the dashboard re-verifies it (all 96,432 rows agree).
* **Why not call them storms?** Consecutive hours are not independent physical events.
* **Why two indices?** Kp (3-hourly, ground disturbance) and Dst (hourly ring current) describe different aspects and do not always agree.
* **What about missing data?** Under 1% per variable; shown as gaps and excluded from statistics.
