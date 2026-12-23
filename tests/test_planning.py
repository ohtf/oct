# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Planning arithmetic uses assumptions. Completed reviews predict recommendations only."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.pilot import planning


class PlanningTests(unittest.TestCase):
    def setUp(self):
        self.team = planning.Team()
        self.case = planning.SCENARIOS["central"]

    def test_person_hours_and_sequential_assessment(self):
        values = planning.scenarios(self.team, [5000, 20000])["scenarios"]
        self.assertEqual(values["central"]["sample_500_person_hours"], 75)
        self.assertEqual(values["central"]["sample_500_assumed_acceptances"], 375)
        for name, hours in (("clear_evidence", 5000 / 3), ("central", 4000), ("specialist", 100000 / 9)):
            result = values[name]["targets"]["20000"]
            self.assertAlmostEqual(result["person_hours"], hours)
            self.assertAlmostEqual(result["months_including_setup"], 3 + hours * 12 / 3680)
            self.assertEqual(result["constraint"], "team")
            self.assertEqual(result["illustrative_later_assessment_hours"], 1200)
            self.assertAlmostEqual(result["illustrative_audit_hours"], 3800 / 12)
            self.assertAlmostEqual(result["months_with_sequential_assessment_and_audit"],
                                   3 + (hours + 1200 + 3800 / 12) * 12 / 3680)
        small = values["central"]["targets"]["5000"]
        self.assertAlmostEqual(small["expected_candidate_rows"], 20000 / 3)
        self.assertAlmostEqual(small["person_hours_by_role"]["adjudicator"], 2000 / 9)
        self.assertAlmostEqual(small["production_weeks"], 12.5)
        self.assertAlmostEqual(small["weekly_adjudication_hours_at_pooled_pace"], 160 / 9)

    def test_adjudication_is_part_of_pool_and_can_block_production(self):
        limited = self.case.forecast(planning.Team(adjudication_hours=5), 20000)
        self.assertEqual(limited["constraint"], "adjudication")
        self.assertAlmostEqual(limited["production_weeks"], 1600 / 9)
        self.assertAlmostEqual(limited["months_including_setup"], 3 + 12 * 1600 / (9 * 46))
        self.assertEqual(limited["person_hours"], self.case.forecast(self.team, 20000)["person_hours"])
        stopped = planning.Team(adjudication_hours=0)
        blocked = self.case.forecast(stopped, 20000)
        for key in ("production_weeks", "months_including_setup", "months_with_sequential_assessment_and_audit"):
            self.assertIsNone(blocked[key])
        self.assertEqual(stopped.schedule({"author": 40, "reviewer": 40, "adjudicator": 0})["production_weeks"], 1)
        staff = planning.Team(adjudication_hours=10)
        self.assertEqual(staff.schedule({"author": 35, "reviewer": 35, "adjudicator": 10})["constraint"], "team")

    def test_capacity_reduction_and_invalid_request(self):
        team = planning.Team(reserve_percent=20)
        self.assertEqual(team.weekly_hours, 64)
        self.assertEqual(team.reserved_annual_hours, 736)
        self.assertAlmostEqual(self.case.forecast(team, 20000)["months_including_setup"], 3 + 62.5 * 12 / 46)
        for change in ({"people": 2}, {"hours_per_week": 0}, {"hours_per_week": 169}, {"weeks_per_year": 53},
                       {"setup_months": -1}, {"reserve_percent": -1}, {"reserve_percent": 100},
                       {"adjudication_hours": -1}, {"adjudication_hours": 65, "reserve_percent": 20}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                planning.Team(**change)
        for targets in ([], [100, 100], [0], [-1]):
            with self.assertRaises(ValueError):
                planning.scenarios(team, targets)

    def test_no_acceptance_inference_from_review_or_missing_forecast(self):
        report = {"queued": 2, "paired": 1, "states": {"pending": 1, "propose": 1},
                  "person_hours": 1.5, "source_weighted_projection": None}
        pending = planning.measured(self.team, report)
        self.assertIsNone(pending["projected_full_pool"])
        self.assertEqual(pending["observed_person_hours"], 1.5)
        report.update(paired=2, states={"hold": 1, "propose": 1}, person_hours=2, source_weighted_projection={
            "pool_rows": 100, "recommended_rows": 60,
            "person_hours_by_role": {"author": 50, "reviewer": 40, "adjudicator": 10},
        })
        done = planning.measured(planning.Team(adjudication_hours=1), report)["projected_full_pool"]
        self.assertEqual(done["recommended_rows"], 60)
        self.assertEqual(done["production_weeks"], 10)
        self.assertEqual(done["person_hours"], 100)
        self.assertNotIn("accept", json.dumps(done))

    def test_separate_workloads_count_exits_and_type_changes_without_double_counting(self):
        changes = {2026: {"entered_selection": 3, "left_selection": 2, "retained_renamed": 1,
                          "retained_type_only": 6, "all_renamed": 400, "all_new_keys": 50}}
        holdouts = {"example": {"entering_top_since_previous": 60, "first_time_in_any_top_set": 20}}
        with patch.object(planning.history, "analyse", return_value={"changes_from_previous": changes}), \
                patch.object(planning.trends, "analyse", return_value={"holdouts": holdouts}):
            result = planning.maintenance(Path("unused"), planning.Team(reserve_percent=20))
        source = result["orphanet_selection_changes"]["2026"]
        self.assertEqual(source["checks"], 12)
        self.assertEqual(source["hours_at_minutes_per_check"], {"5": 1, "10": 2, "20": 4})
        gp = result["gp_rank_entrants"]["example"]
        self.assertEqual(gp["checks"], 60)
        self.assertEqual(gp["minutes_available_per_check_if_only_work"], 736)

    def test_plan_does_not_require_downloads_or_reviews(self):
        command = [sys.executable, "-m", "tools.pilot", "plan", "--target", "250", "--target", "500"]
        result = subprocess.run(command, text=True, capture_output=True, check=True)
        parsed = json.loads(result.stdout)
        self.assertEqual(set(parsed["scenarios"]["central"]["targets"]), {"250", "500"})
        self.assertFalse({"review", "maintenance"} & parsed.keys())
        for bad in (["--pool", "investigations"], ["--reserve-percent", "100"], ["--target", "250"]):
            error = subprocess.run(command + bad, text=True, capture_output=True)
            self.assertEqual(error.returncode, 2)
            self.assertEqual(error.stdout, "")
