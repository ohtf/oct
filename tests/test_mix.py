# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1: preserve independent teams and count work that never yields a proposal."""

import json
import subprocess
import sys
import unittest
from fractions import Fraction
from itertools import product
from unittest.mock import patch

from tools.pilot import mix, planning


class MixTests(unittest.TestCase):
    def forecast(self, percent, people=8, *, target=20000, case="central", commission=None, **options):
        return mix.forecast(planning.Team(people=people), planning.SCENARIOS[case],
                            commission or mix.Commission(), target, percent, **options)

    def test_pure_adoption_matches_existing_workload_in_every_scenario(self):
        for case, scenario in planning.SCENARIOS.items():
            team = planning.Team()
            plan = self.forecast(0, people=4, case=case)
            original = scenario.forecast(team, 20000)
            for field in ("person_hours", "months_including_setup", "production_weeks"):
                self.assertAlmostEqual(plan[field], original[field])
            for role, hours in original["person_hours_by_role"].items():
                self.assertAlmostEqual(plan["person_hours_by_role"]["adoption"][role], hours)
            self.assertEqual(plan["people_by_team"], {"adoption": 4, "writers": 0, "panel": 0})
            self.assertEqual(plan["expected_panel_reviews"], 0)

    def test_two_reviews_only_on_submissions_and_count_withdrawals(self):
        # For 81 accepted, expect 108 submissions from 120 slots: 12 withdrawals.
        plan = self.forecast(100, target=81)
        self.assertEqual((plan["expected_slots"], plan["expected_submissions"]), (120, 108))
        self.assertEqual(plan["expected_panel_reviews"], 216)
        self.assertEqual(plan["expected_source_rows"], 0)
        self.assertEqual(plan["person_hours_by_role"]["panel"], {
            "reviewer-a": 5.4, "reviewer-b": 5.4, "adjudicator": 3.6,
        })
        self.assertEqual(plan["person_hours_by_team"], {"adoption": 0, "writers": 24, "panel": 14.4})
        self.assertEqual(plan["people_by_team"], {"adoption": 0, "writers": 5, "panel": 3})
        self.assertEqual(plan["longest"], ["writers", "panel"])
        self.assertEqual(plan["production_weeks"], 0.24)
        fast = self.forecast(100, target=81, commission=mix.Commission(8, 0, 90))
        self.assertEqual(fast["expected_slots"], 90)
        self.assertEqual(fast["person_hours_by_team"]["writers"], 12)

    def test_separate_rosters_and_inverse_deadline(self):
        stuck = self.forecast(25, people=4)
        self.assertEqual(stuck["minimum_people_for_separate_roles"], 7)
        self.assertEqual(stuck["blocked_by"], ["insufficient_people"])
        for key in ("people_by_team", "production_weeks", "months_including_setup"):
            self.assertIsNone(stuck[key])
        plan = self.forecast(25)
        self.assertEqual(plan["people_by_team"], {"adoption": 3, "writers": 2, "panel": 3})
        self.assertEqual(plan["production_weeks"], 50)
        self.assertAlmostEqual(plan["person_hours"], 3000 + 5000 * 64 / 135)
        self.assertEqual(plan["deadline"]["minimum_people_by_team"], {"adoption": 5, "writers": 3, "panel": 3})
        self.assertEqual(plan["deadline"]["minimum_people"], 11)
        self.assertEqual(plan["deadline"], stuck["deadline"])
        self.assertLessEqual(self.forecast(25, people=11)["months_including_setup"], 12)
        self.assertGreater(self.forecast(25, people=10)["months_including_setup"], 12)

    def test_source_limit_only_fills_shortfall_with_distinct_original_work(self):
        plan = self.forecast(0, source_rows=25492)
        self.assertEqual(plan["expected_source_rows"], 25492)
        self.assertEqual((plan["adopted"], plan["original"]), (19119, 881))
        self.assertEqual(plan["additional_original_due_to_source_limit"], 881)
        self.assertAlmostEqual(plan["expected_slots"], 881 / 0.675)
        self.assertEqual(self.forecast(1, target=101)["original"], 2)
        self.assertEqual(self.forecast(25, source_rows=25492), self.forecast(25))
        limited = self.forecast(10, target=10, source_rows=5)
        self.assertEqual((limited["adopted"], limited["original"]), (3, 7))
        self.assertLessEqual(limited["expected_source_rows"], 5)
        self.assertEqual(limited["additional_original_due_to_source_limit"], 6)
        self.assertEqual(self.forecast(0, source_rows=0)["adopted"], 0)

    def test_caps_bind_separately_without_double_counting(self):
        case = planning.SCENARIOS["central"]
        basic = self.forecast(25)
        team = planning.Team(people=8, adjudication_hours=5)
        limited = mix.forecast(team, case, mix.Commission(), 20000, 25, panel_cap=1)
        self.assertEqual(basic["person_hours"], limited["person_hours"])
        self.assertAlmostEqual(limited["production_weeks"], 2000 / 9)
        self.assertEqual(limited["longest"], ["panel_adjudication"])
        self.assertIsNone(limited["deadline"]["minimum_people"])
        self.assertEqual(limited["deadline"]["blocked_by"], ["adoption_adjudication", "panel_adjudication"])
        stopped = self.forecast(25, panel_cap=0)
        self.assertIsNone(stopped["months_including_setup"])
        self.assertEqual(stopped["blocked_by"], ["panel_adjudication"])
        self.assertEqual(stopped["deadline"]["blocked_by"], ["panel_adjudication"])
        self.assertEqual(self.forecast(0, panel_cap=0), self.forecast(0))
        reserved = mix.forecast(planning.Team(people=8, reserve_percent=20), case, mix.Commission(), 20000, 25)
        self.assertEqual(reserved["production_weeks"], 62.5)
        # Exactly one year: no setup, 40 weeks at 20 h with 20 h/week of disputes.
        team = planning.Team(people=5, weeks_per_year=40, setup_months=0, adjudication_hours=20)
        exact = mix.forecast(team, case, mix.Commission(), 18000, 0)
        self.assertEqual(exact["production_weeks"], 40)
        self.assertEqual(exact["deadline"]["minimum_people"], 5)
        self.assertEqual(exact["deadline"]["adjudication_hours_needed_per_week"]["adoption"], 20)

    def test_allocation_is_minimal_against_every_small_split(self):
        for n in range(7, 14):
            splits = [(a, b, n - a - b) for a in range(3, n - 3) for b in range(1, n - a - 2)]
            for loads in product((1, 3, 7), repeat=3):
                def duration(split):
                    return max(Fraction(h, p) for h, p in zip(loads, split, strict=True))
                result = mix.allocate(dict(zip(("adoption", "writers", "panel"), map(Fraction, loads))), n)
                actual = result["adoption"], result["writers"], result["panel"]
                self.assertIn(actual, splits)
                self.assertEqual(duration(actual), min(map(duration, splits)))

    def test_reject_invalid_assumptions_and_do_not_read_sources(self):
        for options in [(0, 0, 1), (1441, 0, 1), (1, -1, 1), (1, 100, 1), (1, 0, 0), (1, 0, 101)]:
            with self.assertRaises(ValueError):
                mix.Commission(*options)
        for options in ({"percent": -1}, {"percent": 101}, {"source_rows": -1}, {"panel_cap": -1},
                        {"percent": 0, "deadline": 3}, {"target": 0}, {"panel_cap": 161}):
            with self.assertRaises(ValueError):
                self.forecast(**({"percent": 0} | options))
        command = [sys.executable, "-m", "tools.pilot", "plan-mix", "--people", "8", "--target", "100"]
        full = json.loads(subprocess.check_output(command))
        self.assertEqual(set(full["by_minimum_original_percent"]), {"0", "25", "50", "75", "100"})
        for bad in (["--original-percent", "1"] * 2, ["--within-months", "0"], ["--original-yield", "0"]):
            result = subprocess.run(command + bad, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
        with patch.object(planning.releases, "workspace", side_effect=AssertionError("private files accessed")):
            self.assertEqual(self.forecast(75)["original"], 15000)
