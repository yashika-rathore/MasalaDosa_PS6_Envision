"""
Tests for the data pipeline.  Run from the project folder with:

    python -m unittest discover -s tests -v

(pytest also works if you have it: python -m pytest tests)

Small hand-made tables check the LOGIC; the last class checks the REAL dataset
and is skipped automatically if the CSV is not in the data folder.
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import data_preparation as prep                      # noqa: E402
from src.data_validation import build_quality_report, missing_summary  # noqa: E402
from src.event_analysis import (                              # noqa: E402
    events_overlapping, find_storm_periods, yearly_activity_summary,
)


def make_raw(kp_raw, start="2020-01-01 00:00:00+00:00", **overrides):
    """Build a tiny raw table with the same columns as the Round 1 CSV."""
    n = len(kp_raw)
    raw = pd.DataFrame({
        "timestamp": pd.date_range(start, periods=n, freq="h").astype(str),
        "solar_wind_speed": np.full(n, 400.0), "proton_density": np.full(n, 5.0),
        "imf_bz_gsm": np.full(n, -1.0), "magnetic_field": np.full(n, 5.0),
        "flow_pressure": np.full(n, 2.0), "proton_temperature": np.full(n, 1e5),
        "kp_raw": np.array(kp_raw, dtype=float), "dst": np.full(n, -10.0),
        "storm": (np.array(kp_raw) >= 50).astype(int), "year": 2020,
    })
    for k, v in overrides.items():
        raw[k] = v
    return raw


class TestPreparation(unittest.TestCase):
    def test_kp_conversion(self):
        df, _ = prep.prepare_dataset(make_raw([0, 23, 47, 50, 90]))
        self.assertEqual(list(df["kp"].round(1)), [0.0, 2.3, 4.7, 5.0, 9.0])

    def test_activity_category_boundaries(self):
        df, _ = prep.prepare_dataset(make_raw([27, 30, 47, 50, 53]))
        self.assertEqual(list(df["activity_category"].astype(str)),
                         ["Quiet", "Elevated", "Elevated", "Storm", "Storm"])

    def test_timestamps_are_utc_and_sorted(self):
        raw = make_raw([0, 10, 20]).iloc[::-1].reset_index(drop=True)   # scrambled order
        df, log = prep.prepare_dataset(raw)
        self.assertEqual(str(df["timestamp"].dt.tz), "UTC")
        self.assertTrue(df["timestamp"].is_monotonic_increasing)
        self.assertFalse(log["input_was_sorted"])

    def test_duplicates_dropped_and_counted(self):
        raw = pd.concat([make_raw([0, 10, 20]), make_raw([0])], ignore_index=True)
        df, log = prep.prepare_dataset(raw)
        self.assertEqual(len(df), 3)
        self.assertEqual(log["duplicate_timestamps_dropped"], 1)

    def test_missing_values_stay_missing_not_zero(self):
        raw = make_raw([0, 10, 20], solar_wind_speed=[400.0, np.nan, 410.0])
        df, _ = prep.prepare_dataset(raw)
        self.assertTrue(np.isnan(df.loc[1, "solar_wind_speed"]))
        self.assertEqual(int(df["solar_wind_speed"].isna().sum()), 1)

    def test_text_in_numeric_column_becomes_missing(self):
        raw = make_raw([0, 10, 20], solar_wind_speed=["400", "bad", "410"])
        df, log = prep.prepare_dataset(raw)
        self.assertTrue(np.isnan(df.loc[1, "solar_wind_speed"]))
        self.assertEqual(log["non_numeric_values_turned_missing"]["solar_wind_speed"], 1)

    def test_storm_label_check_detects_disagreement(self):
        raw = make_raw([0, 50, 60], storm=[0, 0, 1])      # second row is mislabelled
        df, _ = prep.prepare_dataset(raw)
        self.assertEqual(list(df["storm_label_matches_kp"]), [True, False, True])

    def test_missing_required_column_gives_clear_error(self):
        with self.assertRaises(prep.DataFormatError):
            prep.prepare_dataset(make_raw([0, 10]).drop(columns=["dst"]))

    def test_dst_levels(self):
        raw = make_raw([0, 0, 0, 0], dst=[-10.0, -50.0, -99.0, -100.0])
        df, _ = prep.prepare_dataset(raw)
        self.assertEqual(list(df["dst_level"]), [
            "Above -50 nT", "-50 to -100 nT", "-50 to -100 nT", "-100 nT or lower"])

    def test_preparing_twice_gives_same_result(self):
        df1, _ = prep.prepare_dataset(make_raw([0, 30, 50, 70]))
        df2, _ = prep.prepare_dataset(df1.assign(timestamp=df1["timestamp"].astype(str)))
        pd.testing.assert_frame_equal(df1, df2)

    def test_save_prepared_refuses_to_overwrite_original(self):
        df, _ = prep.prepare_dataset(make_raw([0, 10]))
        with self.assertRaises(ValueError):
            prep.save_prepared(df, ROOT / "data" / prep.RAW_FILENAME)


class TestEvents(unittest.TestCase):
    def test_contiguous_periods_and_metrics(self):
        kp = [0, 50, 53, 90, 0, 0, 57, 0]
        raw = make_raw(kp, dst=[-5, -30, -80, -150, -20, -5, -60, -5])
        df, _ = prep.prepare_dataset(raw)
        ev = find_storm_periods(df)
        self.assertEqual(len(ev), 2)
        first = ev.iloc[0]
        self.assertEqual(first["storm_level_hours"], 3)
        self.assertEqual(first["max_kp"], 9.0)
        self.assertEqual(first["min_dst_nT"], -150.0)
        self.assertEqual(ev.iloc[1]["storm_level_hours"], 1)

    def test_time_gap_splits_a_period(self):
        raw = make_raw([50, 50, 50, 50])
        raw = raw.drop(index=2).reset_index(drop=True)     # remove one hour in the middle
        df, _ = prep.prepare_dataset(raw)
        self.assertEqual(len(find_storm_periods(df)), 2)

    def test_no_storm_gives_empty_table(self):
        df, _ = prep.prepare_dataset(make_raw([0, 10, 20]))
        self.assertTrue(find_storm_periods(df).empty)

    def test_overlap_filter(self):
        df, _ = prep.prepare_dataset(make_raw([0, 50, 50, 0, 0, 0]))
        ev = find_storm_periods(df)
        inside = events_overlapping(ev, df["timestamp"].min(), df["timestamp"].max())
        outside = events_overlapping(ev, pd.Timestamp("2021-01-01", tz="UTC"), pd.Timestamp("2021-02-01", tz="UTC"))
        self.assertEqual(len(inside), 1)
        self.assertEqual(len(outside), 0)

    def test_yearly_summary_counts(self):
        df, _ = prep.prepare_dataset(make_raw([0, 30, 50, 50]))
        y = yearly_activity_summary(df)
        self.assertEqual(int(y.loc[0, "storm_level_hours"]), 2)
        self.assertEqual(int(y.loc[0, "elevated_hours"]), 1)
        self.assertEqual(int(y.loc[0, "observed_hours"]), 4)


class TestQualityReport(unittest.TestCase):
    def test_report_flags_a_label_mismatch(self):
        df, log = prep.prepare_dataset(make_raw([0, 50, 60], storm=[0, 0, 1]))
        rep = build_quality_report(df, log)
        row = rep[rep["check"] == "Rows where 'storm' disagrees with Kp >= 5"].iloc[0]
        self.assertEqual(row["status"], "FAIL")

    def test_missing_summary_counts_gap_runs(self):
        raw = make_raw([0] * 6, imf_bz_gsm=[1, np.nan, np.nan, 1, np.nan, 1])
        df, _ = prep.prepare_dataset(raw)
        ms = missing_summary(df).set_index("column")
        self.assertEqual(ms.loc["imf_bz_gsm", "missing_count"], 3)
        self.assertEqual(ms.loc["imf_bz_gsm", "longest_missing_stretch_hours"], 2)


@unittest.skipUnless((ROOT / "data" / prep.RAW_FILENAME).exists(), "real CSV not in data folder")
class TestRealDataset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df, cls.log = prep.load_dataset(ROOT / "data" / prep.RAW_FILENAME)
        cls.events = find_storm_periods(cls.df)

    def test_hourly_and_unique(self):
        steps = self.df["timestamp"].diff().dropna()
        self.assertTrue((steps == pd.Timedelta(hours=1)).all())
        self.assertFalse(self.df["timestamp"].duplicated().any())

    def test_round1_storm_label_matches_kp_rule(self):
        self.assertTrue(self.df["storm_label_matches_kp"].all())

    def test_categories_partition_all_rows(self):
        counts = self.df["activity_category"].value_counts()
        self.assertEqual(int(counts.sum()), len(self.df))
        self.assertEqual(int(counts["Storm"]), int((self.df["kp_raw"] >= 50).sum()))

    def test_event_hours_add_up_to_storm_hours(self):
        self.assertEqual(int(self.events["storm_level_hours"].sum()), int((self.df["kp_raw"] >= 50).sum()))

    def test_events_do_not_overlap_and_are_ordered(self):
        self.assertTrue((self.events["start_utc"].iloc[1:].values > self.events["end_utc"].iloc[:-1].values).all())

    def test_missing_values_were_not_filled(self):
        raw = pd.read_csv(ROOT / "data" / prep.RAW_FILENAME)
        self.assertEqual(int(self.df["solar_wind_speed"].isna().sum()), int(raw["solar_wind_speed"].isna().sum()))

    def test_original_csv_is_not_the_prepared_file(self):
        self.assertNotEqual(prep.RAW_FILENAME, prep.PREPARED_FILENAME)


if __name__ == "__main__":
    unittest.main(verbosity=2)
