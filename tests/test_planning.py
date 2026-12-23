# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Planning arithmetic uses assumptions. Completed reviews predict recommendations only."""

import argparse
import json
import subprocess
import sys
import unittest
from collections import Counter
from datetime import date
from itertools import combinations, product
from pathlib import Path
from statistics import pstdev
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import planning, review, sources, triage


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

    def test_sensitivity_against_exhaustive_random_sampling(self):
        # Enumerate every binary population and draw size two independently in both sources.
        def draws(total, positive):
            labels = [1] * positive + [0] * (total - positive)
            return [total * sum(v) / 2 for v in combinations(labels, 2)]

        worst = max(pstdev(100 * (a + b) / 9 for a, b in product(draws(5, x), draws(4, y)))
                    for x in range(6) for y in range(5))
        population = Counter(large=5, small=4)
        key = "hypothetical_max_standard_error_percentage_points"
        result = planning.sampling(population, Counter(large=2, small=2))
        self.assertAlmostEqual(result[key], worst)
        self.assertEqual(result["unsampled_rows"], 5)
        self.assertEqual(result["by_source"]["large"]["projected_rows_per_changed_recommendation"], 2.5)
        self.assertIsNone(planning.sampling(population, Counter(large=5))[key])
        self.assertEqual(planning.sampling(population, population)[key], 0)
        self.assertEqual(planning.sampling(Counter(one=1), Counter(one=1))[key], 0)
        for sample in (Counter(large=6), Counter(unknown=1), Counter(small=-1)):
            with self.assertRaises(ValueError):
                planning.sampling(population, sample)

    def test_source_constraints_count_rows_not_distinct_spellings(self):
        rows = [
            sources.Candidate("DOID", "1", "Alpha", True),
            sources.Candidate("RXNORM", "2", "ALPHA", None),
            sources.Candidate("NCIT", "C3", "Beta", True),
            sources.Candidate("OBI", "4", "Gamma", False),
        ]
        supply = planning.supply(rows, [3, 4, 5])
        self.assertEqual(supply["all"]["rows"], 4)
        self.assertEqual(supply["all"]["distinct_normalised_spellings"], 3)
        self.assertEqual(supply["same_key_and_wording_in_2019"]["rows"], 2)
        self.assertEqual(supply["without_us_english"]["rows"], 2)
        self.assertEqual(supply["without_rxnorm"]["rows"], 3)
        self.assertEqual(supply["cc0_only"]["rows"], 1)
        self.assertEqual(supply["all"]["targets"]["5"]["required_percent_of_rows"], 125)
        extra = "additional_rows_at_assumed_yield"
        self.assertEqual(supply["all"]["targets"]["3"][extra]["central"], 0)
        self.assertEqual(supply["all"]["targets"]["4"][extra]["central"], 2)
        self.assertEqual(supply["without_rxnorm"]["targets"]["3"][extra],
                         {"clear_evidence": 1, "central": 1, "specialist": 2})
        self.assertNotIn("Alpha", json.dumps(supply))
        empty = planning.supply(rows[1:], [3])["cc0_only"]["targets"]["3"]
        self.assertIsNone(empty["required_percent_of_rows"])
        self.assertEqual(empty[extra]["central"], 4)

    def test_medicine_sensitivity_filters_only_the_specified_source_types(self):
        rows = [sources.Candidate("RXNORM", kind, kind, None, kind=kind)
                for kind in ("IN", "PIN", "DF", "MIN", "SCD")]
        rows.append(sources.Candidate("NCIT", "1", "Example", True, kind="SCD"))
        supply = planning.supply(rows, [4])
        self.assertEqual(supply["without_rxnorm_scd"]["rows"], 5)
        self.assertEqual(supply["without_rxnorm_scd_min"]["rows"], 4)
        self.assertEqual(supply["without_rxnorm"]["rows"], 1)
        self.assertEqual(supply["same_key_and_wording_in_2019"]["rows"], 1)

    def test_history_adds_exact_endpoint_check_and_separate_monthly_costs(self):
        entry = planning.rxnorm_history.Entry("Example", "IN", "02", 1)
        series = {
            "2019-12-02": {"1": entry, "2": entry},
            "2025-12-01": {"1": entry},
            "2026-01-05": {"2": entry},
            "2026-12-07": {"1": entry, "3": entry},
        }
        rows = [
            sources.Candidate("RXNORM", "1", "Example", None, "003", "PIN"),
            sources.Candidate("RXNORM", "2", "EXAMPLE", None, "02", "IN"),
            sources.Candidate("RXNORM", "3", "Example", None, "04", "IN"),
            sources.Candidate("SYMP", "1", "Example", False),
        ]
        other = [sources.Candidate("OBI", "4", "Other", True)]
        args = argparse.Namespace(**vars(self.team), target=[3], queue=None, pool=None, supply=True,
                                  history=False, rxnorm_history=True)
        with (patch.object(planning.releases, "workspace", return_value=Path("unused")),
              patch.object(planning.rxnorm_history, "read_series", return_value=series) as loaded,
              patch.object(sources, "harvest", side_effect=[rows, other])):
            result = planning.run(args)
        loaded.assert_called_once()
        self.assertEqual(result["supply"]["same_key_and_wording_in_2019"]["rows"], 1)
        self.assertEqual(result["supply"]["same_key_and_wording_in_2019_including_rxnorm"]["rows"], 2)
        self.assertIsNone(rows[0].same_in_2019)
        costs = result["rxnorm_maintenance"]
        self.assertEqual(costs["december_to_december"]["2026-12-07"]["checks"], 1)
        self.assertEqual(costs["monthly_checks_in_2026"]["checks"], 5)
        self.assertEqual(costs["monthly_checks_in_2026"]["hours_at_minutes_per_check"]["10"], 5 / 6)
        self.assertNotIn("maintenance", result)

    def test_verify_queue_before_reporting_sensitivity_and_read_each_pool_once(self):
        initial = [sources.Candidate("DOID", "1", "Test", True), sources.Candidate("SYMP", "2", "Other", True)]
        other = [sources.Candidate("OBI", "3", "More", False)]
        args = argparse.Namespace(**vars(self.team), target=[3], queue="review", pool=None, supply=True, history=False,
                                  rxnorm_history=False)
        with TemporaryDirectory() as tmp, patch.object(planning.releases, "workspace", return_value=Path(tmp)), \
                patch.object(sources, "harvest", side_effect=[initial, other]) as harvest:
            folder = triage.write_queue(Path(tmp), "review", date(2026, 12, 7), initial[:1], triage.Index(initial))
            review.prepare(folder, initial[:1])
            plan = planning.run(args)
            self.assertEqual(harvest.call_count, 2)
            self.assertEqual(plan["supply"]["all"]["rows"], 3)
            self.assertEqual(plan["review"]["sampling"]["unsampled_rows"], 1)
            self.assertIsNone(plan["review"]["sampling"]["hypothetical_max_standard_error_percentage_points"])
            self.assertIsNone(plan["review"]["projected_full_pool"])
            (folder / "candidates.jsonl").write_text("")
            args.supply = False
            harvest.side_effect = [initial]
            with self.assertRaisesRegex(ValueError, "stale"):
                planning.run(args)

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
        self.assertFalse({"review", "maintenance", "supply"} & parsed.keys())
        for bad in (["--pool", "investigations"], ["--reserve-percent", "100"], ["--target", "250"]):
            error = subprocess.run(command + bad, text=True, capture_output=True)
            self.assertEqual(error.returncode, 2)
            self.assertEqual(error.stdout, "")
