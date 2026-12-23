# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H3: independent design examples only. No real study outcomes."""

import json
import subprocess
import sys
import unittest
from itertools import product
from math import comb, lcm, prod
from unittest.mock import patch

from tools.pilot import study_size as size


class StudySizeTests(unittest.TestCase):
    def test_published_limits_and_zero_event_boundaries(self):
        # NIST Technical Note 2119, example 8: one-sided 95% lower limit = 0.656.
        self.assertAlmostEqual(size.lower(20, 17), 0.656, places=3)
        self.assertEqual(size.lower(10, 0), 0)
        for n in (1, 4, 16, 96):
            self.assertAlmostEqual(size.lower(n, n), 0.05 ** (1 / n))
        for n, x in [(0, 0), (2, -1), (10, 11), (101, 1)]:
            with self.assertRaises(ValueError):
                size.lower(n, x)
        result = size.analyse(1)
        self.assertEqual(result["one_sided_alpha"], 0.05)
        self.assertEqual(result["minimum_perfect_denominator_by_target_percent"], {"95": 59, "99": 299})
        self.assertIsNone(result["minimum_exact_for_95_percent"])
        self.assertEqual(result["maximum_nonexact_selections_for_99_percent"], {})
        self.assertAlmostEqual(result["illustrative_independent_lower_limits"]["14/16"], 0.6561748)
        self.assertAlmostEqual(result["illustrative_discordance_upper_limits"]["1/16"], 0.2639574)
        for scenario in result["independent_task_scenarios"]:
            self.assertEqual(scenario["probability_both_cutoffs"], 0)
        for scenario in result["approximate_paired_design"]["scenarios"]:
            self.assertIsNone(scenario["independent"]["approximate_power_at_requested_size"])
        risks = result["independent_relevant_opportunities"]
        n = risks["minimum_with_no_events_for_upper_below_0.001"]
        self.assertEqual(n, 2995)
        self.assertLess(0.999 ** n, 0.05)
        self.assertGreater(0.999 ** (n - 1), 0.05)
        for count, data in risks["by_count"].items():
            self.assertAlmostEqual((1 - data["upper_if_zero"]) ** int(count), 0.05, places=12)
            self.assertAlmostEqual(data["chance_of_zero_at_0.001"], 0.999 ** int(count), places=12)

    def test_integer_tails_against_direct_binomial_probabilities(self):
        for n, p in product(range(1, 43), (0, 1, 5, 17, 50, 95, 99, 100)):
            expected = [comb(n, i) * p ** i * (100 - p) ** (n - i) for i in range(n + 1)]
            self.assertEqual(list(size.weights(n, p)), expected)
            if p < 100:
                largest = max((k for k in range(n + 1) if sum(expected[:k + 1]) * 20 <= 100 ** n), default=-1)
                self.assertEqual(size.error_limit(n, 100 - p), largest)
        self.assertEqual(size.error_limit(1, 5), 0)  # exactly 0.05
        for n, target, limit in [(58, 95, -1), (59, 95, 0), (298, 99, -1), (299, 99, 0), (800, 95, 29),
                                 (800, 99, 3), (1600, 99, 9), (4000, 95, 177)]:
            self.assertEqual(size.error_limit(n, target), limit)
        for n, target in ((0, 95), (8, 0), (8, 101)):
            with self.assertRaises(ValueError):
                size.error_limit(n, target)

    def test_precision_changes_with_the_number_of_actual_selections(self):
        limits = size.analyse(19)["maximum_nonexact_selections_for_99_percent"]
        self.assertEqual(limits["299"], 0)
        self.assertIsNone(limits["298"])
        self.assertEqual(size.allowances(800, 200), [3] * 30)
        self.assertEqual(size.allowances(800, 0)[:5], [0, 1, 2, 3, 3])
        limits = size.allowances(1600, 400)
        self.assertEqual((len(limits), limits[0], limits[-1]), (66, 9, 8))
        # With perfect abstention only the exact-answer screen could bind.
        best = size.joint(800, 200, [3] * 30, 97, 0, 0)
        self.assertEqual(best["probability_exact_cutoff"], best["probability_both_cutoffs"])
        self.assertEqual(size.joint(800, 200, [3] * 30, 100, 0, 100)["probability_both_cutoffs"], 0)

    def test_conditional_selection_against_exhaustive_small_response_tables(self):
        # Answerable: exact, incorrect selection, no selection. Control: selection, no selection.
        for limits in ([2, 1, 0], [1, 0, -1], [0] * 4, [-1], []):
            both = exact = 0
            for responses in product(range(3), repeat=4):
                missed = 4 - responses.count(0)
                if missed >= len(limits):
                    continue
                for controls in product(range(2), repeat=2):
                    p = prod((0.8, 0.05, 0.15)[i] for i in responses) * prod((0.9, 0.1)[i] for i in controls)
                    exact += p
                    if sum(controls) + responses.count(1) <= limits[missed]:
                        both += p
            result = size.joint(4, 2, limits, 80, 25, 10)
            self.assertAlmostEqual(result["probability_exact_cutoff"], exact)
            self.assertAlmostEqual(result["probability_both_cutoffs"], both)
            self.assertAlmostEqual(result["probability_both_in_all_settings_if_independent"], both ** 6)

    def test_discordance_and_cluster_limits(self):
        result = size.paired(800, 0.05, 0.80)
        self.assertEqual(result["maximum_common_exact_rate"], 0.975)
        self.assertEqual(result["expected_discordant_at_requested_size"], 40)
        self.assertFalse(result["sparse_at_approximate_required_size"])
        self.assertTrue(size.paired(800, 0.02, 0.80)["sparse_at_approximate_required_size"])
        self.assertTrue(size.paired(1600, 0.02, 0.80)["sparse_at_approximate_required_size"])
        self.assertFalse(size.paired(16, 0.05, 0.80)["sparse_at_approximate_required_size"])
        power = "approximate_power_at_requested_size"
        self.assertIsNone(size.paired(399, 0.05, 0.80)["independent"][power])
        self.assertIsNotNone(size.paired(400, 0.05, 0.80)["independent"][power])
        self.assertIsNone(size.paired(400, 0.05, 0.80)["ten_per_group"][power])
        self.assertIsNone(size.paired(816, 0.05, 0.80)["ten_per_group"][power])
        self.assertAlmostEqual(result["independent"][power], 0.8119131898703725)
        self.assertAlmostEqual(result["ten_per_group"][power], 0.6758227359982146)
        for field, n, blocks, hours in [("independent", 773, 49, 5292), ("ten_per_group", 1121, 75, 8100)]:
            row = result[field]
            self.assertEqual(row["approximate_required_answerable_per_setting"], n)
            work = row["rounded_workload"]
            self.assertEqual(work["blocks"], blocks)
            self.assertEqual(work["answerable_per_setting"], blocks * 16)
            self.assertEqual(work["tasks_across_settings"], blocks * 120)
            self.assertEqual(work["paired_person_hours_at_default_rates"], hours)
        self.assertEqual(result["answerable_per_setting_given_equal_groups"],
                         {"10": None, "40": 21680, "100": 1200, "200": 1200})
        for q, z in product((0.02, 0.04, 0.05, 0.08, 0.10), (0.8416212335729143, 1.2815515655446004)):
            r = size.paired(800, q, 0.8 if z < 1 else 0.9)
            for k, n in r["answerable_per_setting_given_equal_groups"].items():
                groups = int(k)
                step = lcm(groups, 16)
                need = q * ((1.6448536269514722 + z) / 0.02) ** 2
                expected = next((s for s in range(step, 100000, step)
                                 if s / (1 + (s / groups - 1) * 0.05) >= need), None)
                self.assertEqual(n, expected)

    def test_default_design_is_hypothetical_and_never_reads_a_study(self):
        with patch.object(size.study.releases, "workspace", side_effect=AssertionError("opened a study")):
            r = size.analyse()
        self.assertEqual((r["blocks"], r["answerable_per_setting"], r["controls_per_setting"]), (50, 800, 200))
        self.assertEqual(r["minimum_exact_for_95_percent"], 771)
        example = r["independent_task_scenarios"][2]
        self.assertAlmostEqual(example["probability_both_cutoffs"], 0.32938849387499)
        self.assertAlmostEqual(example["probability_exact_cutoff"], 0.87133390454181)
        self.assertIn("No pilot inference", r["scope"])
        for args in ((0, 80), (251, 80), (20, 100)):
            with self.assertRaises(ValueError):
                size.analyse(*args)
        cmd = [sys.executable, "-m", "tools.pilot", "study-size", "--power-percent", "90", "--blocks", "3"]
        self.assertEqual(json.loads(subprocess.check_output(cmd)), size.analyse(3, 90))
