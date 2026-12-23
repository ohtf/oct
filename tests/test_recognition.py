# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""NS008: count strings, namespaces and volume separately. Synthetic inputs only."""

import json
import unittest
from math import comb
from pathlib import Path
from unittest.mock import patch

from tools.pilot import emergency, gps, recognition, releases, sources, usage


class RecognitionTests(unittest.TestCase):
    def setUp(self):
        self.pools = {
            "DOID": {"111000", "000000", "10000"},
            "SYMP": {"0000000"},
            "ORPHA": {"000000", "222000"},
            "RXNORM": {"000000", "333000", "12345678"},
            "OBI": {"0000000"},
            "NCIT": {"C00000", "C999999"},
        }
        self.rows = [usage.Addition(key, count, "other", True) for key, count in
                     (("111000", 100), ("1234000", 30), ("999000", None), ("12345000", 20))]
        self.fields = {s: emergency.Field({"111000": 1, "222000": 2, "1234000": 3}, 10, 3, 1)
                       for s in emergency.FIELDS}
        self.index = {"111000": "active", "222000": "inactive", "444000": "inactive", "5555000": "active"}

    def results(self, index=None):
        return recognition.compare(self.pools, self.rows, self.fields, index, draws=3)

    def test_count_a_repeated_payload_once_even_across_sources(self):
        data = self.results()
        six, seven = (data["lengths"][s] for s in ("6", "7"))
        # 000000 is present in three independent sources. 111000 and 222000 in two each.
        self.assertEqual(six["exact"]["distinct"], 5)
        self.assertEqual(six["exact"]["in_multiple_namespaces"], 3)
        self.assertEqual(six["by_namespace"]["DOID"], {"total": 3, "exact": 2, "extra_after_ascii_lower": 0})
        self.assertEqual(six["by_namespace"]["sct"]["total"], 5)
        self.assertEqual(six["recorded"]["distinct"], 3)
        self.assertEqual(seven["exact"]["distinct"], 2)
        self.assertEqual(seven["exact"]["in_multiple_namespaces"], 1)
        self.assertEqual(seven["recorded"]["distinct"], 1)
        self.assertIsNone(six["gps"])
        for key in ("111000", "1234000", "C999999", "12345000"):
            self.assertNotIn(key, json.dumps(data))

    def test_gps_changes_the_union_but_is_the_same_namespace(self):
        data = self.results(self.index)
        six, seven = (data["lengths"][s] for s in ("6", "7"))
        self.assertEqual((six["gps"]["distinct"], six["gps"]["also_recorded"], six["gps"]["active"]), (3, 2, 1))
        self.assertEqual(six["by_namespace"]["sct"]["exact"], 4)
        self.assertEqual(six["exact"]["distinct"], 6)
        self.assertEqual(six["exact"]["in_multiple_namespaces"], 3)
        self.assertEqual((seven["gps"]["distinct"], seven["gps"]["also_recorded"], seven["gps"]["active"]), (1, 0, 1))
        self.assertEqual(seven["exact"]["distinct"], 3)
        self.assertEqual(seven["exact"]["in_multiple_namespaces"], 1)
        self.assertEqual(seven["recorded"], self.results()["lengths"]["7"]["recorded"])

    def test_exposure_matches_hypergeometric_count_in_both_spaces(self):
        data = self.results()
        for k, eligible in ((6, 5), (7, 2)):
            result = data["lengths"][str(k)]
            cap = 32**k
            self.assertEqual(result["capacity"], cap)
            self.assertEqual(result["digits_only"]["expected"], 3 * 10**k / cap)
            self.assertEqual(result["exact"]["if_oct_required_a_letter"]["probability_at_least_one"], 0)
            self.assertEqual(result["exact"]["digits_only"], eligible)
            lower = result["after_ascii_lower"]
            self.assertEqual(lower["distinct"], eligible + 1)
            self.assertEqual(lower["digits_only"], eligible)
            for entry, space, hits in ((result["exact"]["uniform"], cap, eligible),
                                       (lower["if_oct_required_a_letter"], cap - 10**k, 1)):
                self.assertEqual(entry["expected"], 3 * hits / space)
                self.assertAlmostEqual(entry["probability_at_least_one"],
                                       (comb(space, 3) - comb(space - hits, 3)) / comb(space, 3), delta=1e-21)

    def test_wrong_case_is_a_separate_sensitivity_and_cannot_duplicate_a_key(self):
        self.pools["NCIT"].update({"c00000", "CXXXX1", "L11111", "K00000", "１２３４５６", " 12345", "u00000"})
        item = self.results()["lengths"]["6"]
        self.assertEqual(item["by_namespace"]["NCIT"], {"total": 9, "exact": 1, "extra_after_ascii_lower": 1})
        self.assertEqual(item["exact"]["distinct"], 6)
        self.assertEqual(item["after_ascii_lower"]["distinct"], 7)

    def test_volumes_use_full_separate_denominators(self):
        result = self.results(self.index)
        self.assertEqual(result["estimated_gp_additions"], 152.5)
        self.assertEqual(result["coded_by_field"], dict.fromkeys(emergency.FIELDS, 6))
        for length, volume in (("6", 102.5), ("7", 30)):
            data = result["lengths"][length]
            self.assertEqual(data["gp"]["estimated_additions"], volume)
            self.assertEqual(data["gp"]["percent"], 100 * volume / 152.5)
            for item in data["emergency"].values():
                self.assertEqual(item["count"], 3)
                self.assertEqual(item["identifiers"], 2 if length == "6" else 1)
                self.assertEqual(item["percent_of_coded"], 50)
                self.assertEqual(item["percent_of_field_total"], 30)

    def test_inputs_are_checked_before_comparison(self):
        with (
            patch.object(sources, "harvest", return_value=[]), patch.object(usage, "read_usage", return_value=[]),
            patch.object(emergency, "read_annual", return_value={2025: self.fields}),
            patch.object(releases.Asset, "checked"), patch.object(gps, "checked_index", side_effect=ValueError("pin")),
        ):
            with self.assertRaisesRegex(ValueError, "pin"):
                recognition.analyse(Path("unused"), Path("missing"))
        with self.assertRaisesRegex(ValueError, "GP identifiers"):
            recognition.compare(self.pools, self.rows * 2, self.fields)
        with self.assertRaisesRegex(ValueError, "five emergency"):
            recognition.compare(self.pools, self.rows, {})
        with self.assertRaisesRegex(ValueError, "six candidate"):
            recognition.compare({**self.pools, "DOID": set()}, self.rows, self.fields)
        with self.assertRaisesRegex(ValueError, "partition"):
            recognition.compare(self.pools, [usage.Addition("001234", 10, "other", True)], self.fields)
