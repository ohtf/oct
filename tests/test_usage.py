# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.pilot import usage


class UsageTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "usage.tsv"

    def load(self, *rows):
        self.path.write_text("\t".join(usage.HEADER) + "\n" + "\n".join(rows), encoding="utf-8")
        return usage.read_usage(self.path)

    def test_held_out_volume_and_no_row_level_output(self):
        baseline = self.load("000002\tB\t100\t1\t1", "000001\tA\t100\t1\t1")
        target = self.load("000001\tPrivate text (finding)\t*\t1\t0", "000003\tC\t20\t0\t1")
        result = usage.compare(baseline, target, 1)
        self.assertEqual(result["common_identifiers_in_top_sets"], 0)
        self.assertEqual(result["target"]["inactive_at_end"], 1)
        self.assertEqual(result["target"]["first_rank_by_percent"]["90"], 2)
        self.assertEqual(result["target"]["published_additions"], 20)
        frozen = result["frozen_top_on_target"]["1"]
        self.assertAlmostEqual(frozen["percent"], 100 * 2.5 / 22.5)
        self.assertAlmostEqual(frozen["lower_percent"], 100 / 26)
        self.assertAlmostEqual(frozen["upper_percent"], 400 / 19)
        self.assertEqual(frozen["estimated_outside"], 20)
        group = result["target_by_description_suffix"]["finding"]
        self.assertEqual(group["within_frozen_top"]["1"]["percent"], 100)
        self.assertEqual(group["within_current_top"]["percent"], 0)
        for value in ("Private text", "000001", "000002", "000003"):
            self.assertNotIn(value, json.dumps(result))

    def test_ties_and_boundary_ranks(self):
        rows = self.load("12\tB\t10\t1\t0", "11\tA\t10\t1\t1")
        output = usage.profile(rows, (1, 2, 3))
        self.assertEqual(output["first_rank_by_percent"]["50"], 1)
        self.assertTrue(output["top"]["1"]["tie_at_cut"])
        self.assertEqual(output["top"]["2"]["lower_percent"], 100)
        self.assertNotIn("3", output["top"])
        for k in (0, -1, 3):
            with self.assertRaises(ValueError):
                usage.compare(rows, rows, k)

    def test_equalising_groups_uses_only_prior_year_rankings(self):
        baseline = self.load("1\tA (finding)\t50\t1\t1", "2\tB (finding)\t40\t1\t1",
                             "3\tC (disorder)\t10\t1\t1")
        target = self.load("1\tA (finding)\t20\t1\t1", "2\tB (finding)\t60\t1\t1",
                           "3\tC (disorder)\t10\t1\t1", "4\tD (disorder)\t10\t1\t1")
        result = usage.compare(baseline, target, 2)
        self.assertEqual(result["frozen_top_on_target"]["2"]["percent"], 80)
        self.assertEqual(result["frozen_balanced_on_target"]["percent"], 30)
        self.assertEqual(result["target_by_description_suffix"]["disorder"]
                         ["within_frozen_balanced"]["percent"], 50)
        self.assertEqual(usage.balanced_selection(baseline, 3), {"1", "2", "3"})

    def test_inconsistent_denominators_are_rejected(self):
        row = "123\tA\t10\t1\t1"
        for bad in ("", "1\tA\t0\t1\t0", "1\tA\t5\t0\t1", "1\tA\t10\t1\tX",
                    "1\tA\t-1\t0\t1", "1\tA\tNA\t1\t1", row, "A\tA\t10\t1\t0"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.load(bad, row)
        with self.assertRaises(ValueError):
            self.load()
