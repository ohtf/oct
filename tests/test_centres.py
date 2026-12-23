# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Diagnostic centre comparisons using synthetic categories only."""

import csv
import json
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import centres, releases


class CentreTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, rows, file="sample.csv", header=centres.HEADER):
        path = self.root / file
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows([["R2" if row[0] == "TEST4" else "R1", "region name", "area", *row] for row in rows])
        return path

    def test_leave_out_whole_centre_and_do_not_learn_from_target(self):
        baseline = {"first": Counter({2: 100, 3: 3}), "second": Counter({1: 10, 2: 3, 3: 10})}
        target = {"first": Counter({2: 90, 3: 10}), "second": Counter({2: 10, 1: 1}),
                  "new": Counter({2: 2, 1: 2})}
        report = centres.compare(baseline, target, (1,))
        self.assertEqual((report["centres"], report["count"]), (3, 115))
        result = report["cuts"]["1"]
        # Elsewhere picks 1 (tied with 3), 2 and 2. Local picks 2, 3 and 2.
        self.assertEqual(result["elsewhere"], {
            "count": 12, "percent": 1200 / 115, "median_percent": 50, "minimum_percent": 0,
            "below_half": 1, "no_hits": 1, "distinct_across_centres": 2, "different_from_national": 1,
        })
        self.assertEqual(result["local"]["count"], 92)
        self.assertEqual(result["local"]["percent"], 9200 / 115)
        self.assertEqual(result["local"]["distinct_across_centres"], 2)
        self.assertEqual((result["improved_locally"], result["worse_locally"]), (1, 1))
        self.assertNotIn("first", json.dumps(report))
        for bad in ((), (0,), (3,)):
            with self.assertRaises(ValueError):
                centres.compare(baseline, target, bad)
        with self.assertRaises(ValueError):
            centres.compare(baseline, {}, (1,))

    def test_local_only_category_and_numeric_ties(self):
        old = {"one": Counter({21: 30}), "two": Counter({10: 6, 3: 6})}
        report = centres.compare(old, {"one": Counter({21: 2, 3: 8})}, (1, 2))
        self.assertEqual(report["cuts"]["1"]["elsewhere"]["count"], 8)
        self.assertEqual(report["cuts"]["1"]["local"]["count"], 2)
        self.assertEqual(report["cuts"]["2"]["local"]["count"], 10)

    def test_exclude_every_site_in_region_including_departures(self):
        old = {"first": Counter({1: 100}), "departed": Counter({2: 50}), "elsewhere": Counter({3: 20})}
        new = {"first": Counter({1: 5, 2: 10, 3: 15}), "arrival": Counter({2: 2, 3: 1})}
        regions = {"first": "a", "departed": "a", "arrival": "a", "elsewhere": "b"}
        cut = centres.compare(old, new, (1,), regions=regions)["cuts"]["1"]
        self.assertEqual(cut["national"]["count"], 5)
        self.assertEqual(cut["elsewhere"]["count"], 10)
        self.assertEqual(cut["outside_region"]["count"], 16)
        self.assertEqual(cut["outside_region"]["different_from_national"], 2)
        with self.assertRaisesRegex(ValueError, "remaining centres"):
            centres.compare(old, new, (2,), regions=regions)
        del regions["departed"]
        with self.assertRaisesRegex(ValueError, "missing region"):
            centres.compare(old, new, (1,), regions=regions)

    def test_reject_malformed_inconsistent_and_incomplete_data(self):
        row = ["ZZ009", "Fictional", 1, "Alpha", "Jul-26", 3]
        months = ["Jul-26", "Aug-26"]
        second = [*row[:4], "Aug-26", 7]
        for bad in (row, second[:-1], ["A", *second[1:]], ["ZZ009", "", *second[2:]],
                    ["ZZ009", "Changed", *second[2:]], [*second[:2], 0, *second[3:]],
                    [*second[:3], "Other", *second[4:]], [*second[:4], "Jul-25", 1],
                    [*second[:5], "0"], [*second[:5], "1.0"], [*second[:5], "*"]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                centres.read(self.write([row, second, bad]), months)
        with self.assertRaisesRegex(ValueError, "header"):
            centres.read(self.write([row, second], header=centres.HEADER[:-1]), months)
        with self.assertRaisesRegex(ValueError, "each month"):
            centres.read(self.write([row, second, [*row[:2], 2, "Beta", *row[4:]]]), months)
        with self.assertRaisesRegex(ValueError, "each month"):
            centres.read(self.write([row]), months)

    def test_scored_months_and_sensitivity_groups(self):
        def sample(months, later):
            for month in months:
                for key in range(1, 23):
                    label = "Other group" if key == 1 else f"Type {key}"
                    yield ["TEST1", "Stable", key, label.upper() if later else label, month, 1]
                    if not later:
                        yield ["TEST4", "Former site", key, label, month, 1]
                yield ["TEST2", "Renamed" if later else "Former", 1, "Other group", month, 2500]
                if later and month != "Aug-26":
                    yield ["TEST3", "New", 1, "Other group", month, 10000]
        before = self.write(sample(centres.BASELINE, False), "old.csv")
        new = list(sample(centres.FOLLOW_UP, True))
        after = self.write(new)
        with patch.object(releases.Asset, "checked", side_effect=[before, after]):
            result = centres.analyse(self.root)
        self.assertEqual(result["new_centre_codes"], 1)
        self.assertEqual(result["missing_centre_codes"], 1)
        self.assertEqual(result["baseline"]["regions"], 2)
        self.assertEqual(result["follow_up"]["count"], 7 * 2522 + 60000)
        self.assertEqual(result["retrospective_april_to_october"]["count"], 7 * 2522 + 60000)
        self.assertEqual(result["scored"]["count"], 4 * 2522 + 30000)
        self.assertEqual(result["scored"]["other_count"], 40004)
        self.assertEqual(result["all"]["centres"], 3)
        self.assertEqual(result["unchanged_code_and_name_every_month"]["count"], 88)
        self.assertEqual(result["every_scored_month_at_least_10000_in_total"]["count"], 10000)
        for text in ("TEST1", "Stable", "Other group", "Type 20"):
            self.assertNotIn(text, json.dumps(result))
        after.write_text(after.read_text().replace("R1,region name,area,TEST1", "R3,region name,area,TEST1"))
        with patch.object(releases.Asset, "checked", side_effect=[before, after]):
            with self.assertRaisesRegex(ValueError, "changed region"):
                centres.analyse(self.root)
        for row in new:
            if row[2] == 22:
                row[3] = "Different"
        with patch.object(releases.Asset, "checked", side_effect=[before, self.write(new)]):
            with self.assertRaisesRegex(ValueError, "categories changed"):
                centres.analyse(self.root)
