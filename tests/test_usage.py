# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.pilot import releases, trends, usage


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

    def test_decode_quoted_descriptions_before_suffix_and_spelling_comparisons(self):
        self.load('001\t"Example ""a"" (inner) (procedure)"\t100\t1\t1',
                  '002\t"""B"" (finding)"\t*\t1\t0', '003\t"No suffix"\t10\t0\t1')
        self.assertEqual(list(usage.records(self.path)), [
            (usage.Addition("001", 100, "procedure", True), 'Example "a" (inner) (procedure)', 'Example "a" (inner)'),
            (usage.Addition("002", None, "finding", False), '"B" (finding)', '"B"'),
            (usage.Addition("003", 10, "other", True), "No suffix", "No suffix"),
        ])
        rows = usage.read_usage(self.path, lambda s: int(s == 'Example "a" (inner)'))
        self.assertEqual(usage.overlap(rows)["procedure"]["any_wording_match"]["percent"], 100)
        for text in ('""', '" "', 'A "B"', '"A "B""', 'A"', '"A', '"A" (finding)', '"A\tB"', '"A\nB"'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.load(f"1\t{text}\t10\t1\t1")
        for bad in ('"01"\tA\t10\t1\t1', '1\tA\t"10"\t1\t1', '1\tA\t10\t"1"\t1'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.load(bad)

    def test_series_uses_only_earlier_sets_and_counts_entrants_once(self):
        first = self.load("000001\tA\t90\t1\t1", "000002\tB\t10\t1\t1")
        second = self.load("000002\tB\t80\t1\t1", "000001\tA\t20\t1\t1")
        third = self.load("000001\tA\t60\t1\t0", "000003\tPrivate\t40\t1\t1")
        result = trends.compare([("a", first), ("b", second), ("c", third)], 1)
        self.assertEqual(result["distinct_in_any_top_set"], 2)
        b = result["holdouts"]["b"]
        self.assertEqual(b["first_time_in_any_top_set"], 1)
        self.assertEqual(b["entering_top_absent_from_previous_file"], 0)
        self.assertEqual(b["all_prior_top_sets_on_target"]["percent"], 20)
        c = result["holdouts"]["c"]
        self.assertEqual(c["initial_top_on_target"]["percent"], 60)
        self.assertEqual(c["comparison"]["frozen_top_on_target"]["1"]["percent"], 0)
        self.assertEqual(c["first_previous_rank_by_target_percent"]["50"], 2)
        self.assertIsNone(c["first_previous_rank_by_target_percent"]["80"])
        self.assertEqual(c["entering_top_since_previous"], 1)
        self.assertEqual(c["first_time_in_any_top_set"], 0)
        self.assertEqual(c["absent_from_previous_file"]["percent"], 40)
        self.assertEqual(c["prior_top_union_size"], 2)
        for hidden in ("000001", "000002", "000003", "Private"):
            self.assertNotIn(hidden, json.dumps(result))

    def test_target_totals_for_all_possible_tie_breaks(self):
        rows = self.load("1\tA\t40\t1\t1", "2\tB\t20\t1\t1", "3\tC\t20\t1\t1", "4\tD\t20\t1\t1")
        counts = {"1": 20, "3": 10, "4": 70}
        self.assertEqual(trends.tie_range(rows, counts, 3), {
            "boundary_size": 3, "places": 2, "lowest_percent": 30, "highest_percent": 100,
        })
        self.assertEqual(trends.tie_range(rows, counts, 4)["lowest_percent"], 100)
        self.assertEqual(trends.entry_rank(rows, {"1": 2.5}), dict.fromkeys(map(str, usage.TARGETS), 1))

    def test_requires_different_ordered_years_and_valid_cut(self):
        rows = self.load("1\tA\t20\t1\t1")
        for years, k in [([], 1), (["a"], 1), (["a", "a"], 1), (["b", "a"], 1),
                         (["a", "b"], 0), (["a", "b"], 2)]:
            with self.subTest(years=years, cut=k), self.assertRaises(ValueError):
                trends.compare(((y, rows) for y in years), k)
        self.assertEqual(releases.GP_SERIES[-2:], releases.GROUPS["gp"])
        self.assertEqual([a.filename for a in releases.GP_SERIES],
                         [f"gp-{y}-{(y + 1) % 100:02d}.tsv" for y in range(2019, 2026)])
