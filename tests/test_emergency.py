# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Synthetic aggregate tables. No clinical descriptions or comparison files."""

import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import emergency, releases, usage


class EmergencyTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "annual.csv"

    def table(self):
        rows = []
        for name in emergency.FIELDS:
            summary = f" {name}_TOTAL  ( {name}_TOTAL )"
            rows.extend([
                ["2025/26", name, "Prïvate (7) (123456789012345100)", "ATTENDANCES", "1,200"],
                ["2025/26", name, "Private (123456789012345101)", "Attendances", "40"],
                ["2025/26", name, "INVALID (INVALID)", "Attendances", "50"],
                ["2025/26", name, summary, "Attendances", "1290" if name == "Secondary Diagnosis Code" else "1300"],
                ["2025/26", name, "unused", "% of Total Attendances", "0.12"],
                ["2025-04", name, "monthly", "Attendances", "999999"],
            ])
            if name != "Secondary Diagnosis Code":
                rows.append(["2025/26", name, "Not Submitted (Not Submitted)", "Attendances", "10"])
        return rows

    def read(self, rows, padding=0):
        with self.path.open("w", encoding="cp1252", newline="") as stream:
            writer = csv.writer(stream)
            for row in [emergency.HEADER, *rows]:
                writer.writerow(row + [""] * padding)
        return emergency.read_annual(self.path, range(2025, 2026))[2025]

    def test_distinguish_long_keys_and_exclude_summary_rows_and_months(self):
        result = self.read(self.table(), 3)
        self.assertEqual(result, self.read(self.table()))
        self.assertEqual(set(result), set(emergency.FIELDS))
        cases = result["First Diagnosis Code"]
        self.assertEqual(cases.coded, 1240)
        self.assertEqual(cases.total, 1300)
        self.assertEqual(cases.invalid, 50)
        self.assertEqual(cases.not_submitted, 10)
        self.assertIsNone(result["Secondary Diagnosis Code"].not_submitted)
        part = cases.subset({"123456789012345101"})
        self.assertEqual(part["identifiers"], 1)
        self.assertEqual(part["count"], 40)
        self.assertAlmostEqual(part["percent_of_coded"], 100 * 40 / 1240)
        self.assertAlmostEqual(part["percent_of_field_total"], 100 * 40 / 1300)

    def test_reject_invalid_or_unreconciled_annual_data(self):
        for i, col, bad in [(0, 2, "display (123456789012345111)"), (0, 2, "display (1.234e+17)"),
                            (0, 2, "display (123456789012345100 )"), (0, 2, "display ( 123456789012345100)"),
                            (0, 2, "display (123456789012345100)\n"),
                            (0, 4, "1,2,00"), (0, 4, "-7"), (0, 4, "1.200"), (0, 4, "*"),
                            (2, 2, "other (other)"), (3, 4, "1301"), (6, 0, "2024/25")]:
            rows = self.table()
            rows[i][col] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.read(rows)
        rows = self.table()
        with self.assertRaisesRegex(ValueError, "repeated"):
            self.read(rows + [rows[0]])
        with self.assertRaisesRegex(ValueError, "header"):
            self.read(rows, 1)
        rows[3][4] = "1330"
        rows[6][4] = "40"
        with self.assertRaisesRegex(ValueError, "attendance totals"):
            self.read(rows)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.read([row for row in rows if row[1] != "Investigation"])

    def test_shared_keys_charge_one_place_and_credit_every_group(self):
        groups = {
            "a": {"shared": 8, "later": 2},
            "b": {"earlier": 6, "shared": 4},
            "c": {"last": 1, "first": 1},
        }
        self.assertEqual(usage.balanced_order(groups, 5), ["shared", "first", "earlier", "last", "later"])
        with self.assertRaises(ValueError):
            usage.balanced_order(groups, 6)

    def test_score_uses_earlier_data_only_and_keeps_denominators_separate(self):
        earlier = self.read(self.table())
        previous = [
            usage.Addition("222000", 900, "other", True),
            usage.Addition("333000", 100, "other", True),
        ]
        later = {"Investigation": emergency.Field(
            {"123456789012345100": 10, "444000": 85, "333000": 5}, 150, 20, 30)}
        target = [usage.Addition("333000", 100, "other", True), usage.Addition("222000", None, "other", True)]
        result = emergency.compare(previous, target, earlier, later, (1, 2))
        two = result["cuts"]["2"]
        self.assertEqual(two["gp_frequency"]["gp"]["percent"], 100)
        self.assertEqual(two["gp_frequency"]["emergency"]["Investigation"]["count"], 5)
        joint = two["joint_balanced"]
        self.assertEqual(joint["places"], 2)
        self.assertEqual(joint["absent_from_earlier_gp"], 1)
        self.assertEqual(joint["different_from_gp_top"], 1)
        self.assertEqual(joint["different_from_gp_balanced"], 1)
        self.assertEqual(joint, two["joint_overall"])
        self.assertAlmostEqual(joint["gp"]["percent"], 250 / 102.5)
        self.assertEqual(joint["emergency"]["Investigation"]["percent_of_coded"], 10)
        summary = result["target_fields"]["Investigation"]
        self.assertEqual(summary["in_any_earlier_group"]["count"], 15)
        self.assertEqual(summary["in_any_earlier_group"]["percent_of_field_total"], 10)
        for hidden in ("222000", "333000", "444000", "Private", "Prïvate", "12345678901234510"):
            self.assertNotIn(hidden, json.dumps(result, ensure_ascii=False))
        for cuts in ((), (0,), (3,)):
            with self.assertRaises(ValueError):
                emergency.compare(previous, target, earlier, later, cuts)

    def test_balancing_emergency_with_gp_total_or_separate_suffixes(self):
        previous = [
            usage.Addition("222000", 900, "other", True),
            usage.Addition("333000", 100, "other", True),
            usage.Addition("444000", 10, "finding", True),
        ]
        ec = {"Investigation": emergency.Field({"555000": 10}, 10, 0, 0)}
        cut = emergency.compare(previous, previous, ec, ec, (2,))["cuts"]["2"]
        self.assertEqual(cut["joint_balanced"]["gp_percent_by_suffix"]["finding"], 100)
        self.assertEqual(cut["joint_overall"]["gp_percent_by_suffix"]["finding"], 0)
        self.assertEqual(cut["joint_balanced"]["different_from_gp_top"], 2)
        self.assertEqual(cut["joint_overall"]["different_from_gp_top"], 1)
        for strategy in ("joint_balanced", "joint_overall"):
            self.assertEqual(cut[strategy]["emergency"]["Investigation"]["percent_of_coded"], 100)

    def test_historical_revisions_stop_the_comparison(self):
        with patch.object(releases.Asset, "checked", return_value=self.path), \
                patch.object(emergency, "read_annual", side_effect=[{2023: {"x": 1}}, {2023: {"x": 2}}]):
            with self.assertRaisesRegex(ValueError, "differ"):
                emergency.analyse(self.path.parent)
