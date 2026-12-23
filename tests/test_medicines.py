# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Synthetic product keys and organisations. No claims about assigned identifiers."""

import csv
import json
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import dispensing, medicines, releases

A, B, C, D, E, F = [f"12345678901234510{i}" for i in range(6)]
X, Y, Z = ["0000000000" + i for i in "XYZ"]


def product(code, bnf, kind="VMP"):
    return ["Presentation", kind, bnf, "private", code, "private"] + [""] * 7


def pca(code, bnf, generic, count, month="202606"):
    row = [""] * len(dispensing.PCA_HEADER)
    row[0], row[6], row[8], row[11], row[13], row[23] = month, bnf, code, generic, X, count
    return row


def stock(code, org="ZZ1", number="2.", month="202606"):
    return [month, org, code, "private", "", "", number, "", number, ""]


class MedicinesTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, name, header, rows):
        path = self.root / name
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)
        return path

    def files(self, items, products, pairs, name="test"):
        return (self.write(name + "-pca", dispensing.PCA_HEADER, items),
                self.write(name + "-map", dispensing.MAP_HEADER, products),
                self.write(name + "-stock", medicines.HEADER, pairs))

    def test_raw_virtual_and_generic_views_have_different_denominators(self):
        paths = self.files(
            [pca(A, X, X, 7), pca(B, Y, X, 3), pca(C, Z, Z, 9), pca(D, Z, X, 2),
             pca("", X, X, 3), pca("-1", X, X, 1), pca(F, Y, X, 4)],
            [product(A, X), product(B, Y, "AMP"), product(C, Z), product(D, Z, "AMP")],
            [stock(A), stock(A, "ZZ2", "-0.25"), stock(C), stock(E, "ZZ003")],
        )
        month = medicines.read_month("202606", *paths)
        self.assertEqual(month.community["reported"], {A: 7, B: 3, C: 9, D: 2, F: 4})
        self.assertEqual(month.community["virtual"], {A: 7, C: 9})
        self.assertEqual(month.community["with_generic"], {A: 10, C: 9})
        self.assertEqual(month.items, {"vmp": 16, "amp_one_link": 3, "amp_conflicting_keys": 2,
                                       "blank": 3, "sentinel": 1, "unmapped": 4})
        self.assertEqual(month.summary()["scmd"], {
            "organisations": 3, "products": 3, "pairs": 4, "negative_pairs": 1, "zero_pairs": 0,
            "products_missing_from_map": 1, "pairs_missing_from_map": 1,
        })
        result = medicines.compare(month, month, (1, 20))["with_generic"]["cuts"]
        self.assertEqual(result["1"]["community"]["scmd"]["percent"], 50)
        self.assertEqual(result["1"]["community"]["positive_scmd"]["percent"], 100 / 3)
        self.assertEqual(result["1"]["community"]["pca"]["percent"], 1000 / 19)
        self.assertEqual(result["1"]["community"]["pca"]["percent_of_all_items"], 1000 / 29)
        self.assertEqual(result["20"]["community"]["places"], 2)
        self.assertEqual(result["20"]["balanced"]["places"], 3)
        for cuts in ((), (0,), (-1, 1)):
            with self.assertRaises(ValueError):
                medicines.compare(month, month, cuts)

    def test_no_imputed_links_for_ambiguous_absent_or_inconsistent_presentations(self):
        paths = self.files(
            [pca(A, X, X, 1), pca(C, Y, X, 5), pca(D, Z, Z, 2), pca(E, Z, Z, 6)],
            [product(A, X), product(B, X), product(C, Y, "AMP"), product(D, Z, "AMP"), product(E, Y, "AMP")],
            [stock(A)],
        )
        month = medicines.read_month("202606", *paths)
        self.assertEqual(month.items, {"vmp": 1, "amp_multiple_links": 5, "amp_no_link": 2,
                                       "amp_inconsistent_bnf": 6})
        self.assertEqual(month.community["with_generic"], {A: 1})

    def test_select_before_scoring_and_keep_one_place_per_identifier(self):
        old = self.files([pca(B, X, X, 5), pca(A, X, X, 5)], [product(A, X), product(B, X)],
                         [stock(C), stock(C, "ZZ2"), stock(A)], "old")
        new = self.files([pca(A, X, X, 1, "202610"), pca(B, X, X, 99, "202610")],
                         [product(A, X), product(B, X)],
                         [stock(C, month="202610"), stock(B, month="202610"), stock(D, month="202610")], "new")
        with patch.object(releases.Asset, "checked", side_effect=[*old, *new]):
            result = medicines.analyse(self.root)
        for secret in (A, B, C, D, X, "ZZ1", "private"):
            self.assertNotIn(secret, json.dumps(result))
        self.assertEqual(result["organisation_codes_in_both"], 1)
        previous = medicines.read_month("202606", *old)
        target = medicines.read_month("202610", *new)
        cuts = medicines.compare(previous, target, (1, 2, 3))["reported"]["cuts"]
        self.assertEqual(cuts["1"]["community"]["pca"]["matched"], 1)
        self.assertEqual(cuts["1"]["stock"]["pca"]["matched"], 0)
        self.assertEqual(cuts["2"]["balanced"]["pca"]["matched"], 1)
        self.assertEqual(cuts["2"]["balanced"]["scmd"]["matched"], 1)
        self.assertEqual(cuts["3"]["balanced"]["pca"]["matched"], 100)
        self.assertEqual(cuts["3"]["balanced"]["scmd"]["matched"], 2)
        self.assertEqual(cuts["3"]["balanced"]["absent_from_earlier_community"], 1)

    def test_small_organisations_remain_in_overall_count(self):
        large = {str(i) for i in range(1000)}
        other = {str(i) for i in range(500, 1500)}
        counts = Counter([*large, *other, "tiny"])
        sites = medicines.Stock({"a": large, "b": other, "c": {"tiny"}}, counts, counts)
        result = sites.score(large)
        self.assertEqual(result["scmd"]["percent"], 150000 / 2001)
        self.assertEqual(result["lowest_organisation_percent"], 50)
        self.assertEqual(result["median_organisation_percent"], 75)

    def test_reject_corrupt_or_inconsistent_inputs(self):
        base = [pca(A, X, X, 3)], [product(A, X)], [stock(A)]
        for extra in (stock(A), stock(C, "bad"), stock(C, month="202610"), stock(C, number="-0."),
                      stock(C, number="NaN"), stock(C, number=""), stock(C)[:-1], stock("1.23e17"),
                      [*stock(C)[:8], "-5", ""]):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                medicines.read_month("202606", *self.files(*base[:2], [stock(A), extra]))
        for bad in (product(A, X), product(C, X, "VMPP"), product(C, X, "unknown"), product(C, "bad")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                medicines.read_month("202606", *self.files(base[0], [product(A, X), bad], base[2]))
        for bad in (pca(B, X, X, 1, "202610"), pca(B, X, X, -2), pca(B, X, X, "1.0"), pca("1e10", X, X, 3)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                medicines.read_month("202606", *self.files([*base[0], bad], *base[1:]))
        with self.assertRaisesRegex(ValueError, "conflicting product level"):
            medicines.read_month("202606", *self.files(base[0], [product(A, X, "AMP")], base[2]))
        with self.assertRaisesRegex(ValueError, "pack identifier"):
            medicines.read_month("202606", *self.files(
                [*base[0], pca(B, X, X, 5)], [*base[1], ["Pack", "VMPP", *product(B, X)[2:]]], base[2]))
        with self.assertRaisesRegex(ValueError, "header"):
            medicines.read_stock(self.write("wrong", medicines.HEADER[:-1], []), "202606")
