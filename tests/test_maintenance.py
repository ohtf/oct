# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Permanent selections in small synthetic settings. No published or clinical content."""

import json
import unittest
from collections import Counter
from itertools import product

from tools.pilot import emergency, maintenance, medicines, settings, usage


def period(sequence: str) -> settings.Period:
    counts = {f"test-{c}": n for n, c in enumerate(reversed(sequence), 1)}
    return settings.Period(
        [usage.Addition(k, n * 10, "other", True) for k, n in counts.items()],
        {"Investigation": emergency.Field(counts, sum(counts.values()) + 4, 3, 1)},
        Counter(counts), 2 * sum(counts.values()),
        medicines.Stock({}, Counter(counts), Counter(counts)),
    )


def series(first_target="gf"):
    return [(2022, period("abcdef"), period(first_target)),
            (2023, period("cgfbdh"), period("gcb")),
            (2024, period("dagehi"), period("dgacb"))]


class MaintenanceTests(unittest.TestCase):
    def test_return_and_first_selection_differ_from_first_observation(self):
        result = maintenance.compare(series(), k=2, batch=1, increments=(1,))
        middle = result["2023"]["turnover"]
        self.assertEqual(middle["entering"], 2)
        self.assertEqual(middle["first_selected"], 2)  # c and g
        self.assertEqual(middle["first_seen_and_selected"], 1)  # only g
        self.assertEqual(middle["first_seen_and_selected_allocation"]["both"], 1)
        self.assertEqual(middle["leaving"], 2)
        self.assertEqual(middle["leaving_absent_from_baseline"], 1)
        latest = result["2024"]["turnover"]
        self.assertEqual(latest["returning"], 1)  # a
        self.assertEqual(latest["first_selected"], 1)  # d
        self.assertEqual(latest["first_seen_and_selected"], 0)
        self.assertEqual(latest["ever_selected"], 5)
        self.assertEqual(latest["earlier_selections_outside_current"], 3)
        self.assertEqual(latest["earlier_selections_absent_from_baseline"], 2)
        self.assertNotIn("test-", json.dumps(result))

    def test_additional_places_are_never_recycled_and_controls_use_the_first_order(self):
        results = maintenance.compare(series(), k=2, batch=1, increments=(1, 2))
        second = results["2023"]["strategies"]
        self.assertEqual(second["add_1"]["places"], 3)
        self.assertEqual(second["add_1"]["absent_from_baseline"], 1)
        self.assertEqual(second["add_1"]["pca"]["matched"], 3)
        self.assertEqual(second["add_2"]["pca"]["matched"], 6)
        self.assertEqual(second["initial_2"]["pca"]["matched"], 3)
        latest = results["2024"]["strategies"]
        # Target weights d=5, g=4, a=3, c=2, b=1.
        for name, places, matched in (
            ("static", 2, 4), ("annual", 2, 8), ("retained", 5, 15), ("staged", 3, 10),
            ("add_1", 4, 11), ("initial_1", 4, 11), ("add_2", 6, 15), ("initial_2", 6, 11),
        ):
            with self.subTest(name=name):
                row = latest[name]
                self.assertEqual(row["places"], places)
                self.assertEqual(row["pca"]["matched"], matched)
                self.assertEqual(row["gp"]["estimated_additions"], 10 * matched)
                self.assertEqual(row["scmd"]["matched"], matched)
                self.assertEqual(row["emergency"]["Investigation"]["count"], matched)
        self.assertEqual(latest["initial_2"]["absent_from_target"], 2)
        self.assertEqual(latest["add_2"]["outside_annual_selection"], 4)

    def test_coded_minimum_uses_separate_denominators_and_retains_all_ties(self):
        all_keys = {"test-a", "test-b"}
        full = maintenance.score(period("ab"), all_keys, all_keys, all_keys, all_keys)
        self.assertEqual(full["minimum_coded_percent"], 100)
        self.assertEqual(full["weakest_groups"], ["Investigation", "PCA", "SCMD", "other"])
        self.assertEqual(full["pca"]["percent_of_all_items"], 50)
        self.assertEqual(full["emergency"]["Investigation"]["percent_of_field_total"], 300 / 7)
        later = period("ab")
        later.fields["Investigation"] = emergency.Field({"test-c": 3}, 4, 0, 1)
        self.assertEqual(maintenance.score(later, all_keys, all_keys, set(), set())["weakest_groups"],
                         ["Investigation"])

    def test_target_changes_never_drive_updates(self):
        a, b = (maintenance.compare(series(t), k=2, batch=1, increments=(1,)) for t in ("gf", "ab"))
        self.assertNotEqual(a.pop("2022")["strategies"], b.pop("2022")["strategies"])
        self.assertEqual(a, b)

    def test_balancing_credits_retained_keys_across_groups_and_restarts_exactly(self):
        groups = {"a": {"s": 10, "a": 1}, "b": {"b": 2.5, "s": 1}, "c": {"c": 7}}
        self.assertEqual(usage.balanced_order(groups, 3, retained=["s", "s", "absent"]), ["c", "b", "a"])
        with self.assertRaisesRegex(ValueError, "exceeds"):
            usage.balanced_order(groups, 4, retained=["s"])
        # Every prefix of the original balanced order must give the same continuation.
        choices = [{k: n / 2 for k, n in zip("abc", counts) if n}
                   for counts in product(range(3), repeat=3) if any(counts)]
        for a, b in product(choices, repeat=2):
            groups = {"a": a, "b": b}
            order = settings.full_order(groups)
            for split in range(1, len(order)):
                self.assertEqual(usage.balanced_order(groups, len(order) - split, retained=order[:split]),
                                 order[split:])

    def test_reject_missing_years_bad_budgets_and_short_first_order(self):
        rows = series()
        for invalid in ([], rows[::2], rows[::-1], [rows[0], rows[0]]):
            with self.assertRaises(ValueError):
                maintenance.compare(invalid, k=2, batch=1, increments=(1,))
        for k, batch, rates in ((0, 1, ()), (2, True, ()), (2, 1, (0,)), (2, 1, (1, 1)), (2, 1, (3,))):
            with self.assertRaises(ValueError):
                maintenance.compare(rows, k=k, batch=batch, increments=rates)
