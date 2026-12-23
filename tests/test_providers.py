# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Published intervals, no patient data or comparator content."""

import csv
import json
import unittest
from collections import Counter
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.pilot import emergency, medicines, providers, settings, usage
from tools.pilot.providers import Band, Split, ZERO


class ProviderTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "providers.csv"
        self.fields = {
            name: emergency.Field({"123456789012345100": 27000, "123456789012345101": 1000},
                                  28005 if i == 2 else 28015, 5, None if i == 2 else 10)
            for i, name in enumerate(emergency.FIELDS)
        }

    def rows(self, year=2025):
        rows = []
        for name in self.fields:
            for code in ("ZZ1", "Unknown"):
                values = [("Tést (1) (123456789012345100)", "15000" if code == "ZZ1" else "12000"),
                          ("Other (123456789012345101)", "500"), ("INVALID (INVALID)", "*")]
                if name != "Secondary Diagnosis Code" and code != "Unknown":
                    values.append(("NOT SUBMITTED (NOT SUBMITTED)", "10"))
                for text, n in values:
                    if year == 2022 and name != "First Diagnosis Code":
                        text = text[:-1]
                    if year == 2024:
                        text = text.replace("INVALID (", "INVALID(").replace("SUBMITTED (", "SUBMITTED(")
                    rows.append([f"{year - 2000}{year - 1999}", "Provider", code, "Private", f"{name}: {text}",
                                 "ATTENDANCES" if year < 2024 else "Attendances", n])
        return rows

    def read(self, rows, year=2025):
        with self.path.open("w", encoding="cp1252", newline="") as stream:
            writer = csv.writer(stream)
            for row in [providers.HEADER, *rows]:
                writer.writerow(row if year != 2022 else row[:1] + row[2:])
        return providers.read(self.path, year, self.fields)

    def test_all_provider_formats_ignore_summaries_and_preserve_suppression(self):
        for year in range(2022, 2026):
            rows = self.rows(year)
            extra = [rows[0][0], "National", "ENG", "Private", rows[0][4], "Attendances", "12345"]
            values = self.read([*rows, extra], year)
            self.assertEqual(set(values), {"ZZ1", "Unknown"})
            self.assertEqual(values["ZZ1"]["Chief Complaint"], {
                "123456789012345100": Band(14998, 15002), "123456789012345101": Band(498, 502),
                "invalid": Band(1, 7), "not submitted": Band(8, 12),
            })
            self.assertEqual(values["Unknown"]["First Diagnosis Code"]["invalid"], Band(1, 7))

    def test_reject_incompatible_files_without_printing_content(self):
        rows = self.rows()
        for col, bad in ((0, "2425"), (2, "ZZ"), (4, "Chief Complaint: Private (1.2345e+17)"),
                         (4, "Chief Complaint: Private (123456789012345100 )"),
                         (4, "Chief Complaint: Private (123456789012345103)"), (5, "share"),
                         (6, "7"), (6, "5"), (6, "1.5"), (6, ""), (6, "15005")):
            copy = self.rows()
            copy[0][col] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError) as error:
                self.read(copy)
            self.assertNotIn("Private", str(error.exception))
        with self.assertRaisesRegex(ValueError, "repeated"):
            self.read([*rows, rows[0]])
        rows[0][6], rows[4][6] = rows[4][6], rows[0][6]
        with self.assertRaisesRegex(ValueError, "disjoint"):
            self.read(rows)
        with self.assertRaisesRegex(ValueError, "header"):
            self.path.write_text("unexpected\n")
            providers.read(self.path, 2025, self.fields)

    def test_fixed_eligibility_and_strictly_below_threshold(self):
        values = [Split(Band(9500, 9500), Band(500, 500), ZERO),
                  Split(Band(9400, 9499), Band(601, 701), ZERO),
                  Split(Band(9499, 9501), Band(501, 502), ZERO),
                  Split(Band(0, 5), Band(9999, 10002), Band(10000, 10000))]
        result = providers.local(values)
        self.assertEqual(result["providers"], 3)
        self.assertEqual(result["below_95_lower"], 2)
        self.assertEqual(result["below_95_upper"], 2)
        self.assertAlmostEqual(result["minimum_percent_lower"], 100 * 9400 / 10101)
        self.assertAlmostEqual(result["minimum_percent_upper"], 100 * 9499 / 10100)
        uncertain = providers.local([Split(Band(9500, 9504), Band(500, 504), ZERO)])
        self.assertEqual((uncertain["below_95_lower"], uncertain["below_95_upper"]), (0, 1))
        self.assertIsNone(providers.local([])["minimum_percent_upper"])

    def test_national_margins_can_conceal_zero_or_complete_overlap(self):
        yes, no = Split(Band(10, 10), ZERO, ZERO), Split(ZERO, ZERO, Band(10, 10))
        for pairs, n in (([(yes, yes), (no, no)], 10), ([(yes, no), (no, yes)], 0)):
            result = providers.joint(pairs, 20, 10, 10, coded=False)
            self.assertEqual((result["national_only_lower"], result["national_only_upper"]), (0, 10))
            self.assertEqual((result["lower"], result["upper"]), (n, n))
            if not n:
                self.assertIsNone(providers.conditional(pairs, result, result))
        with self.assertRaises(ValueError):
            providers.joint([(yes, yes)], 10, 2, 5, coded=True)

    def test_provider_prefixes_require_every_eligible_provider_and_include_unranked_counts(self):
        field = "Investigation"
        data = {
            "ZZ1": {field: {"1": Band(9500, 9500), "3": Band(500, 500), "invalid": Band(200, 200)}},
            "ZZ2": {field: {"2": Band(9500, 9550), "3": Band(500, 510)}},
            "ZZ3": {field: {"4": Band(9999, 10010)}},
            "Unknown": {field: {"4": Band(10000, 10000)}},
        }
        full = providers.provider_ranks(data, ["1", "2", "9", "3"])
        self.assertEqual(full[field]["90"], {"providers": 2, "first_not_ruled_out": 2, "sufficient": 2})
        self.assertEqual(full[field]["95"], {"providers": 2, "first_not_ruled_out": 2, "sufficient": 4})
        self.assertEqual(full["Chief Complaint"]["90"]["providers"], 0)
        limited = providers.provider_ranks(data, ["1", "2"])
        self.assertEqual(limited[field]["95"], {"providers": 2, "first_not_ruled_out": 2, "sufficient": None})
        short = providers.provider_ranks(data, ["1"])
        self.assertIsNone(short[field]["95"]["first_not_ruled_out"])
        boundary = providers.provider_ranks({"ZZ1": data["ZZ1"]}, ["1"])
        self.assertEqual(boundary[field]["95"], {"providers": 1, "first_not_ruled_out": 1, "sufficient": 1})
        with self.assertRaisesRegex(ValueError, "repeated"):
            providers.provider_ranks(data, ["1", "2", "2"])

    def test_cell_minima_tighten_the_national_intersection(self):
        yes, no = Split(Band(10, 10), ZERO, ZERO), Split(ZERO, ZERO, Band(10, 10))
        rounded = Split(Band(8, 12), ZERO, ZERO)
        partial = Split(Band(8, 12), Band(1, 7), ZERO)
        # Ten in neither at the first provider, ten in both at the second.
        result = providers.joint([(no, no), (rounded, rounded)], 20, 10, 10, coded=False)
        self.assertEqual((result["lower"], result["upper"]), (10, 10))
        # Ten only in one field at the first. The second has eleven in one
        # field and eight in both. Neither rounded provider sum alone gives 8.
        for pairs, a, b in (([(yes, no), (partial, rounded)], 18, 11),
                            ([(no, yes), (rounded, partial)], 11, 18)):
            result = providers.joint(pairs, 21, a, b, coded=False)
            self.assertEqual((result["lower"], result["upper"]), (8, 8))

    def test_bounds_enclose_every_small_two_provider_table(self):
        # Each abstract position has one of: 0 matched, 1 missed, 2 uncoded
        # in each field. Compare with known intersections, including hidden cells.
        def margin(vals, hidden):
            def limits(count):
                return Band(1, 7) if hidden and count else Band(count, count)
            return Split(*(limits(vals.count(k)) for k in range(3)))

        for seq in product(range(3), repeat=8):
            x, y = seq[:4], seq[4:]
            pairs = [(margin(x[:2], False), margin(y[:2], False)),
                     (margin(x[2:], True), margin(y[2:], True))]
            tables = []
            for k in (2, 1):
                a, b = (sum(v < k for v in col) for col in (x, y))
                actual = sum(max(i, j) < k for i, j in zip(x, y))
                result = providers.joint(pairs, 4, a, b, coded=k == 2)
                self.assertTrue(result["national_only_lower"] <= result["lower"] <= actual
                                <= result["upper"] <= result["national_only_upper"])
                tables.append((result, actual))
            (coded, n), (matched, m) = tables
            frac = providers.conditional(pairs, coded, matched)
            if frac is not None:
                self.assertGreater(n, 0)
                self.assertLessEqual(frac["lower_percent"], 100 * m / n + 1e-9)
                self.assertGreaterEqual(frac["upper_percent"], 100 * m / n - 1e-9)

    def test_selection_is_frozen_and_discloses_no_provider_or_key(self):
        data = self.read(self.rows())
        key = "123456789012345100"
        gp = [usage.Addition(f"example-{n}", 100 - n, "other", True) for n in range(5)]
        stock = medicines.Stock({}, Counter({"example-3": 1}), Counter({"example-3": 1}))
        earlier = {name: emergency.Field({key: 5}, 5, 0, 0) for name in self.fields}
        p = settings.Period(gp, earlier, Counter({"example-4": 2}), 2, stock)
        t = settings.Period(gp, self.fields, p.pca, 2, stock)
        result = providers.compare(p, t, data, cuts=(1, 2, 5))
        self.assertEqual(result["priority_keys"], 1)
        self.assertEqual(result["provider_codes_excluding_unknown"], 1)
        self.assertEqual(result["cuts"]["1"]["gp_frequency"]["both_matched"]["upper"], 0)
        test = result["cuts"]["1"]["three_fields_first"]
        self.assertEqual(test["both_matched"]["chief_complaint"], 27000)
        self.assertEqual(test["both_matched"]["attendances"], 28015)
        self.assertEqual(test["providers_by_coded_field"]["Chief Complaint"]["providers"], 1)
        self.assertEqual(test["national"]["places"], 1)
        self.assertLess(test["both_matched_among_both_coded"]["upper_percent"], 100)
        for secret in ("ZZ1", "Private", "Tést", "12345678901234510", "example-"):
            self.assertNotIn(secret, json.dumps(result, ensure_ascii=False))
        for cuts in ((), (0,), (6,)):
            with self.assertRaisesRegex(ValueError, "budget"):
                providers.compare(p, t, data, cuts=cuts)
