# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Small exact coverage problems using abstract keys and no clinical text."""

import csv
import json
import unittest
from collections import Counter
from itertools import combinations, product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import dispensing, emergency, medicines, releases, settings, usage


def stock(counts):
    return medicines.Stock({}, Counter(counts), Counter(counts))


def smallest(groups, goal):
    keys = sorted(set().union(*groups.values()))
    for size in range(1, len(keys) + 1):
        for selection in combinations(keys, size):
            if all(100 * sum(v.get(k, 0) for k in selection) >= goal * sum(v.values()) for v in groups.values()):
                return size


class SettingsTests(unittest.TestCase):
    def test_lower_bound_and_constructed_size_enclose_exact_minimum(self):
        # Enumerate every pair of nonempty groups on three keys with weights 0, 0.5, 1.
        choices = [{k: value / 2 for k, value in zip("abc", values) if value}
                   for values in product(range(3), repeat=3) if any(values)]
        for a, b in product(choices, repeat=2):
            groups = {"a": a, "b": b}
            ordered = settings.full_order(groups)
            ranks = settings.thresholds(ordered, groups)
            self.assertEqual(set(ordered), a.keys() | b.keys())
            for goal in (80, 95):
                exact = smallest(groups, goal)
                self.assertLessEqual(settings.lower_bound(groups, goal), exact)
                self.assertLessEqual(exact, ranks[str(goal)]["rank"])
        # The units differ by three orders of magnitude. Both groups must count.
        disjoint = {"a": {"x": 9000, "y": 1000}, "b": {"z": 9, "w": 1}}
        self.assertEqual(settings.lower_bound(disjoint, 90), 2)
        self.assertEqual(settings.lower_bound(disjoint, 95), 4)
        self.assertEqual(settings.lower_bound({"a": {"x": 9}, "b": {"x": 50}}, 95), 1)

    def test_nearly_equal_shares_are_ordered_before_text_ties(self):
        # These two different fractions compare equal after conversion to binary64.
        n = 10**9
        groups = {"a": {"a1": n, "a2": n - 1}, "b": {"b1": n + 1, "b2": n}}
        self.assertEqual(n / (2 * n - 1), (n + 1) / (2 * n + 1))
        self.assertEqual(settings.full_order(groups), ["a1", "b1", "b2", "a2"])
        self.assertEqual(settings.full_order({"a": {"z": 1, "a": 0}, "b": {"z": 2}}), ["z", "a"])
        for count in (-1, 1.3):
            with self.assertRaises(ValueError):
                usage.balanced_order({"a": {"x": 8, "y": count}}, 1)

    def test_threshold_includes_equal_counts_and_retains_unreachable_groups(self):
        groups = {"group-b": {"b": 95, "c": 5}, "group-a": {"a": 9, "d": 1}}
        result = settings.thresholds(["unused", "a", "b"], groups)
        self.assertEqual(result["90"], {"rank": 3, "unreachable": []})
        self.assertEqual(result["95"], {"rank": None, "unreachable": ["group-a"]})
        self.assertEqual(result["99"], {"rank": None, "unreachable": ["group-a", "group-b"]})
        self.assertEqual(settings.thresholds(["a", "b", "d"], groups)["95"]["rank"], 3)
        with self.assertRaisesRegex(ValueError, "repeated"):
            settings.thresholds(["a", "a"], groups)
        for bad in ({}, {"a": {}}, {"a": {"A": 0}}):
            with self.assertRaises(ValueError):
                settings.thresholds([], bad)
            with self.assertRaises(ValueError):
                settings.lower_bound(bad, 80)
        with self.assertRaises(ValueError):
            settings.lower_bound({"x": {"key": 1.25}}, 95)
        for goal in (0, 101, 99.5):
            with self.assertRaises(ValueError):
                settings.lower_bound(groups, goal)

    def test_score_uses_frozen_keys_and_separate_denominators(self):
        previous = settings.Period(
            [usage.Addition("test-first", 90, "other", True), usage.Addition("test-shared", 10, "other", True)],
            {"Investigation": emergency.Field({"test-first": 20}, 21, 1, None)},
            Counter({"test-shared": 9}), 10, stock({"test-stock": 1}),
        )
        later = settings.Period(
            [usage.Addition("test-late", 100, "other", True), usage.Addition("test-first", None, "other", True)],
            {"Investigation": emergency.Field({"test-first": 12}, 20, 3, 5)},
            Counter({"test-shared": 9, "test-late": 1}), 12, stock({"test-late": 1, "test-stock": 2}),
        )
        result = settings.compare(previous, later, (1, 2))
        self.assertEqual(result["earlier"]["distinct_across_settings"], 3)
        self.assertEqual(result["earlier"]["shared_gp_medicines"], 1)
        self.assertEqual(result["later"]["shared_pca_scmd"], 1)
        frozen = result["cuts"]["2"]["all_settings"]
        self.assertEqual(frozen["earlier_allocation"],
                         {"gp_or_emergency_only": 1, "medicines_only": 0, "both": 1})
        self.assertEqual(frozen["gp"]["estimated_additions"], 2.5)
        self.assertEqual(frozen["emergency"]["Investigation"]["percent_of_coded"], 100)
        self.assertEqual(frozen["emergency"]["Investigation"]["percent_of_field_total"], 60)
        self.assertEqual(frozen["pca"]["percent"], 90)
        self.assertEqual(frozen["pca"]["percent_of_all_items"], 75)
        self.assertEqual(frozen["scmd"]["matched"], 0)
        self.assertEqual(result["all_earlier_keys"]["scmd"]["matched"], 2)
        sizes = result["thresholds"]["all_settings"]["90"]
        self.assertEqual(sizes["earlier_order_on_target"], {"rank": None, "unreachable": ["GP", "SCMD"]})
        self.assertEqual(sizes["target_constructed_upper_bound"], 4)
        self.assertNotIn("test-", json.dumps(result))
        for cuts in ((), (0,), (3,)):
            with self.assertRaises(ValueError):
                settings.compare(previous, later, cuts)

    def test_revisions_do_not_overwrite_the_earlier_stock_or_later_score(self):
        previous = settings.Period([usage.Addition("x", 100, "other", True)], {},
                                   Counter(x=1), 1, stock({"y": 1}))
        later = settings.Period([usage.Addition("z", 100, "other", True)], {},
                                Counter(x=1), 1, stock({"z": 2}))
        result = settings.revisions(previous, later, stock({"z": 1}), stock({"y": 1}), k=2)
        self.assertEqual(result["changed_places"], 1)
        self.assertEqual(result["frozen_on_provisional"]["scmd"]["percent"], 100)
        self.assertEqual(result["frozen_on_final"]["scmd"]["percent"], 0)
        self.assertEqual(result["revised_on_final"]["scmd"]["percent"], 100)
        self.assertEqual(previous.stock.pairs, {"y": 1})
        self.assertEqual(later.stock.pairs, {"z": 2})

    def test_earlier_stock_schema_counts_zero_pairs_and_retains_blank_pca_items(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "example.csv"
            with path.open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(medicines.EARLIER_HEADER)
                for n, quantity in enumerate(("0.", "-5.", "3.5")):
                    writer.writerow(["202510", f"ZZ{n}", "123100", "", "", "", quantity, ""])
            result = medicines.read_stock(path, "202510").summary()
            self.assertEqual((result["pairs"], result["negative_pairs"], result["zero_pairs"]), (3, 1, 1))
            with self.assertRaisesRegex(ValueError, "header"):
                medicines.read_stock(path, "202610")
            with path.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=dispensing.PCA_HEADER)
                writer.writeheader()
                for code, n in (("123100", 3), ("", 1), ("123100", 2)):
                    writer.writerow({"YEAR_MONTH": "202510", "SNOMED_CODE": code, "ITEMS": n,
                                     "BNF_PRESENTATION_CODE": "A" * 11, "GENERIC_BNF_EQUIVALENT_CODE": "B" * 11,
                                     "BNF_CHEMICAL_SUBSTANCE_CODE": "C"})
            self.assertEqual(settings.read_community(path, "202510"), ({"123100": 5}, {"A" * 11: 6}))

    def test_migration_and_changes_to_presentation_keys_are_distinct(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "example.csv"

            def read(month, fields, code):
                with path.open("w", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=fields)
                    writer.writeheader()
                    for key in (code, "-1"):
                        writer.writerow({"YEAR_MONTH": month, "SNOMED_CODE": key, "ITEMS": 7,
                                         "BNF_PRESENTATION_CODE": "A" * 11, "GENERIC_BNF_EQUIVALENT_CODE": "B" * 11,
                                         "BNF_CHEMICAL_SUBSTANCE_CODE": "C"})
                return settings.read_community(path, month)

            old = read("202110", dispensing.PCA_2021_HEADER, "123000")
            self.assertEqual(read("202210", dispensing.PCA_2022_23_HEADER, "123000"), old)
            with self.assertRaisesRegex(ValueError, "header"):
                read("202210", dispensing.PCA_2021_HEADER, "123000")
            with self.assertRaises(ValueError):
                read("202310", dispensing.PCA_2022_23_HEADER, "123000")
            with self.assertRaises(ValueError):
                read("202210", dispensing.PCA_2022_23_HEADER, "123011")
            new = read("202310", dispensing.PCA_2022_23_HEADER, "123100")
            previous = settings.October(*old, stock({"123000": 1}), stock({"123100": 2}))
            later = settings.October(*new, stock({"123100": 2}), stock({"123100": 4, "124100": 1}))
            self.assertEqual(later.changes(previous), {
                "items_with_earlier_bnf": 14, "items_with_earlier_product": 0, "items_partition_00": 0,
                "provisional_pairs_partition_00": 0, "final_pairs_partition_00": 0,
                "final_pairs_with_provisional_product": 4,
            })
            self.assertEqual(previous.changes(previous)["items_partition_00"], 7)

    def test_annual_alignment_and_provisional_baseline(self):
        def community(path, month):
            self.assertEqual(path.name, f"pca-{month[:4]}-10.csv")
            return Counter({"123100": int(month)}), Counter({"k": int(month) + 1})

        def records(path, month):
            self.assertIn(f"{month[:4]}-10.csv", path.name)
            return stock({"123100": int(month) + int("final" in path.name)})

        def gp(path):
            return [usage.Addition(f"{i}23100", int(path.name[3:7]), name, True)
                    for i, name in enumerate(sorted(usage.TAGS | {"other"}), 1)]

        def periods(old, new):
            return [old.gp[0].count, old.fields, old.pca.total(), old.stock.pairs.total(),
                    new.gp[0].count, new.fields, new.pca.total(), new.stock.pairs.total()]

        with patch.object(releases.Asset, "checked", lambda a, folder: folder / a.filename), \
                patch.object(emergency, "years", return_value={y: y for y in range(2020, 2026)}), \
                patch.object(usage, "read_usage", side_effect=gp), \
                patch.object(settings, "read_community", side_effect=community), \
                patch.object(medicines, "read_stock", side_effect=records), \
                patch.object(settings, "compare", side_effect=lambda a, b: {"inputs": periods(a, b)}), \
                patch.object(settings, "revisions", side_effect=lambda a, b, x, y: [x.pairs.total(), y.pairs.total()]):
            result = settings.analyse(Path("synthetic"))
        self.assertNotIn("gps", result)
        self.assertEqual(len(result["sha256"]), 23)
        self.assertEqual(len(result["holdouts"]), 4)
        for y in range(2022, 2026):
            month = y * 100 + 10
            pair = result["holdouts"][str(y)]
            self.assertEqual(pair["inputs"], [y - 2, y - 2, month - 100, month - 100,
                                              y, y, month, month + 1])
            self.assertEqual(pair["stock_revisions"], [month - 99, month])
