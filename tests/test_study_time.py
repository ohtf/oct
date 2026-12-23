# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H3: keep projected effort separate from study results, staffing and safety."""

import argparse
import json
import subprocess
import sys
import unittest
from dataclasses import asdict, replace
from itertools import product
from unittest.mock import patch

from tools.pilot import outcomes, study, study_time as budget


class StudyTimeTests(unittest.TestCase):
    def forecast(self, paired=True, blocks=1, rates=None, **staff):
        return budget.forecast(paired, blocks, budget.Staff(**staff), rates or budget.Rates())

    def test_two_systems_share_prompts_and_rubrics_only(self):
        single = self.forecast(False)
        pair = self.forecast()
        for report, arms in ((single, 1), (pair, 2)):
            self.assertEqual((report["settings"], report["blocks"], report["tasks"]), (6, 1, 120))
            self.assertEqual((report["answerable"], report["controls"], report["attempts"]), (96, 24, 120 * arms))
            self.assertEqual(report["expected_jobs_by_role"], {
                "author": 120, "rubric_a": 120, "rubric_b": 120, "rubric_adjudicator": 24,
                "operators": 120 * arms, "expert": 96 * arms, "assessor-a": 120 * arms,
                "assessor-b": 120 * arms, "adjudicator": 24 * arms,
            })
            self.assertEqual(report["person_hours_by_role"], {
                "author": 30, "rubric_a": 10, "rubric_b": 10, "rubric_adjudicator": 4, "operators": 3 * arms,
                "expert": 8 * arms, "assessor-a": 6 * arms, "assessor-b": 6 * arms, "adjudicator": 4 * arms,
            })
            self.assertEqual(report["people_reserved"], 16 + 4 * arms)
            self.assertEqual(report["person_hours"], 54 + 27 * arms)
        self.assertEqual(pair["weeks_by_stage"], {
            "writing": 1.5, "rubrics": 0.5, "rubric_disputes": 0.2, "timed_selection": 0.075,
            "assessment_and_search": 0.5, "grading_disputes": 0.2,
        })
        self.assertEqual(pair["staged_weeks"], 2.975)
        self.assertEqual(pair["staged_weeks_after_preparation"], 0.775)
        self.assertEqual(pair["staged_weeks_if_disputes_concentrated"], 3.175)
        self.assertEqual(pair["pooled_weeks_at_total_cap"], 1.35)
        self.assertEqual(single["weeks_by_stage"]["assessment_and_search"], 0.4)
        self.assertEqual(single["staged_weeks_if_disputes_concentrated"], single["staged_weeks"])

    def test_reconcile_with_every_packet_of_a_synthetic_pilot(self):
        # Force every task and attempt to need arbitration. Compare the planning
        # counts with the people and seconds charged by the real scoring logic.
        for paired, panels in product((True, False), (1, 2, 3, 6)):
            rates = budget.Rates(11, 4, 100, 75, 9, 2, 100, 3)
            plan = self.forecast(paired, rates=rates, panels=panels)
            tasks = {str(i): dict(t, task=str(i), rare="yes", high_risk="yes", nation="Wales",
                                  site="site", family="family", rubric_dispute="yes")
                     for i, t in enumerate(study.slots())}
            panel = {k: str(study.SETTINGS.index(t["setting"]) % panels) for k, t in tasks.items()}
            for k, row in tasks.items():
                for role, seconds in zip(outcomes.PREPARATION, (660, 240, 240, 180), strict=True):
                    row[role] = role + panel[k]
                    row[role + "_seconds"] = str(seconds)
            allocation = study.allocation("seed", paired, tasks)
            answers = {row["attempt"]: dict(row, seconds="75", action="abstained")
                       for packet in allocation.values() for row in packet}
            work = study.packets("grade", answers, tasks, paired)
            work.update(study.packets("settle", answers, tasks, paired, disputes=set(answers)))
            votes = {}
            for name, packet in work.items():
                for key in packet.attempts.values():
                    response = {"person": name + panel[answers[key]["task"]]}
                    if packet.role == "expert":
                        response.update(search="uncertain", seconds="540")
                    else:
                        response.update(judgement="abstained", severity="minor" if packet.role == "assessor-b" else "none",
                                        seconds="180" if packet.role == "adjudicator" else "120", unblinded="no")
                    votes.setdefault(packet.role, {})[key] = response
            report = outcomes.summary(study.SETTINGS, tasks, answers, votes, paired)
            self.assertEqual(report["people_by_role"], plan["people_by_role"])
            self.assertEqual({k: v / 3600 for k, v in report["person_seconds"].items()}, plan["person_hours_by_role"])
            self.assertEqual(plan["staged_weeks_if_disputes_concentrated"], plan["staged_weeks"])

    def test_more_operators_share_work_without_changing_other_roles(self):
        base = self.forecast(blocks=50, panels=6)
        self.assertEqual((base["tasks"], base["answerable"], base["controls"]), (6000, 4800, 1200))
        self.assertEqual(base["person_hours"], 5400)
        self.assertEqual(base["people_reserved"], 84)
        self.assertEqual(base["staged_weeks"], 67.5)
        self.assertEqual(base["staged_weeks_after_preparation"], 33.75)
        self.assertAlmostEqual(base["staged_months"], 67.5 * 12 / 46)
        self.assertAlmostEqual(base["staged_weeks_if_disputes_concentrated"], 230 / 3)
        many = self.forecast(blocks=50, panels=6, operator_pairs=10, total_hours_per_week=5000,
                             hours_per_week=10, weeks_per_year=40)
        self.assertEqual(many["people_reserved"], 192)
        self.assertEqual(many["people_by_role"]["operators"], 120)
        self.assertEqual(many["person_hours_by_role"], base["person_hours_by_role"])
        self.assertEqual(many["weeks_by_stage"]["timed_selection"], 0.25)
        self.assertAlmostEqual(many["staged_months"], many["staged_weeks"] * 0.3)
        self.assertEqual(many["weeks_by_stage"]["assessment_and_search"], 400 / 60)

    def test_arbitration_uses_separate_rates_and_keeps_contingency(self):
        rates = budget.Rates(rubric_dispute_percent=0, grading_dispute_percent=1)
        report = self.forecast(panels=3, rates=rates)
        self.assertEqual(report["people_reserved"], 48)
        self.assertEqual(report["expected_jobs_by_role"]["adjudicator"], 2.4)
        self.assertEqual(report["person_hours_by_role"]["rubric_adjudicator"], 0)
        self.assertEqual(report["person_hours_by_role"]["adjudicator"], 0.4)
        self.assertEqual(report["weeks_by_stage"]["rubric_disputes"], 0)
        self.assertAlmostEqual(report["staged_weeks_if_disputes_concentrated"] - report["staged_weeks"], 0.015)
        reverse = self.forecast(panels=3, rates=replace(rates, rubric_dispute_percent=1, grading_dispute_percent=0))
        self.assertEqual(reverse["person_hours_by_role"]["rubric_adjudicator"], 0.2)
        self.assertEqual(reverse["person_hours_by_role"]["adjudicator"], 0)
        self.assertAlmostEqual(reverse["staged_weeks_if_disputes_concentrated"] - reverse["staged_weeks"], 1 / 150)

    def test_capacity_applies_to_each_stage_and_each_person(self):
        for paired, p, cap in product((True, False), (1, 2, 3, 6), (1, 9, 20, 79, 81, 2500)):
            r = self.forecast(paired, panels=p, total_hours_per_week=cap)
            self.assertGreaterEqual(r["staged_weeks_if_disputes_concentrated"], r["staged_weeks"])
            self.assertGreaterEqual(r["staged_weeks"], r["pooled_weeks_at_total_cap"])
            self.assertAlmostEqual(sum(r["weeks_by_stage"].values()), r["staged_weeks"])
            if cap <= 20:
                self.assertEqual(r["staged_weeks"], r["person_hours"] / cap)
            for name, roles in budget.STAGES.items():
                duration = r["weeks_by_stage"][name]
                for k in roles:
                    self.assertGreaterEqual(duration * r["people_by_role"][k] * 20 + 1e-9, r["person_hours_by_role"][k])
                self.assertGreaterEqual(cap * duration + 1e-9, sum(r["person_hours_by_role"][k] for k in roles))

    def test_cli_defaults_overrides_and_bounds(self):
        parser = argparse.ArgumentParser()
        commands = parser.add_subparsers()
        budget.register(commands)
        self.assertIn("--panels", commands.choices["plan-study"].format_help())
        with patch.object(study.releases, "workspace", side_effect=AssertionError("access to private information")):
            self.assertEqual(budget.run(parser.parse_args(["plan-study"])), self.forecast(False))
            staff = budget.Staff(3, 2, 7, 60, 44)
            rates = budget.Rates(8, 4, 29, 55, 10, 6, 14, 12)
            args = ["plan-study", "--paired", "--blocks", "2"]
            for k, v in (asdict(staff) | asdict(rates)).items():
                args.extend(["--" + k.replace("_", "-"), str(v)])
            self.assertEqual(json.loads(json.dumps(budget.run(parser.parse_args(args)))),
                             budget.forecast(True, 2, staff, rates))
        for k in asdict(rates):
            bad = (-1, 101) if k.endswith("_percent") else (0, 91 if k == "attempt_seconds" else 1441)
            for n in bad:
                with self.subTest(field=k, n=n), self.assertRaises(ValueError):
                    replace(rates, **{k: n})
        for k, n in [("panels", 0), ("panels", 4), ("operator_pairs", 0), ("operator_pairs", 2),
                     ("hours_per_week", 0), ("hours_per_week", 169), ("weeks_per_year", 0),
                     ("weeks_per_year", 53), ("total_hours_per_week", 0), ("blocks", 0), ("blocks", 100001)]:
            with self.subTest(field=k, n=n), self.assertRaises(ValueError):
                self.forecast(**{k: n})

    def test_full_time_limit_and_zero_disputes_are_valid_cli_inputs(self):
        args = [sys.executable, "-m", "tools.pilot", "plan-study", "--attempt-seconds", "90",
                "--grading-dispute-percent", "0", "--rubric-dispute-percent", "0"]
        result = subprocess.run(args, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["person_hours"], 73)
        for extra in (["--blocks", "1", "--operator-pairs", "2"], ["--panels", "4"]):
            result = subprocess.run(args + extra, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
