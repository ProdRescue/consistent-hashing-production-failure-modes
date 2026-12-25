import csv
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from chlab.regimes import run_all

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ORIGINAL = os.path.join(ROOT, "results", "original_published_run")


class PublishedResultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.results = run_all(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_rerun_matches_original_published_json(self):
        with open(os.path.join(ORIGINAL, "results.json")) as f:
            original = json.load(f)
        self.assertEqual(self.results, original)

    def test_rerun_matches_original_csv_files(self):
        for name in (
            "regime_a_uniform.csv",
            "regime_b_zipf_skew.csv",
            "regime_c_bounded_sensitivity.csv",
            "regime_d_node_failure.csv",
        ):
            with open(os.path.join(self.tmp.name, name), newline="") as f:
                fresh = list(csv.DictReader(f))
            with open(os.path.join(ORIGINAL, name), newline="") as f:
                stored = list(csv.DictReader(f))
            self.assertEqual(fresh, stored, name)

    def test_key_published_figures(self):
        zipf = [
            row for row in self.results["regime_b_zipf_skew"]
            if row["alpha"] == 1.2 and row["algorithm"] == "Ring (160 vnodes)"
        ][0]
        self.assertEqual(zipf["max_to_avg"], 13.9175)
        jump = [
            row for row in self.results["regime_d_node_failure"]
            if row["algorithm"] == "Jump Consistent Hash"
        ][0]
        self.assertEqual(jump["mid_node_removal_remap_pct"], 73.638)
        self.assertEqual(jump["tail_node_removal_remap_pct"], 1.531)


if __name__ == "__main__":
    unittest.main()
