# Scientific limitations

1. **Descriptive, not predictive.** The project does not predict future solar or geomagnetic storms and computes no risk score or probability.
2. **Historical, not real-time.** The "latest observation" is the last row of the uploaded CSV. No live NASA/NOAA data are used.
3. **Kp-based categories are a project classification.** Quiet / Elevated / Storm are simple Kp cut-offs, not an official scale.
4. **Kp is a 3-hourly index.** The hourly table repeats each Kp value three times, so "storm-level hours" are whole 3-hour intervals counted hour by hour. The minimum length of any period is 3 hours.
5. **Kp rounding.** `kp_raw / 10` gives 2.3 for the code 23, whose exact meaning is 2 and 1/3 (2.33). The thresholds 3 and 5 fall on exact codes (30, 50), so the classification is not affected.
6. **Kp and Dst differ.** Kp >= 5 and Dst <= -50 / -100 nT are on different scales, update at different rates and often differ in timing. They are never merged into one category.
7. **Contiguous periods are not independent storms.** Several storm-level periods can belong to one physical disturbance, and one long period can contain more than one.
8. **Correlation is not causation.** Neighbouring hours are strongly dependent, so no significance test is reported.
9. **Southward Bz is not a storm detector.** Bz is negative in roughly half of all hours; its effect depends on duration, speed and other conditions.
10. **Missing data.** Some solar-wind variables are missing in a small share of hours (see `outputs/missing_values_summary.csv`). Gaps are drawn as gaps, are excluded from statistics for that variable, and can slightly change medians, correlations and the extremes shown for that variable.
11. **Short observation window.** 2015 to 2025 is about one solar cycle. Year-to-year differences are described but no long-term trend is claimed or tested.
12. **Unusual values were kept.** Extreme speeds, fields and Dst values may be real storm-time conditions. They were flagged, not checked against the original NASA files in this project.
13. **Data origin.** The dashboard trusts the Round 1 CSV. It re-checks internal consistency but cannot independently confirm OMNI's own processing.
14. **Tool testing.** The charts and Streamlit interface were not rendered in the environment where the project was built (see README, "Testing status").
