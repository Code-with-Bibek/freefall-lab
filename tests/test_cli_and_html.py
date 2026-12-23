import csv
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from freefall_lab.cli import main
from freefall_lab.html_demo import render_html
from freefall_lab import Scenario, simulate


class TestCli(unittest.TestCase):
    def test_simulate_csv_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = os.path.join(tmp, "out.csv")
            json_path = os.path.join(tmp, "out.json")
            rc = main(["simulate", "--preset", "belly",
                       "--csv", csv_path, "--json", json_path])
            self.assertEqual(rc, 0)
            with open(csv_path, newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertGreater(len(rows), 100)
            self.assertIn("speed_mps", rows[0])
            with open(json_path) as fh:
                data = json.load(fh)
            self.assertEqual(data["summary"]["name"], "belly")
            self.assertGreater(len(data["samples"]), 100)

    def test_compare_runs(self):
        self.assertEqual(main(["compare"]), 0)

    def test_invalid_cli_input_fails_closed(self):
        self.assertEqual(main(["simulate", "--mass", "-5"]), 2)
        self.assertEqual(main(["simulate", "--exit-altitude", "500",
                               "--deploy-altitude", "900"]), 2)

    def test_demo_html_written_with_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "demo.html")
            self.assertEqual(main(["demo-html", "--output", path]), 0)
            with open(path, encoding="utf-8") as fh:
                page = fh.read()
            self.assertIn("Freefall Lab", page)
            self.assertIn('"belly"', page)
            self.assertIn("opening_shock_g", page)
            self.assertNotIn("http://", page)
            self.assertNotIn("https://", page)  # no CDN / external assets


class TestHtmlDemo(unittest.TestCase):
    def test_render_contains_real_numbers(self):
        result = simulate(Scenario.preset("head-down"))
        page = render_html([result])
        self.assertIn(str(result.summary["max_speed_kmh"]), page)
        self.assertIn("<canvas", page)

    def test_render_empty_raises(self):
        with self.assertRaises(ValueError):
            render_html([])


if __name__ == "__main__":
    unittest.main()
