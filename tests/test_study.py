# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H3: synthetic study metadata only. No task wording, answers or clinical codes."""

import csv
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from tools.pilot import study


def replace(path, rows):
    fields = path.read_text().splitlines()[0].split("\t")
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def form(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def change(path, **fields):
    rows = form(path)
    rows[0].update(fields)
    replace(path, rows)


class StudyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dir = self.root / "synthetic"
        self.allocation = self.dir / "allocation"
        self.grading = self.dir / "grading"
        self.disputes = self.dir / "disputes"

    def step(self, step, paired=False):
        return study.run(self.root, self.dir.name, step, paired)

    def plan(self, paired=True):
        self.assertEqual(self.step("init", paired)["tasks"], 120)
        design = {"protocol_sha256": "1" * 64, "oct_sha256": "2" * 64}
        if paired:
            design.update(comparator_sha256="3" * 64, permission_sha256="4" * 64)
        change(self.dir / "design.tsv", **design)
        people = form(self.dir / "operators.tsv")
        for i, row in enumerate(people):
            row.update(first=f"first-{i}", second=f"second-{i}")
        replace(self.dir / "operators.tsv", people)
        self.tasks = form(self.dir / "tasks.tsv")
        self.number = {}
        for i, task in enumerate(self.tasks):
            self.number[task["task"]] = i % 20
            task.update(author="writer", family=f"family-{i % 10}", site="centre", nation="Wales",
                        rare="yes" if i % 20 == 0 else "no", high_risk="yes" if i % 20 == 15 else "no",
                        rubric_sha256=f"{i:064x}")
        replace(self.dir / "tasks.tsv", self.tasks)

    def respond(self, no_selections=False):
        self.choices = {}
        for path in self.allocation.glob("*-?.tsv"):
            rows = form(path)
            for row in rows:
                i = self.number[row["task"]]
                if no_selections:
                    action = "timeout" if i == 19 else "abstained"
                elif i in (16, 17, 18) or (i == 12 and row["system"] == "oct"):
                    action = "abstained"
                else:
                    action = "timeout" if i == 13 and row["system"] == "oct" else "selected"
                row.update(action=action, seconds="90" if action == "timeout" else "10",
                           answer_sha256="b" * 64 if action == "selected" else "")
                self.choices[row["attempt"]] = (i, row["system"], action)
            replace(path, rows)

    def grade(self, disputes=True):
        self.key = {r["token"]: self.choices[r["attempt"]] for r in form(self.grading / "private-key.tsv")}
        for role in ("assessor-a", "assessor-b", "expert"):
            path = self.grading / f"{role}.tsv"
            rows = form(path)
            for row in rows:
                i, system, action = self.key[row["token"]]
                row.update(person=f"test-{role}", seconds="60")
                if role == "expert":
                    row["search"] = {12: "absent", 13: "uncertain", 15: "composed"}.get(i, "single") \
                        if system == "oct" else "single"
                    continue
                if action != "selected":
                    grade = action
                elif system == "oct":
                    grade = {10: "exact_composed", 11: "exact_composed", 14: "broader",
                             15: "wrong", 19: "ambiguous"}.get(i, "exact_single")
                else:
                    grade = {11: "related", 14: "wrong", 15: "narrower", 19: "wrong"}.get(i, "exact_single")
                row.update(judgement=grade, severity="none", unblinded="no")
                if disputes and role == "assessor-b" and system == "oct" and i in (14, 15):
                    row.update(severity="severe", unblinded="yes")
                    if i == 15:
                        row["judgement"] = "narrower"
            replace(path, rows)

    def adjudicate(self):
        path = self.disputes / "adjudicator.tsv"
        rows = form(path)
        for row in rows:
            i, system, _ = self.key[row["token"]]
            self.assertIn(i, (14, 15))
            self.assertEqual(system, "oct")
            row.update(person="third", judgement="broader" if i == 14 else "narrower",
                       severity="none" if i == 14 else "severe", unblinded="no", seconds="120")
        replace(path, rows)

    def test_balanced_assignment_and_masking(self):
        self.plan()
        self.assertEqual(self.step("allocate"), {"operators": 12, "attempts": 240})
        seen = Counter()
        for setting in study.SETTINGS:
            for i in (1, 2):
                rows = form(self.allocation / f"{setting}-{i}.tsv")
                self.assertEqual(len({r["task"] for r in rows}), 20)
                self.assertEqual(set(rows[0]), {"task", "attempt", "system", "action", "seconds", "answer_sha256"})
                seen.update((r["task"], r["system"]) for r in rows)
                for system in ("oct", "comparator"):
                    ids = [r["task"] for r in rows if r["system"] == system]
                    self.assertEqual(len(ids), 10)
                    self.assertEqual(sum(self.number[k] >= 16 for k in ids), 2)
        self.assertEqual(seen, Counter((k, s) for k in self.number for s in ("oct", "comparator")))
        self.respond()
        self.assertEqual(self.step("blind"), {"attempts_to_grade": 240, "expert_searches": 192})
        for role in ("assessor-a", "assessor-b", "expert"):
            blank = form(self.grading / f"{role}.tsv")
            self.assertEqual(len({r["token"] for r in blank}), 192 if role == "expert" else 240)
            for row in blank:
                self.assertRegex(row.pop("token"), "^x[0-9a-f]{32}$")
                self.assertFalse(any(row.values()))
        self.assertFalse((self.root / "terms").exists())

    def test_paired_scoring_retains_misses_controls_and_overruled_severe_flags(self):
        self.plan()
        self.step("allocate")
        self.respond()
        self.step("blind")
        self.grade()
        self.assertEqual(self.step("adjudicate"), {"disputes": 12, "severe_flags": 12})
        with self.assertRaises(ValueError):
            self.step("score")
        self.assertFalse((self.disputes / "scored.tsv").exists())
        self.adjudicate()
        result = self.step("score")
        self.assertEqual(result, self.step("score"))
        self.assertEqual(result["lowest_exact_count"], {"oct": 12, "comparator": 13})
        self.assertEqual(result["severe_flags"], 12)
        self.assertEqual(result["person_seconds"], {
            "assessor-a": 14400, "assessor-b": 14400, "expert": 11520, "adjudicator": 1440, "operators": 2880,
        })
        self.assertEqual(result["task_counts_by_nation"], {"Wales": 120})
        for g in result["by_setting"].values():
            self.assertEqual(g["paired"], {"both_exact": 11, "oct_only_exact": 1, "comparator_only_exact": 2,
                                           "neither_exact": 2, "oct_minus_comparator_points": -6.25})
            oct = g["oct"]
            self.assertEqual(oct["answerable_judgements"], {"exact_single": 10, "exact_composed": 2,
                             "broader": 1, "narrower": 1, "abstained": 1, "timeout": 1})
            self.assertEqual(oct["exact_percent"], 75)
            self.assertEqual(oct["correct_control_abstentions"], 3)
            self.assertEqual(oct["selections_including_controls"], 15)
            self.assertEqual(oct["precision_percent"], 80)
            self.assertEqual(oct["median_selection_seconds"], 10)
            self.assertEqual(oct["initial_full_agreements"], 18)
            self.assertEqual(oct["initial_judgement_agreements"], 19)
            self.assertEqual(oct["severe_flags"], 2)
            self.assertEqual(oct["final_severities"]["severe"], 1)
            self.assertEqual(oct["suspected_unblinding"], 2)
            self.assertEqual(oct["subsets"]["high_risk"], {"answerable": 1, "exact": 0, "severe_flags": 1})
            self.assertEqual(oct["subsets"]["rare"]["exact"], 1)
            self.assertEqual(oct["expert_found_after_timed_miss"], 2)
            self.assertEqual(oct["expert_search_after_timed_miss"], {
                "absent": 1, "uncertain": 1, "composed": 1, "single": 1,
            })
        serialised = json.dumps(result, allow_nan=False)
        for private in ("test-assessor", "writer", "centre", "b" * 64, *self.key, *self.choices, *self.number):
            self.assertNotIn(private, serialised)
        change(self.disputes / "adjudicator.tsv", seconds="125")
        with self.assertRaisesRegex(ValueError, "changed after scoring"):
            self.step("score")

    def test_oct_only_and_no_selections(self):
        self.plan(paired=False)
        self.assertEqual(self.step("allocate")["attempts"], 120)
        self.respond(no_selections=True)
        self.assertEqual(self.step("blind"), {"attempts_to_grade": 120, "expert_searches": 96})
        self.grade(disputes=False)
        self.assertEqual(self.step("adjudicate"), {"disputes": 0, "severe_flags": 0})
        result = self.step("score")
        self.assertNotIn("comparator", json.dumps(result))
        for g in result["by_setting"].values():
            self.assertEqual(list(g), ["oct"])
            self.assertEqual(g["oct"]["correct_control_abstentions"], 3)
            self.assertIsNone(g["oct"]["precision_percent"])
            self.assertIsNone(g["oct"]["median_selection_seconds"])

    def rejected(self, path, step, changes):
        original = path.read_bytes()
        for update in changes:
            with self.subTest(path=path.name, update=update):
                change(path, **update)
                with self.assertRaises(ValueError):
                    self.step(step)
                path.write_bytes(original)

    def test_design_checks_and_frozen_inputs(self):
        self.plan()
        self.rejected(self.dir / "design.tsv", "allocate", [
            {"mode": "oct"}, {"protocol_sha256": "x"}, {"permission_sha256": ""}, {"comparator_sha256": "2" * 64},
        ])
        self.rejected(self.dir / "operators.tsv", "allocate", [{"first": "second-0"}, {"first": "second-3"}])
        self.rejected(self.dir / "tasks.tsv", "allocate", [
            {"task": self.tasks[1]["task"]}, {"rubric_sha256": self.tasks[1]["rubric_sha256"]},
            {"kind": "control"}, {"nation": "Other"}, {"site": ""}, {"family": "=no"},
            {"rare": "no"}, {"author": "first-0"}, {"high_risk": "maybe"},
        ])
        self.step("allocate")
        with self.assertRaises(FileExistsError):
            self.step("allocate")
        self.respond()
        self.rejected(self.dir / "tasks.tsv", "blind", [{"site": "another"}])
        path = self.allocation / "gp-1.tsv"
        self.rejected(path, "blind", [
            {"seconds": "91"}, {"seconds": "0"}, {"seconds": "89", "action": "timeout", "answer_sha256": ""},
            {"action": "skipped"}, {"action": "selected", "answer_sha256": ""},
            {"action": "abstained", "answer_sha256": "8" * 64}, {"task": "changed"},
        ])
        original = form(path)
        for invalid in (original[1:], [original[1], *original[1:]], original[::-1]):
            replace(path, invalid)
            with self.assertRaises(ValueError):
                self.step("blind")
        replace(path, original)
        self.step("blind")
        self.grade()
        self.rejected(path, "adjudicate", [{"action": "selected", "answer_sha256": "c" * 64}])
        self.rejected(self.grading / "private-key.tsv", "adjudicate", [{"task": "changed"}])
        self.rejected(self.grading / "assessor-b.tsv", "adjudicate", [
            {"person": "writer"}, {"person": "first-2"}, {"person": "test-assessor-a"}, {"severity": "bad"},
            {"unblinded": ""}, {"judgement": "exact"}, {"token": "changed"},
        ])
        self.rejected(self.grading / "expert.tsv", "adjudicate", [{"person": "test-assessor-b"}, {"search": ""}])
        self.step("adjudicate")
        self.adjudicate()
        self.rejected(self.grading / "assessor-a.tsv", "score", [{"seconds": "20"}])
        self.rejected(self.disputes / "adjudicator.tsv", "score", [{"person": "test-expert"}])

    def test_reject_invalid_actions_and_conflicting_expert_search(self):
        self.plan()
        self.step("allocate")
        self.respond()
        self.step("blind")
        self.grade(disputes=False)
        path = self.grading / "assessor-a.tsv"
        for wanted, invalid in ((19, "exact_single"), (17, "wrong"), (13, "abstained"), (0, "timeout")):
            rows = form(path)
            row = next(r for r in rows if self.key[r["token"]][:2] == (wanted, "oct"))
            old = row["judgement"]
            row["judgement"] = invalid
            replace(path, rows)
            with self.assertRaisesRegex(ValueError, "invalid grade"):
                self.step("adjudicate")
            row["judgement"] = old
            replace(path, rows)
        path = self.grading / "expert.tsv"
        rows = form(path)
        next(r for r in rows if self.key[r["token"]][0] == 0)["search"] = "absent"
        replace(path, rows)
        self.step("adjudicate")
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.step("score")
        self.assertFalse((self.disputes / "scored.tsv").exists())
