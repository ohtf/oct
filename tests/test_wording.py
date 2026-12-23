# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Synthetic controls for GP spelling ambiguity and changes between releases."""

import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.pilot import sources, usage, wording


class WordingTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.previous = self.make("previous", [
            ("000001", "Private (finding)", 30, 1),
            ("000002", "PRIVATE (other)", 40, 1),
            ("000003", "Two  words (finding)", 50, 1),
            ("000004", "Retained (example)", 60, 1),
            ("000005", "Old", "*", 1),
        ])
        self.current = self.make("current", [
            ("000001", "Private (finding)", 100, 1),
            ("000002", "PRIVATE (disorder)", "*", 0),
            ("000003", "Two words (finding)", 50, 1),
            ("000004", "Retained (example)", 40, 1),
            ("000005", "New", 30, 1),
            ("000006", "Testing (inner) (finding)", 80, 1),
        ])
        self.candidates = [sources.Candidate("SYMP", str(n), text, True) for n, text in enumerate(
            ["Private", "two Words", "Retained", "RETAINED", "Testing (inner)", "Testing"])]

    def make(self, name, rows):
        path = self.directory / (name + ".tsv")
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, delimiter="\t")
            writer.writerow(usage.HEADER)
            for key, text, count, end in rows:
                writer.writerow([key, text, count, 1, end])
        return path

    def test_uniqueness_precedes_rank_and_group_restrictions(self):
        result = wording.compare(self.previous, self.current, self.candidates, 2)
        all_rows = result["all"]
        self.assertEqual(all_rows["full_normalised"]["spellings_with_multiple_identifiers"], 0)
        self.assertEqual(all_rows["suffix_removed"]["affected"]["identifiers"], 0)
        duplicates = all_rows["suffix_removed_normalised"]
        self.assertEqual(duplicates["spellings_with_multiple_identifiers"], 1)
        self.assertEqual(duplicates["affected"]["identifiers"], 2)
        self.assertEqual(duplicates["affected"]["estimated_additions"], 102.5)
        scope = all_rows["matches"]["all"]
        self.assertEqual(scope["estimated_additions"], 302.5)
        self.assertEqual(scope["normalised"]["identifiers"], 5)
        self.assertEqual(scope["verbatim_after_suffix_removal"]["identifiers"], 3)
        self.assertEqual(scope["fold_first_character_only"]["identifiers"], 3)
        self.assertEqual(scope["fold_case_only"]["identifiers"], 5)
        self.assertEqual(scope["unique_both"]["estimated_additions"], 130)
        self.assertEqual(scope["unique_both_and_verbatim"]["estimated_additions"], 80)
        for group in ("finding", "top_2"):
            summary = all_rows["matches"][group]
            self.assertEqual(summary["unique_both_and_verbatim"]["identifiers"], 1)
            self.assertEqual(summary["normalised"]["percent"], 100)
        self.assertEqual(all_rows["matches"]["top_2"]["unique_both"]["identifiers"], 1)
        active = result["active_at_end_only"]
        self.assertEqual(active["matches"]["all"]["estimated_additions"], 300)
        self.assertEqual(active["matches"]["top_2"]["unique_both"]["percent"], 100)
        for value in ("Private", "000001", "Old", "SYMP", "Testing", "inner", "Retained", "RETAINED"):
            self.assertNotIn(value, json.dumps(result))
        self.assertEqual(set(self.directory.iterdir()), {self.previous, self.current})

    def test_first_character_case_and_spacing_remain_separate(self):
        target = self.make("case", [
            ("01", "aBc", 10, 1), ("02", "ABc", 20, 1), ("03", "ABC", 30, 1),
            ("04", "A  B", 40, 1), ("05", "A B", 50, 1),
        ])
        candidates = [sources.Candidate("SYMP", str(i), text, False)
                      for i, text in enumerate(["ABc", "a B"])]
        summary = wording.compare(self.previous, target, candidates, 5)["all"]["matches"]["all"]
        self.assertEqual(summary["verbatim_after_suffix_removal"]["estimated_additions"], 20)
        self.assertEqual(summary["fold_first_character_only"]["estimated_additions"], 80)
        self.assertEqual(summary["fold_case_only"]["estimated_additions"], 110)
        self.assertEqual(summary["normalised"]["estimated_additions"], 150)
        self.assertEqual(summary["unique_both"]["estimated_additions"], 0)

    def test_each_later_identifier_contributes_once_including_new_and_suppressed_rows(self):
        result = wording.compare(self.previous, self.current, self.candidates, 2)
        changes = result["same_identifier_since_previous"]["all"]
        self.assertEqual({name: value["estimated_additions"] for name, value in changes.items()}, {
            "same_exact": 140, "same_after_normalisation": 50,
            "same_after_suffix_removal_and_normalisation": 2.5, "changed": 30, "absent_earlier": 80,
        })
        self.assertEqual(sum(s["identifiers"] for s in changes.values()), 6)
        self.assertAlmostEqual(sum(s["percent"] for s in changes.values()), 100)
        top = result["same_identifier_since_previous"]["top_2"]
        self.assertEqual(top["same_exact"]["estimated_additions"], 100)
        self.assertEqual(top["absent_earlier"]["estimated_additions"], 80)
        self.assertEqual(top["changed"]["identifiers"], 0)

    def test_unique_spelling_needs_only_one_candidate_in_the_whole_pool(self):
        path = self.make("accents", [("01", "A\u0301 (example)", 50, 0)])
        extra = [sources.Candidate("DOID", "1", "Á", False), sources.Candidate("ORPHA", "1", "á", False)]
        result = wording.compare(self.previous, path, extra, 1)
        self.assertIsNone(result["active_at_end_only"])
        match = result["all"]["matches"]["all"]
        self.assertEqual(match["verbatim_after_suffix_removal"]["identifiers"], 0)
        self.assertEqual(match["normalised"]["identifiers"], 1)
        self.assertEqual(match["unique_both"]["identifiers"], 0)
        single = wording.compare(self.previous, path, extra[:1], 1)
        self.assertEqual(single["all"]["matches"]["all"]["unique_both"]["identifiers"], 1)
        for pool, k in [([], 1), (extra, 0), (extra, 2)]:
            with self.assertRaises(ValueError):
                wording.compare(self.previous, path, pool, k)
