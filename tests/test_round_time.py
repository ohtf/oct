# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1 and R12: the original panel waits for every return and independent audit."""

import json
import subprocess
import sys
import unittest
from dataclasses import asdict, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tests.commission_fixtures import Commission
from tests.draft_fixtures import Drafts
from tools.pilot import check_time, releases, round_time as budget


class JointRound(unittest.TestCase):
    def test_first_30_with_six_writers(self):
        plan = budget.forecast(30, 27, 1, 6, 3, setup_months=0)
        self.assertEqual(plan["slots_per_commission_by_brief"], [[30]])
        self.assertEqual((plan["packets"], plan["batches"], plan["max_slots_per_writer"]), (6, 1, 5))
        self.assertEqual(plan["people_by_team"], {
            "commissioner": 1, "auditor": 1, "custodian": 1, "writers": 6, "panel": 3, "adoption": 0,
        })
        self.assertEqual((plan["people_reserved"], plan["weekly_hours_upper_bound"]), (12, 60))
        minutes = {
            "boundaries": 30, "lead_disclosures": 30, "writer_disclosures": 60, "briefs": 60,
            "packets": 30, "commissioner_approval": 10, "auditor_approval": 10, "custodian_approval": 10,
            "handovers": 90, "writing": 360, "returns": 60, "access_reviews": 120,
            "closing_audits": 60, "joint_register": 15, "panel_reviews": 162, "panel_disputes": 54,
        }
        self.assertEqual(plan["person_hours_by_stage"], {k: v / 60 for k, v in minutes.items()})
        # Only the disclosures, writing, returns and panel stages use more than one person.
        busiest = minutes | {"lead_disclosures": 10, "writer_disclosures": 10, "writing": 60, "returns": 10,
                             "panel_reviews": 54, "panel_disputes": 18}
        self.assertEqual(plan["weeks_by_stage"], {k: v / 600 for k, v in busiest.items()})
        self.assertEqual(plan["commission_person_hours"], 9.75)
        self.assertEqual(plan["person_hours"], 19.35)
        self.assertEqual(plan["weeks_before_panel"], 525 / 600)
        self.assertEqual(plan["original_weeks"], 597 / 600)
        self.assertEqual(plan["adoption_weeks"], 0)
        self.assertEqual(plan["production_weeks"], plan["original_weeks"])
        self.assertAlmostEqual(plan["months_including_setup"], 597 * 12 / 600 / 46)

    def test_withdrawals_retain_their_administration_and_writing(self):
        original = budget.forecast(7, 7, 3, 5, 3)
        withdrawn = budget.forecast(7, 0, 3, 5, 3)
        self.assertEqual(withdrawn["slots_per_commission_by_brief"], [[3], [2], [2]])
        self.assertEqual((withdrawn["max_slots_per_writer"], withdrawn["max_packets_per_writer"]), (2, 2))
        self.assertEqual(withdrawn["packets"], 7)
        self.assertEqual(original["weeks_before_panel"], withdrawn["production_weeks"])
        self.assertEqual(withdrawn["weeks_by_stage"]["writer_disclosures"], 20 / 600)
        self.assertEqual(withdrawn["weeks_by_stage"]["writing"], 24 / 600)
        self.assertEqual(withdrawn["weeks_by_stage"]["returns"], 20 / 600)
        self.assertEqual(withdrawn["person_hours_by_stage"]["writing"], 1.4)
        self.assertEqual(original["commission_person_hours"], withdrawn["commission_person_hours"])
        self.assertAlmostEqual(original["person_hours"] - withdrawn["person_hours"], 56 / 60)

    def test_whole_reviews_use_two_different_people_before_a_third(self):
        for n in (1, 2, 3, 4, 5, 8, 11, 12, 250):
            for people in range(3, 8):
                plan = budget.forecast(n, n, 1, 2 if n > 1 else 1, people, adoption_rows=n,
                                       adoption_people=people, scenario="specialist", hours_per_week=15)
                for kind, first in [("panel", 6), ("adoption", 8)]:
                    review = [0] * people
                    arbitration = [0] * people
                    for i in range(n):
                        review[i % people] += first
                        review[(i + 1) % people] += 6
                        arbitration[(i + 2) % people] += 6
                    for step, loads in (("reviews", review), ("disputes", arbitration)):
                        key = kind + "_" + step
                        self.assertEqual(plan["person_hours_by_stage"][key], sum(loads) / 60)
                        self.assertEqual(plan["weeks_by_stage"][key], max(loads) / 900)

    def test_larger_round_sizes_fit_the_actual_review_forms(self):
        for slots, n, writers, rooms, batches, packets in (
            (7408, 6667, 2, 30, 30, 60), (7408, 6667, 5, 12, 24, 60),
            (29630, 26667, 5, 48, 96, 240), (29630, 26667, 4, 60, 60, 240),
            (29630, 26667, 8, 30, 60, 240),
        ):
            plan = budget.forecast(slots, n, 6, writers, 3)
            self.assertEqual((plan["commissions"], plan["batches"], plan["packets"]), (rooms, batches, packets))
            work = check_time.Originals(plan["slots"], plan["submissions"], plan["batches"], plan["briefs"], 0)
            self.assertEqual(work, check_time.Originals(slots, n, batches, 6, 0))
            self.assertEqual(plan["max_slots_per_writer"], (slots + writers - 1) // writers)
            self.assertEqual(plan["person_hours_by_stage"]["commissioner_approval"], rooms / 6)
            self.assertEqual(plan["person_hours_by_stage"]["closing_audits"], (30 * rooms + slots) / 60)
            layout = plan["slots_per_commission_by_brief"]
            self.assertEqual([sum(b) for b in layout], [slots // 6 + (i < slots % 6) for i in range(6)])
            self.assertTrue(all(0 < size <= min(1000, writers * 125) for brief in layout for size in brief))
            self.assertEqual(sum(1 + (size > 500) for brief in layout for size in brief), batches)

    def test_use_more_commissions_when_needed_to_keep_all_neighbours_in_scope(self):
        # 40,000 slots fit 64 full commissions of 625, but those need 128 batches.
        # Each of 100 batches can house 500 when alone or 125 extra as a second batch.
        # 73 rooms can hold at most 39,875 slots. 74 need 24 second batches.
        plan = budget.forecast(40000, 40000, 1, 5, 3)
        self.assertEqual((plan["commissions"], plan["batches"]), (74, 98))
        self.assertEqual(sorted(plan["slots_per_commission_by_brief"][0]), [500] * 50 + [625] * 24)
        # A second brief can take up the rest of the shared capacity.
        split = budget.forecast(40001, 39800, 2, 5, 3)
        self.assertEqual((split["commissions"], split["batches"]), (74, 99))
        self.assertEqual(list(map(sum, split["slots_per_commission_by_brief"])), [20001, 20000])
        for n, briefs, writers, rooms in ((12500, 1, 1, 100), (50000, 1, 5, 100), (50000, 1, 8, 50),
                                          (1000, 1, 1000, 1), (100, 100, 100, 100)):
            case = budget.forecast(n, n, briefs, writers, 3)
            self.assertEqual(case["commissions"], rooms)
        for slots, briefs, writers in ((12501, 1, 1), (50000, 6, 8), (29630, 6, 2), (50001, 1, 8)):
            with self.assertRaises(ValueError):
                budget.forecast(slots, slots, briefs, writers, 3)

    def test_maximum_commission_and_round_with_many_writers(self):
        # With 99 batches the best plan would need more commissions.
        crowded = budget.forecast(49000, 45000, 1, 6, 3)
        self.assertEqual((crowded["commissions"], crowded["batches"]), (96, 100))
        case = budget.forecast(50000, 45000, 1, 10, 3)
        self.assertEqual(case["slots_per_commission_by_brief"], [[1000] * 50])

    def test_compare_plan_to_two_disposable_signed_commissions(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        drafts = Drafts(root)
        plan = budget.forecast(251, 2, 1, 2, 3)
        args, packets = [], []
        for i, size in enumerate(plan["slots_per_commission_by_brief"][0]):
            name = "batch" + str(i)
            room = Commission(drafts, "room" + str(i), (name,), slots=size)
            room.deliver()
            room.returns()
            room.close()
            packets.extend(room.packets())
            args.extend(("--room", *room.ref, "--batch", name))
        joint = room.stage("ready", *args)
        for key in ("commissions", "batches", "slots"):
            self.assertEqual(plan[key], joint[key])
        self.assertEqual(joint["submitted"], plan["submissions"])
        self.assertEqual(len(packets), plan["packets"])
        self.assertEqual(plan["commissions"], 2)
        self.assertEqual(plan["max_slots_per_writer"], 126)

    def test_parallel_work_separate_people_and_one_setup(self):
        for rows in (1, 20000, 100000):
            plan = budget.forecast(7408, 6667, 6, 2, 3, adoption_rows=rows, adoption_people=3,
                                   setup_months=5, weeks_per_year=40)
            self.assertEqual(plan["people_reserved"], 11)
            self.assertEqual(plan["weekly_hours_upper_bound"], 60)
            self.assertEqual(plan["adoption_rows"], rows)
            self.assertAlmostEqual(plan["person_hours"], 2620.25 + rows * 9 / 60)
            self.assertAlmostEqual(plan["weeks_before_panel"], 97.05166666666666)
            self.assertAlmostEqual(plan["original_weeks"], 126.68666666666667)
            self.assertEqual(plan["production_weeks"], max(plan["original_weeks"], plan["adoption_weeks"]))
            self.assertAlmostEqual(plan["months_including_setup"], 5 + plan["production_weeks"] * 12 / 40)

    def test_only_commissioning_overhead_scales(self):
        base = budget.forecast(30, 27, 1, 6, 3)
        for percent in (1, 50, 200, 1000):
            plan = budget.forecast(30, 27, 1, 6, 3, administration_percent=percent)
            self.assertAlmostEqual(plan["person_hours"], 9.6 + 9.75 * percent / 100)
            self.assertAlmostEqual(plan["weeks_before_panel"], (60 + 465 * percent / 100) / 600)
            self.assertEqual(plan["weeks_by_stage"]["panel_reviews"], base["weeks_by_stage"]["panel_reviews"])
        slow = budget.forecast(30, 27, 1, 6, 3, minutes_per_slot=24)
        self.assertAlmostEqual(slow["person_hours"] - base["person_hours"], 6)
        self.assertAlmostEqual(slow["production_weeks"] - base["production_weeks"], 0.1)
        for field in asdict(budget.Administration()):
            for invalid in (0, 1441):
                with self.assertRaises(ValueError):
                    replace(budget.Administration(), **{field: invalid})

    def test_cli_matches_pure_calculation_and_rejects_missing_stages(self):
        command = [sys.executable, "-B", "-m", "tools.pilot", "plan-round", "--slots", "30", "--submissions", "27",
                   "--writers", "6", "--audit-per-slot-minutes", "3", "--administration-percent", "50"]
        with patch.object(releases, "workspace", side_effect=AssertionError("no private data in the forecast")):
            expected = budget.forecast(30, 27, 1, 6, 3, administration=budget.Administration(audit_per_slot=3),
                                       administration_percent=50)
        self.assertEqual(json.loads(subprocess.check_output(command)), expected)
        self.assertEqual(expected["commission_person_hours"], 5.375)
        for extra in (["--adoption-rows", "20"], ["--submissions", "31"]):
            run = subprocess.run(command + extra, capture_output=True)
            self.assertEqual(run.returncode, 2)
            self.assertFalse(run.stdout)
            self.assertNotIn(b"Traceback", run.stderr)

    def test_reject_invalid_workloads_before_allocating_slots(self):
        for bad in (dict(slots=0), dict(submissions=-1), dict(briefs=0), dict(briefs=31), dict(writers=0),
                    dict(writers=31), dict(writers=1001, slots=1001), dict(panel_people=2), dict(panel_people=10001),
                    dict(minutes_per_slot=0), dict(minutes_per_slot=1441), dict(scenario="other"),
                    dict(weeks_per_year=0), dict(weeks_per_year=53), dict(hours_per_week=0), dict(hours_per_week=169),
                    dict(setup_months=-1), dict(setup_months=121), dict(administration_percent=0),
                    dict(administration_percent=1001), dict(adoption_people=3), dict(adoption_rows=1, adoption_people=2),
                    dict(adoption_rows=1, adoption_people=1001), dict(adoption_rows=10**9 + 1, adoption_people=3)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                budget.forecast(**(dict(slots=30, submissions=27, briefs=1, writers=6, panel_people=3) | bad))
