# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1/R12: keep additional effort, throughput assumptions and approval separate."""

import argparse
import hashlib
import json
import subprocess
import sys
import unittest
from dataclasses import asdict, replace
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tests.draft_fixtures import Drafts
from tools.pilot import (
    authoring, check_time as budget, draft_review, evidence, forms, gaps, reconcile, releases, review, revision,
    sources, triage,
)


class ExtraChecks(unittest.TestCase):
    def plan(self, pools=(), pairs=0, changes=(), rates=None, limit=None, originals=None, **staff):
        return budget.forecast([budget.Inventory(*p) for p in pools], pairs, [budget.Change(*r) for r in changes],
                               budget.Staff(**staff), rates or budget.Rates(), batch_concepts=limit,
                               originals=budget.Originals(*originals) if originals else None)

    def test_first_two_samples_do_not_imply_any_integrated_review(self):
        with patch.object(releases, "workspace", side_effect=AssertionError("read private files")):
            result = self.plan([(500, 4, 4, 0), (250, 2, 2, 1)], 53)
        self.assertEqual([p["rows"] for p in result["evidence_pools"]], [500, 250])
        self.assertEqual(result["pairs"], 53)
        self.assertEqual(result["revisions"], [])
        self.assertNotIn("originals", result)
        self.assertTrue({"brief_minutes", "batch_minutes", "submission_minutes"}.isdisjoint(result["rates"]))
        self.assertEqual(result["people_reserved"], 4)
        self.assertEqual(result["people_by_team"], {"evidence": 1, "pair_a": 1, "pair_b": 1, "adjudication": 1})
        self.assertEqual(result["expected_jobs"], {
            "statements": 6, "scope_checks": 6, "row_checks": 750, "individual_statements": 1,
            "pair_a": 53, "pair_b": 53, "adjudication": 10.6,
        })
        self.assertEqual(result["person_hours_by_activity"], {
            "statements": 12, "scope_checks": 1.5, "row_checks": 25, "individual_statements": 0.5,
            "pair_a": 2.65, "pair_b": 2.65, "adjudication": 106 / 60,
        })
        self.assertAlmostEqual(result["person_hours"], 39 + 424 / 60)
        self.assertAlmostEqual(result["pooled_weeks_at_total_cap"], (39 + 424 / 60) / 80)
        self.assertAlmostEqual(result["staged_weeks"], (39 + 265 / 60) / 20)
        self.assertAlmostEqual(result["staged_months"], result["staged_weeks"] * 12 / 46)

    def test_originals_match_forms_across_batches_with_shared_brief_and_withdrawals(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        drafts = Drafts(directory)
        self.enterContext(patch.object(gaps, "load_snapshot", return_value={"concepts": []}))
        self.enterContext(patch.object(sources, "harvest", side_effect=AssertionError("source access")))
        drafts.complete("first", ["White", "White", None])
        drafts.complete("second", ["white", "Box"])
        drafts.complete("third", [None], brief=drafts.store(["brief", "en-GB", "2025-02-02"]))
        pins = [(name, authoring.run(directory, "check", name, archive=drafts.archive)["inputs_sha256"])
                for name in ("first", "second", "third")]
        summary = draft_review.run(directory, "prepare", "round", pins, drafts.archive, "2025-02-07")
        self.assertEqual(summary["pairs_by_kind"], {"within_batch": 1, "across_batches": 2})
        rates = budget.Rates(brief_minutes=34, batch_minutes=17, submission_minutes=8,
                             pair_minutes=6, dispute_percent=100, arbitration_minutes=19)
        with patch.object(releases, "workspace", side_effect=AssertionError("access to reviewers or drafts")):
            result = self.plan(originals=(6, 4, 3, 2, 3), rates=rates, evidence_people=3, pair_panels=2)
        self.assertEqual(result["originals"], {"slots": 6, "submissions": 4, "batches": 3, "briefs": 2, "pairs": 3})
        self.assertEqual(result["expected_jobs"], {
            "brief_checks": 2, "batch_checks": 3, "submission_checks": 4,
            "draft_pair_a": 3, "draft_pair_b": 3, "draft_adjudication": 3,
        })
        for role in draft_review.ROLES:
            form = forms.read(directory / "round" / (role + ".tsv"), draft_review.FIELDS)
            if role == "evidence":
                self.assertEqual(len(form), 9)
                for kind, activity in (("brief", "brief_checks"), ("batch", "batch_checks"),
                                       ("draft", "submission_checks")):
                    self.assertEqual(result["expected_jobs"][activity], summary["evidence_checks"][kind])
            else:
                self.assertEqual(len(form), result["originals"]["pairs"])
        self.assertEqual(result["person_hours_by_activity"], {
            "brief_checks": 68 / 60, "batch_checks": 51 / 60, "submission_checks": 32 / 60,
            "draft_pair_a": 18 / 60, "draft_pair_b": 18 / 60, "draft_adjudication": 57 / 60,
        })
        self.assertEqual(result["weeks_by_stage"], {
            "brief_checks": 34 / 1200, "batch_checks": 17 / 1200, "submission_checks": 16 / 1200,
            "draft_pair_reviews": 12 / 1200, "draft_pair_disputes": 38 / 1200,
        })
        self.assertEqual(result["staged_weeks"], 117 / 1200)
        self.assertEqual(result["person_hours"], 244 / 60)
        self.assertEqual(result["people_by_team"], {"evidence": 3, "pair_a": 2, "pair_b": 2, "adjudication": 2})
        self.assertEqual(result["people_reserved"], 9)
        self.assertEqual((result["evidence_pools"], result["pairs"], result["revisions"]), ([], 0, []))
        self.assertNotIn("White", json.dumps(result))

    def test_budget_every_record_and_keep_pair_rounds_separate_in_a_mixed_plan(self):
        pools = [(500, 4, 4, 0), (250, 2, 2, 1)]
        originals = (30, 27, 1, 1, 3)
        source = self.plan(pools, 53, pair_panels=2)
        writing = self.plan(originals=originals, pair_panels=2)
        mixed = self.plan(pools, 53, originals=originals, pair_panels=2)
        self.assertEqual(mixed["originals"]["pairs"], 3)
        self.assertEqual(mixed["pairs"], 53)
        self.assertEqual(writing["person_hours"], 3.9)
        self.assertAlmostEqual(mixed["person_hours"], 49 + 58 / 60)
        self.assertAlmostEqual(mixed["person_hours"] + 75 + 37.5 + 9.6, 172 + 4 / 60)
        self.assertEqual(mixed["people_reserved"], 7)
        self.assertEqual(mixed["people_by_team"], source["people_by_team"])
        self.assertEqual(mixed["expected_jobs"], source["expected_jobs"] | writing["expected_jobs"])
        self.assertEqual(mixed["weeks_by_stage"], source["weeks_by_stage"] | writing["weeks_by_stage"])
        self.assertEqual(mixed["weeks_by_stage"]["pair_reviews"], 27 * 3 / 1200)
        self.assertEqual(mixed["weeks_by_stage"]["draft_pair_reviews"], 2 * 3 / 1200)
        self.assertEqual(mixed["weeks_by_stage"]["draft_pair_disputes"], 2 * 2 / 1200)
        self.assertAlmostEqual(mixed["staged_weeks"], source["staged_weeks"] + writing["staged_weeks"])
        limited = self.plan(pools, 53, originals=originals, total_hours_per_week=1)
        self.assertEqual(limited["staged_weeks"], mixed["person_hours"])
        self.assertEqual(limited["people_reserved"], 4)
        # An additional withdrawal in the same batch does not create another submission check.
        self.assertEqual(self.plan(originals=(31, 27, 1, 1, 3))["person_hours"], writing["person_hours"])
        all_withdrawn = self.plan(originals=(500, 0, 1, 1, 0))
        self.assertEqual(all_withdrawn["people_reserved"], 1)
        self.assertEqual(all_withdrawn["person_hours"], 1.25)
        self.assertEqual(all_withdrawn["expected_jobs"], {"brief_checks": 1, "batch_checks": 1, "submission_checks": 0})

    def test_only_originals_with_independent_integration_and_no_adoption(self):
        args = {"originals": (29630, 26667, 60, 6, 2667), "changes": [(20000, 1, 1)]}
        result = self.plan(**args, evidence_people=4, pair_panels=2, rights_people=2, clinicians=3)
        self.assertEqual(result["people_reserved"], 16)
        self.assertEqual(result["expected_jobs"], {
            "brief_checks": 6, "batch_checks": 60, "submission_checks": 26667,
            "draft_pair_a": 2667, "draft_pair_b": 2667, "draft_adjudication": 533.4,
            "custody": 4, "rights": 20000, "clinical": 20000,
        })
        self.assertEqual(result["weeks_by_stage"], {
            "brief_checks": 2 / 20, "batch_checks": 15 / 80, "submission_checks": 6667 * 5 / 1200,
            "draft_pair_reviews": 1334 * 3 / 1200, "draft_pair_disputes": 1334 * 2 / 1200,
            "round_preparation": 1 / 20, "revision_checks": 20000 * 5 / 4800,
        })
        self.assertAlmostEqual(result["person_hours"], (6 * 60 + 60 * 15 + 26667 * 5 + 2667 * 8 + 60 + 100000) / 60)
        self.assertAlmostEqual(result["staged_weeks"], 54 + 61 / 120)
        slower = self.plan(**args, rates=budget.Rates(submission_minutes=10))
        self.assertEqual(slower["people_reserved"], 7)
        self.assertAlmostEqual(slower["person_hours"] - result["person_hours"], 26667 / 12)
        unopposed = self.plan(originals=(1, 1, 1, 1, 1), rates=budget.Rates(dispute_percent=0))
        self.assertEqual(unopposed["people_reserved"], 4)
        self.assertEqual(unopposed["expected_jobs"]["draft_adjudication"], 0)

    def test_round_limits_and_withdrawals(self):
        for values in [(0, 0, 1, 1, 0), (2, -1, 1, 1, 0), (2, 3, 1, 1, 0), (2, 0, 1, 1, 1),
                       (2, 1, 3, 1, 1), (2, 2, 1, 0, 0), (2, 2, 1, 2, 0), (2, 1, 1, 1, -1),
                       (101, 101, 101, 1, 0), (1001, 1001, 2, 1, 0), (100, 100, 1, 1, 10001)]:
            with self.subTest(values=values), self.assertRaisesRegex(ValueError, "draft review limits"):
                self.plan(originals=values)
        for counts in ((50000, 50000, 100, 100, 10000), (1, 0, 1, 1, 0)):
            cmd = [sys.executable, "-B", "-m", "tools.pilot", "plan-checks", "--originals", *map(str, counts)]
            response = subprocess.run(cmd, capture_output=True)
            self.assertEqual(response.returncode, 0, response.stderr)
            self.assertEqual(json.loads(response.stdout), self.plan(originals=counts))
        with (patch.object(authoring, "MAX_SLOTS", 5), patch.object(draft_review, "MAX_BATCHES", 3),
              patch.object(draft_review, "MAX_PAIRS", 4)):
            self.assertEqual(self.plan(originals=(15, 14, 3, 1, 4))["expected_jobs"]["submission_checks"], 14)
            for values in ((16, 14, 3, 1, 4), (15, 14, 4, 1, 4), (15, 14, 3, 1, 5)):
                with self.subTest(values=values), self.assertRaisesRegex(ValueError, "draft review limits"):
                    self.plan(originals=values)
        for field in ("brief_minutes", "batch_minutes", "submission_minutes"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "supply --originals"):
                self.plan(pairs=2, rates=budget.Rates(**{field: 3}))

    def test_evidence_charges_fields_scopes_and_exceptions_separately(self):
        rates = budget.Rates(field_minutes=37, scope_minutes=23, row_minutes=5, exception_minutes=59)
        result = self.plan([(1001, 1, 2, 1001), (12, 2, 5, 3)], rates=rates, evidence_people=4)
        self.assertEqual(result["people_by_team"], {"evidence": 4})
        self.assertEqual(result["expected_jobs"], {
            "statements": 3, "scope_checks": 7, "row_checks": 1013, "individual_statements": 1004,
        })
        self.assertEqual(result["weeks_by_stage"], {
            "statements": 37 / 1200, "scope_checks": 46 / 1200, "row_checks": 254 * 5 / 1200,
            "individual_statements": 251 * 59 / 1200,
        })
        self.assertEqual(result["person_hours"], (3 * 37 + 7 * 23 + 1013 * 5 + 1004 * 59) / 60)
        self.assertEqual(self.plan([(1000, 1, 1, 0)])["person_hours_by_activity"]["individual_statements"], 0)

    def test_arbitration_keeps_a_third_person_and_respects_both_caps(self):
        rates = budget.Rates(pair_minutes=12, dispute_percent=0)
        quiet = self.plan(pairs=5, rates=rates, pair_panels=2, weeks_per_year=40)
        self.assertEqual(quiet["people_reserved"], 6)
        self.assertEqual(quiet["person_hours"], 2)
        self.assertEqual(quiet["weeks_by_stage"], {"pair_reviews": 0.03, "pair_disputes": 0})
        self.assertEqual(quiet["staged_months"], 0.009)
        rates = budget.Rates(pair_minutes=12, dispute_percent=100, arbitration_minutes=30)
        busy = self.plan(pairs=5, rates=rates, pair_panels=2, hours_per_week=10)
        self.assertEqual(busy["weeks_by_stage"], {"pair_reviews": 0.06, "pair_disputes": 0.15})
        constrained = self.plan(pairs=5, rates=rates, pair_panels=2, total_hours_per_week=1)
        self.assertEqual(constrained["weeks_by_stage"], {"pair_reviews": 2, "pair_disputes": 2.5})
        self.assertEqual(constrained["staged_weeks"], constrained["pooled_weeks_at_total_cap"])
        self.assertEqual(constrained["person_hours"], busy["person_hours"])

    def test_each_new_commit_repeats_all_checks_only_in_that_batch(self):
        groups = [(5000, 1, 1), (1001, 9, 2)]
        result = self.plan(changes=groups, clinicians=9, rights_people=2, total_hours_per_week=240)
        self.assertEqual(result["revisions"], [
            {"concepts": 5000, "languages": 1, "rounds": 1, "concept_limit": 5000, "batches": 1,
             "integrated_commits": 1},
            {"concepts": 1001, "languages": 9, "rounds": 2, "concept_limit": 1000, "batches": 2,
             "integrated_commits": 4},
        ])
        self.assertEqual(result["people_by_team"], {"rights": 2, "clinical": 9, "custody": 1})
        self.assertEqual(result["people_reserved"], 12)
        self.assertEqual(result["expected_jobs"], {"rights": 7002, "clinical": 23018, "custody": 5})
        self.assertEqual(result["person_hours_by_activity"], {
            "rights": 7002 / 30, "clinical": 23018 / 20, "custody": 1.25,
        })
        # The first group waits for rights and each of the four later rounds for clinical review.
        self.assertEqual(result["weeks_by_stage"], {
            "round_preparation": 5 * 15 / 1200, "revision_checks": (2500 * 2 + 2 * 1001 * 3) / 1200,
        })
        one = self.plan(changes=[(1, 9999, 1000)])
        self.assertEqual(one["expected_jobs"]["clinical"], 9999000)
        self.assertEqual(one["revisions"][0]["concept_limit"], 1)

    def test_clinical_and_rights_assignments_match_the_revision_forms(self):
        doc = {"affected": [{"identifier": str(i), "languages": ["en-GB", "fr", "es"]} for i in range(11)]}
        rows = revision.assignments(doc, "0" * 64)
        fees = budget.Rates(round_minutes=60, rights_minutes=60, clinical_minutes=30)
        source = self.plan([(50, 1, 1, 1)], pairs=7, rates=fees)
        args = {"changes": [(11, 3, 2)], "rates": fees, "rights_people": 3, "clinicians": 4, "limit": 5}
        grouped = self.plan(**args)
        mixed = self.plan([(50, 1, 1, 1)], 7, **args)
        self.assertEqual(grouped["people_reserved"], 8)
        self.assertEqual(mixed["people_reserved"], 12)
        self.assertEqual(grouped["revisions"][0]["batches"], 3)
        self.assertEqual(grouped["revisions"][0]["concept_limit"], 5)
        self.assertEqual(grouped["expected_jobs"], {"custody": 6, **{k: 2 * len(v) for k, v in rows.items()}})
        self.assertEqual(grouped["person_hours"], 6 + 22 + 33)
        # Each full round costs 12.5 person-hours. A one-concept tail takes a full rights check.
        self.assertEqual(grouped["weeks_by_stage"]["revision_checks"], 4 * 12.5 / 80 + 2 / 20)
        self.assertEqual(mixed["person_hours"], source["person_hours"] + grouped["person_hours"])
        self.assertAlmostEqual(mixed["staged_weeks"], source["staged_weeks"] + grouped["staged_weeks"])
        self.assertEqual(mixed["expected_jobs"]["statements"], 1)
        self.assertEqual(mixed["expected_jobs"]["pair_a"], 7)

    def test_respect_both_review_limits_and_split_partial_batches(self):
        with patch.object(evidence, "MAX_ROWS", 3), patch.object(revision, "MAX_REVIEWS", 11):
            with self.assertRaises(ValueError):
                self.plan([(4, 1, 1, 1)])
            result = self.plan([(4, 1, 2, 0)], changes=[(4, 2, 1)], limit=5)
            self.assertEqual(result["revisions"][0]["concept_limit"], 3)
            self.assertEqual(result["expected_jobs"], {
                "statements": 1, "scope_checks": 2, "row_checks": 4, "individual_statements": 0,
                "custody": 2, "rights": 4, "clinical": 8,
            })

    def test_refuse_inconsistent_inputs(self):
        for data in [(0, 0, 0, 0), (1, 0, 1, 1), (3, 2, 1, 0), (3, 2, 4, 0), (1001, 1, 1, 0),
                     (3, 1, 1, -1), (3, 1, 1, 4), (1000000001, 1, 1000001, 2)]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.plan([data])
        for data in [(0, 1, 1), (1000000001, 1, 1), (1, 0, 1), (1, 10000, 1), (3, 1, 0), (3, 1, 1001)]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.plan(changes=[data])
        for options in ({}, {"pairs": -1}, {"pairs": 1000000001}, {"pairs": 1, "limit": 1},
                        {"changes": [(1, 1, 1)], "limit": 0}, {"changes": [(1, 1, 1)], "limit": 5001}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.plan(**options)
        for k in asdict(budget.Rates()):
            for bad in ((-1, 101) if k == "dispute_percent" else (0, 1441)):
                with self.subTest(k=k, bad=bad), self.assertRaises(ValueError):
                    budget.Rates(**{k: bad})
        for k in asdict(budget.Staff()):
            for bad in (0, {"hours_per_week": 169, "weeks_per_year": 53, "total_hours_per_week": 10000001}.get(k, 10001)):
                with self.subTest(k=k, bad=bad), self.assertRaises(ValueError):
                    budget.Staff(**{k: bad})

    def test_cli_uses_only_explicit_counts(self):
        cmd = [sys.executable, "-B", "-m", "tools.pilot", "plan-checks"]
        args = ["--evidence", "8", "3", "3", "0", "--evidence", "5", "2", "2", "2", "--pairs", "6",
                "--revision", "8", "2", "2", "--revision", "3", "1", "1", "--batch-concepts", "4",
                "--row-minutes", "4", "--rights-people", "2"]
        self.assertEqual(json.loads(subprocess.check_output(cmd + args)), self.plan(
            [(8, 3, 3, 0), (5, 2, 2, 2)], 6, [(8, 2, 2), (3, 1, 1)],
            budget.Rates(row_minutes=4), limit=4, rights_people=2,
        ))
        boundary = subprocess.run(cmd + ["--evidence", "1000", "1", "1", "1000", "--pairs", "1",
                                         "--dispute-percent", "100"], capture_output=True)
        self.assertEqual(boundary.returncode, 0, boundary.stderr)
        self.assertEqual(json.loads(boundary.stdout)["expected_jobs"], {
            "statements": 1, "scope_checks": 1, "row_checks": 1000, "individual_statements": 1000,
            "pair_a": 1, "pair_b": 1, "adjudication": 1,
        })
        parser = argparse.ArgumentParser()
        budget.register(parser.add_subparsers(required=True))
        for section, defaults in (("rates", budget.Rates()), ("staff", budget.Staff())):
            for k, v in asdict(defaults).items():
                flag = "--" + k.replace("_", "-")
                options = parser.parse_args(["plan-checks", "--pairs", "1", "--originals", "2", "2", "1", "1", "1",
                                             flag, str(v + 1)])
                self.assertEqual(options.run(options)[section][k], v + 1)
        writing = ["--originals", "30", "27", "1", "1", "3"]
        self.assertEqual(json.loads(subprocess.check_output(cmd + writing)), self.plan(originals=(30, 27, 1, 1, 3)))
        for bad in ([], ["--pairs", "-1"], ["--revision", "1", "10000", "1"], writing * 2,
                    ["--originals", "30", "31", "1", "1", "3"]):
            result = subprocess.run(cmd + bad, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")


class WorkloadTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(releases, "workspace", return_value=self.root))
        self.enterContext(patch.object(evidence, "MAX_ROWS", 3))
        self.parser = argparse.ArgumentParser()
        budget.register(self.parser.add_subparsers())
        # One initial field runs out after two draws. The last batch has one field.
        self.pools = {
            "initial": [sources.Candidate("DOID", str(k), f"Private {k}", False) for k in range(6)] +
                       [sources.Candidate("SYMP", str(k), f"Other {k}", True) for k in range(2)],
            "investigations": [sources.Candidate("OBI", "0", "0 Other", True),
                               sources.Candidate("OBI", "1", "Other 0", False),
                               sources.Candidate("OBI", "2", "Private 5", False)],
        }
        for entries in (sources.SOURCES, sources.INVESTIGATIONS, sources.ALL_SOURCES):
            self.enterContext(patch.dict(entries, {k: replace(v, release="2024-01-01") for k, v in entries.items()}))
        self.enterContext(patch.dict(releases.NCIT_SERIES, {"2024-01-01": ("2024-01-01", releases.NCIT)}, clear=True))
        self.enterContext(patch.object(sources, "harvest", side_effect=lambda d, name: self.pools[name]))
        for key, rows in self.pools.items():
            chosen = triage.sample(rows, 2 if key == "initial" else 1)
            folder = triage.write_queue(self.root, key, date(2024, 2, 1), chosen, triage.Index(rows))
            review.prepare(folder, chosen)
            # Deliberately remove the forms. No votes or observed yields belong in this forecast.
            for role in review.ROLES:
                (folder / f"{role}.tsv").unlink()

    def plan(self, *args):
        options = self.parser.parse_args(["plan-checks", "--queues", "initial", "investigations", *args])
        return options.run(options)

    def files(self):
        return {p: releases.digest(p) for p in self.root.rglob("*") if p.is_file()}

    def test_extra_batches_and_complete_neighbourhoods_leave_both_draws_intact(self):
        before = self.files()
        original = self.plan()
        self.assertEqual(original["expected_jobs"]["row_checks"], 3)
        self.assertEqual(original["pairs"], reconcile.run(self.root, "initial", "investigations")["pairs_to_check"])
        self.assertEqual(original, self.plan("--rows", "2", "1"))
        # The last full harvest keeps file order. Continuing a sample uses rotating source order to the end.
        d = sorted(range(6), key=lambda k: hashlib.sha256(f"DOID:{k}".encode()).digest())
        s = sorted(range(2), key=lambda k: hashlib.sha256(f"SYMP:{k}".encode()).digest())
        ordered = list(triage.sample_order(self.pools["initial"]))
        self.assertEqual([r.key for r in ordered], [
            f"DOID:{d[0]}", f"SYMP:{s[0]}", f"DOID:{d[1]}", f"SYMP:{s[1]}", *[f"DOID:{i}" for i in d[2:]],
        ])
        self.assertEqual(triage.sample(self.pools["initial"], 8), self.pools["initial"])
        real_checks = evidence.source_checks

        def notices(directory, prefix, subset, retrieved):
            result = real_checks(directory, prefix, subset, retrieved)
            if prefix == "DOID":
                self.assertEqual(len(subset), 6)
                return result[0], {}, {"3": {"old": [1, 2], "older": [3]}, "1": {"old": [4]}, "7": {"old": [5]}}
            return result

        with patch.object(evidence, "source_checks", side_effect=notices):
            all_rows = self.plan("--rows", "8", "3", "--revision", "5", "1", "2")
        self.assertEqual(all_rows["selection"]["pools"], {
            "initial": {"original_rows": 2, "additional_rows_modelled": 6, "batches": 3,
                        "by_source": {"DOID": 6, "SYMP": 2}},
            "investigations": {"original_rows": 1, "additional_rows_modelled": 2, "batches": 2,
                                "by_source": {"OBI": 3}},
        })
        self.assertEqual(all_rows["pairs"], 4)
        self.assertEqual(all_rows["selection"]["pairs_across_pools"], 3)
        self.assertEqual(all_rows["expected_jobs"]["clinical"], 10)
        self.assertEqual(all_rows["evidence_pools"], [
            {"rows": 8, "fields": 2, "scopes": 5, "exceptions": 2},
            {"rows": 3, "fields": 1, "scopes": 2, "exceptions": 0},
        ])
        self.assertEqual(self.files(), before)
        hashes = "".join(f"{p}/{f}:{before[self.root / p / f]}\n" for p in self.pools
                         for f in ("manifest.json", "candidates.jsonl", "trace-first.txt"))
        for plan in (all_rows, original):
            self.assertEqual(plan["selection"]["original_queues_sha256"], hashlib.sha256(hashes.encode()).hexdigest())
        for text in ("DOID:", "SYMP:", "OBI:", "Private 5", "Other 0", "propose", "recommended"):
            self.assertNotIn(text, json.dumps(all_rows))

    def test_partial_expansion_does_not_scale_sampled_pairs_or_recount_existing_pairs(self):
        all_rows = self.pools["initial"] + self.pools["investigations"]
        for i, j in ((3, 2), (5, 1), (6, 3), (7, 2)):
            try:
                result = self.plan("--rows", str(i), str(j))
            except ValueError as err:
                self.fail(f"the two verified draws should extend to {i} and {j}: {err}")
            selected = triage.sample(self.pools["initial"], i) + triage.sample(self.pools["investigations"], j)
            screen, _ = reconcile.screen(all_rows, {r.key for r in selected})
            self.assertEqual(result["expected_jobs"]["row_checks"], i + j)
            self.assertEqual(result["pairs"], screen["pairs_to_check"])
            self.assertEqual(result["selection"]["pairs_across_pools"], screen["pairs_across_pools"])

    def test_expansion_with_a_separate_count_of_originals(self):
        before = self.files()
        expanded = self.plan("--rows", "6", "3")
        args = ("--rows", "6", "3", "--originals", "12", "10", "2", "1", "5")
        self.assertIn("originals", self.plan(*args))
        mixed = self.plan(*args, "--submission-minutes", "7")
        self.assertEqual(mixed["selection"], expanded["selection"])
        self.assertEqual(mixed["pairs"], expanded["pairs"])
        self.assertEqual(mixed["originals"]["pairs"], 5)
        self.assertEqual(mixed["expected_jobs"]["draft_pair_a"], 5)
        self.assertEqual(mixed["expected_jobs"]["pair_a"], expanded["pairs"])
        self.assertAlmostEqual(mixed["person_hours"] - expanded["person_hours"], (60 + 2 * 15 + 10 * 7 + 5 * 8) / 60)
        self.assertEqual(self.files(), before)

    def test_require_intact_bounded_samples_and_unambiguous_counts(self):
        for i, j in ((1, 2), (2, 0), (9, 1), (8, 4)):
            with self.subTest(i=i, j=j), self.assertRaisesRegex(ValueError, "size of its pool"):
                self.plan("--rows", str(i), str(j))
        for args in (["--pairs", "0"], ["--evidence", "2", "1", "1", "0"]):
            with self.subTest(args=args), self.assertRaisesRegex(ValueError, "calculates both"):
                self.plan(*args)
        with self.assertRaisesRegex(ValueError, "requires --queues"):
            budget.run(self.parser.parse_args(["plan-checks", "--rows", "2", "1", "--pairs", "2"]))
        with patch.object(evidence, "MAX_ROWS", 1), self.assertRaises(ValueError):
            self.plan()
        for path in self.files():
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.plan()
            path.write_bytes(original)
        screen = reconcile.screen

        def change(*args):
            (self.root / "investigations/trace-first.txt").write_bytes(b"edited\n")
            return screen(*args)

        with patch.object(reconcile, "screen", side_effect=change), self.assertRaisesRegex(ValueError, "changed"):
            self.plan()
