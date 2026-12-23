# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Leave one synthetic provider out of each earlier field, before scoring."""

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.pilot import emergency, providers, releases, transfer, usage
from tools.pilot.providers import Band


class TransferTests(unittest.TestCase):
    def test_charge_each_priority_key_once_and_keep_the_gp_order(self):
        order = ["first", "second", "third", "fourth"]
        extra = {"last", "second"}
        self.assertEqual(transfer.fill(extra, order, 2), extra)
        self.assertEqual(transfer.fill(extra, order, 3), extra | {"first"})
        self.assertEqual(transfer.fill(extra, order, 4), extra | {"first", "third"})
        self.assertEqual(transfer.fill(set(), order, 1), {"first"})
        for n in (0, 1, 5):
            with self.assertRaisesRegex(ValueError, "budget"):
                transfer.fill(extra, order, n)
        with self.assertRaisesRegex(ValueError, "distinct"):
            transfer.fill(set(), ["first", "first"], 2)

    def test_exclude_own_only_keys_keep_shared_keys_and_score_new_providers(self):
        field = "Chief Complaint"
        a, b, c, unknown, new, spare = [f"12345678901234510{i}" for i in range(6)]
        one = Band(1, 7)
        previous = {
            "Z01": {field: {a: one, b: one, "invalid": one}},
            "Z02": {field: {b: one, c: one}, "Investigation": {a: one}},
            "Z03": {field: {"invalid": one}},
            "Unknown": {field: {unknown: one, a: one}},
        }
        target = {
            # The other provider also recorded b. Its investigation a must not count.
            "Z01": {field: {a: Band(501, 501), b: Band(9499, 9499), "invalid": one}},
            "Z02": {field: {a: Band(9500, 9500), c: Band(500, 501)}},
            # No earlier coded history (or none at this code).
            "Z03": {field: {c: Band(10000, 10000)}},
            "Z04": {field: {unknown: Band(5000, 5000), new: Band(5000, 5000)}},
            "Z05": {field: {new: Band(9999, 10001), "invalid": Band(100, 100)}},
            "Unknown": {field: {new: Band(20000, 20000)}},
        }
        earlier = emergency.Field({a: 2, b: 2, c: 1, unknown: 1}, 8, 2, 0)
        later = emergency.Field({a: 10001, b: 9499, c: 10500, unknown: 5000, new: 35000}, 70101, 101, 0)
        result = transfer.compare(field, previous, target, earlier, later, [new, c, a, spare, b], places=5)
        other = result["other_providers"]
        self.assertEqual((other["providers"], other["below_95_lower"], other["below_95_upper"]), (4, 2, 3))
        self.assertEqual(other["minimum_percent_upper"], 0)
        self.assertEqual((result["other_provider_identifiers_min"], result["other_provider_identifiers_max"]), (2, 3))
        filled = result["other_providers_then_gp"]
        self.assertEqual((filled["providers"], filled["below_95_lower"], filled["below_95_upper"]), (4, 1, 1))
        self.assertEqual(filled["minimum_percent_lower"], 50)
        own = result["with_own_field_history"]
        self.assertEqual(own["own"]["providers"], 2)
        self.assertEqual(own["own"]["minimum_percent_lower"], 5)
        self.assertEqual(own["own"]["below_95_upper"], 1)
        self.assertEqual(own["other_providers"]["providers"], 2)
        self.assertEqual(own["other_providers"]["minimum_percent_lower"], 94.99)
        self.assertEqual(own["other_providers"]["below_95_upper"], 2)
        national = result["national"]
        self.assertEqual(national["earlier_known_provider_identifiers"], 3)
        self.assertEqual(national["earlier_single_provider_identifiers"], 2)
        self.assertEqual(national["earlier_field"]["count"], 35000)
        self.assertEqual(national["gp"]["count"], 65000)
        self.assertEqual(national["absent_earlier"]["count"], 35000)
        self.assertEqual(national["earlier_field_then_gp"]["count"], 70000)
        self.assertEqual(national["places_changed_from_gp"], 1)
        for value in [*target, a, b, c, unknown, new, spare]:
            self.assertNotIn(value, json.dumps(result))

    def test_missing_history_is_not_a_zero_score(self):
        name = "Investigation"
        previous = emergency.Field({"1": 10}, 10, 0, 0)
        later = emergency.Field({"2": 10000}, 10000, 0, 0)
        for data in ({}, {"Z01": {name: {"2": Band(10000, 10000)}}}):
            result = transfer.compare(name, {}, data, previous, later, ["2"], places=1)
            self.assertEqual(result["national"]["absent_later"], 1)
            self.assertEqual(result["other_providers"]["below_95_lower"], len(data))
            self.assertEqual(result["other_providers_then_gp"]["below_95_upper"], 0)
            for same in result["with_own_field_history"].values():
                self.assertEqual(same["providers"], 0)
                self.assertIsNone(same["minimum_percent_lower"])

    def test_periods_and_assets_are_separate_from_authoring(self):
        fields = {y: {name: (y, name) for name in emergency.FIELDS} for y in range(2022, 2026)}

        def local(path, y, national):
            self.assertEqual(path.name, f"ae-{y - 2000}{y - 1999}-provider.csv")
            self.assertEqual(national, fields[y])
            return {str(i): {} for i in range(y - 2020)} | {"Unknown": {}}

        def gp(path):
            return [usage.Addition(path.name, 40, "other", True)]

        def compare(name, earlier, later, a, b, order):
            self.assertEqual(a, (b[0] - 2, name))
            self.assertEqual(len(later), len(earlier) + 2)
            return order

        with patch.object(releases.Asset, "checked", lambda a, folder: folder / a.filename), \
                patch.object(emergency, "years", return_value=fields), \
                patch.object(usage, "read_usage", side_effect=gp), \
                patch.object(providers, "read", side_effect=local), \
                patch.object(transfer, "compare", side_effect=compare):
            result = transfer.analyse(Path("."))
        self.assertEqual(len(result["sha256"]), 8)
        self.assertEqual(set(result["holdouts"]), {"2024", "2025"})
        for y, filename in [(2024, "gp-2022-23.tsv"), (2025, "gp-2023-24.tsv")]:
            record = result["holdouts"][str(y)]
            self.assertEqual(record["fields"], dict.fromkeys(emergency.FIELDS, [filename]))
            self.assertEqual(record["later_provider_codes"], y - 2020)
            self.assertEqual(record["later_codes_absent_earlier"], 2)
        for pool in ("candidates", "investigations"):
            self.assertTrue(set(releases.GROUPS["provider-transfer"]).isdisjoint(releases.GROUPS[pool]))
