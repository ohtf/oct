# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Synthetic displays, counts and provider bands for the A&E spelling test."""

import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.pilot import emergency, emergency_wording as ew, providers, releases, sources


def candidate(source, key, text):
    return sources.Candidate(source, key, text, None)


class EmergencyWordingTests(unittest.TestCase):
    def annual(self, label):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "annual.csv"
            with path.open("w", encoding="cp1252", newline="") as f:
                rows = csv.writer(f)
                rows.writerow(emergency.HEADER)
                for name in emergency.FIELDS:
                    secondary = name == "Secondary Diagnosis Code"
                    for text, n in [(label + " (123456789012345100)", "1,000"),
                                    ("None (123456789012345101)", 40),
                                    ("NULL (123456789012345102)", 60),
                                    ("INVALID (INVALID)", 50),
                                    (f"{name} Total ({name} Total)", 1150 if secondary else 1200)]:
                        rows.writerow(["2025/26", name, text, "Attendances", n])
                    if not secondary:
                        rows.writerow(["2025/26", name, "Not Submitted (Not Submitted)", "Attendances", 50])
            fields, descriptions = ew.read(path, range(2025, 2026))
            return fields[2025], descriptions[2025]

    def test_keep_inner_parentheses_and_missing_displays_in_denominator(self):
        fields, labels = self.annual("  Prïvate (7) (example)")
        result = ew.compare(fields, labels, [
            candidate("SYMP", "one", "prïvate (7)"), candidate("OBI", "two", "prïvate"),
            candidate("DOID", "three", "none"), candidate("DOID", "four", "null"),
        ])
        self.assertEqual(result["distinct_identifiers"], 3)
        self.assertEqual(result["missing_in_any_field"], 2)
        self.assertEqual(result["missing_in_some_fields_only"], 0)
        field = result["fields"]["Chief Complaint"]
        self.assertEqual(field["identifiers"], 3)
        self.assertEqual(field["missing_display"]["count"], 100)
        self.assertEqual(field["verbatim"]["count"], 0)
        self.assertEqual(field["first_character"]["count"], 1000)
        self.assertEqual(field["unique_both"], field["normalised"])
        self.assertEqual(field["normalised"]["identifiers"], 1)
        self.assertAlmostEqual(field["normalised"]["percent_of_coded"], 100 * 1000 / 1100)
        self.assertAlmostEqual(field["normalised"]["percent_of_field_total"], 100 * 1000 / 1200)
        self.assertEqual(field["by_source"]["OBI"]["count"], 0)
        self.assertNotIn("local", field)
        self.assertNotIn("gp", field)
        for bad in ("", "Unqualified", " (empty)"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.annual(bad)

    def test_repeated_release_must_preserve_every_normalised_display(self):
        _, labels = self.annual("Private  (example)")
        _, later = self.annual("private (Example)")
        self.assertEqual(ew.check_repeated(labels, later), {"field_identifiers": 15, "different_after_trimming": 5})
        name = emergency.FIELDS[0]
        for change in ("other (example)", None):
            later[name]["123456789012345100"] = change
            with self.assertRaisesRegex(ValueError, "normalised displays"):
                ew.check_repeated(labels, later)
        later[name].pop("123456789012345100")
        with self.assertRaisesRegex(ValueError, "identifiers"):
            ew.check_repeated(labels, later)
        later.pop(name)
        with self.assertRaisesRegex(ValueError, "fields"):
            ew.check_repeated(labels, later)

    def test_require_uniqueness_across_fields_and_both_pools_before_filtering(self):
        fields = {"first": emergency.Field({"101": 10, "102": 20, "103": 30, "104": 40}, 100, 0, None),
                  "second": emergency.Field({"101": 1, "105": 2, "106": 3}, 6, 0, None)}
        displays = {"first": {"101": "Alpha (x)", "102": "Two  WORDS (y)", "103": "gamma (z)", "104": None},
                    "second": {"101": "Alpha (x)", "105": "ALPHA (y)", "106": "gamma (z)"}}
        pool = [candidate("SYMP", "a", "Alpha"), candidate("SYMP", "b", "alpha"),
                candidate("NCIT", "c", "two words"), candidate("OBI", "d", "gamma")]
        result = ew.compare(fields, displays, pool)
        field = result["fields"]["first"]
        self.assertEqual(field["verbatim"]["count"], 40)
        self.assertEqual(field["first_character"]["count"], 40)
        self.assertEqual(field["normalised"]["count"], 60)
        for result_field in result["fields"].values():
            self.assertNotIn("largest_single_match", result_field)
        self.assertEqual(field["unique_both"]["count"], 20)
        self.assertEqual(field["initial_pool"]["count"], 10)
        self.assertEqual(field["by_source"]["SYMP"]["identifiers"], 1)
        self.assertEqual(result["fields"]["second"]["unique_both"]["count"], 0)
        displays["second"]["105"] = None
        self.assertEqual(ew.compare(fields, displays, pool)["fields"]["first"]["unique_both"]["count"], 20)
        # A second candidate in another source counts even if the spelling is identical.
        pool.append(candidate("DOID", "e", "two words"))
        field = ew.compare(fields, displays, pool)["fields"]["first"]
        self.assertEqual(field["unique_both"]["count"], 0)
        self.assertEqual(field["normalised"]["count"], 60)
        self.assertEqual(field["initial_pool"]["count"], 30)
        self.assertEqual(field["by_source"]["NCIT"]["count"], 20)

    def test_do_not_fill_missing_text_or_reassign_an_agreeing_gp_spelling(self):
        fields = {"a": emergency.Field({"111": 1, "222": 2, "333": 3, "444": 4}, 10, 0, None),
                  "b": emergency.Field({"444": 4, "111": 5}, 9, 0, None)}
        displays = {"a": {"111": "Secret (x)", "222": "Echo (y)", "333": "Third (z)", "444": None},
                    "b": {"444": "Fourth (y)", "111": "Secret (z)"}}
        gp = {"111": ("Secret (x)", "secret"), "222": ("ECHO (y)", "echo"), "333": ("Other (z)", "other"),
              "444": ("Fourth (y)", "fourth"), "555": ("Third (z)", "third"), "666": ("echo (z)", "echo")}
        pool = [candidate("SYMP", str(i), text) for i, text in enumerate(["Secret", "Echo", "Third", "Fourth"])]
        result = ew.compare(fields, displays, pool, gp=gp)
        field = result["fields"]["a"]
        self.assertEqual(result["missing_in_some_fields_only"], 1)
        self.assertEqual(result["multiple_nonempty_displays"], 1)
        self.assertEqual(field["unique_both"]["count"], 6)
        self.assertEqual(field["gp"]["identifier"]["count"], 10)
        self.assertEqual(field["gp"]["same_full_verbatim"]["count"], 1)
        self.assertEqual(field["gp"]["same_normalised_body"]["count"], 3)
        self.assertEqual(field["gp"]["unique_all_three"]["count"], 1)
        self.assertEqual(result["fields"]["b"]["gp"]["unique_all_three"]["count"], 9)
        for marker in ("Secret", "Fourth", '"111"', '"444"'):
            self.assertNotIn(marker, json.dumps(result))
        displays["a"].pop("444")
        with self.assertRaisesRegex(ValueError, "keys"):
            ew.compare(fields, displays, pool)

    def test_central_provider_bounds_use_opposite_ends_and_exclude_ineligible(self):
        labels = {"a": {"101": "Example (x)", "102": None}}
        fields = {"a": emergency.Field({"101": 12000, "102": 8000}, 20000, 0, None)}
        data = {
            "XXX": {"a": {"101": providers.Band(1000, 1004), "102": providers.Band(9000, 9004)}},
            "YYY": {"a": {"101": providers.Band(6000, 6006), "102": providers.Band(4000, 4002)}},
            "AAA": {"a": {"102": providers.Band(10000, 10004)}},
            "BBB": {"a": {"101": providers.Band(10000, 10004)}},
            "ZZZ": {"a": {"102": providers.Band(9999, 10005), "invalid": providers.Band(10, 14)}},
            "Unknown": {"a": {"101": providers.Band(20000, 20004)}},
        }
        result = ew.compare(fields, labels, [candidate("SYMP", "hidden", "example")], data=data)
        limits = result["fields"]["a"]["local"]["normalised"]
        self.assertEqual(limits, {
            "providers": 4, "trim_each_end": 1,
            "central_percent_lower": 100 * 1000 / 10004,
            "central_percent_upper": 100 * 6006 / 10006,
        })
        for marker in ("XXX", "YYY", "hidden", "Example"):
            self.assertNotIn(marker, json.dumps(result))

    def test_central_bounds_allow_the_order_to_change_and_never_fall_back_to_extremes(self):
        def pair(lo, hi):
            return providers.split({"1": providers.Band(lo, hi), "2": providers.Band(10000, 10000)}, {"1"})

        values = [pair(10, 1000), pair(100, 100), pair(200, 200), pair(300, 300), pair(400, 400)]
        for n in range(4):
            self.assertEqual(providers.local(values[:n], central=True), {
                "providers": n, "trim_each_end": 0,
                "central_percent_lower": None, "central_percent_upper": None,
            })
        for sample in (values, values[::-1], values * 2):
            self.assertEqual(providers.local(sample, central=True), {
                "providers": len(sample), "trim_each_end": len(sample) // 4,
                "central_percent_lower": 100 * 100 / 10100,
                "central_percent_upper": 100 * 400 / 10400,
            })

    def test_comparator_registration_stays_separate_from_authoring(self):
        for group in ("candidates", "investigations"):
            self.assertTrue(set(releases.GROUPS["emergency-wording"]).isdisjoint(releases.GROUPS[group]))
