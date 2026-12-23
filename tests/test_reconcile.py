# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H2: a spelling shared across two harvests still needs a clinical decision."""

import hashlib
import json
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import forms, reconcile, releases, review, sources, triage
from tools.pilot.sources import Candidate


class PairTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        # Only the first source in lexical order is sampled from either pool.
        self.pools = {
            "initial": [Candidate("DOID", "1", "Alpha Beta", True), Candidate("ORPHA", "2", "Gamma", True)],
            "investigations": [Candidate("NCIT", "C3", "GAMMA", True), Candidate("OBI", "4", "Beta Alpha", False)],
        }
        for pool, rows in self.pools.items():
            selected = triage.sample(rows, 1)
            queue = triage.write_queue(self.root, pool, date(2025, 1, 1), selected, triage.Index(rows))
            review.prepare(queue, selected)
        harvest = patch.object(sources, "harvest", side_effect=lambda path, name: self.pools[name])
        harvest.start()
        self.addCleanup(harvest.stop)
        self.folder = self.root / "pairs"

    def run_pairs(self, **args):
        return reconcile.run(self.root, "initial", "investigations", **args)

    def vote(self, role, index, decision, **changes):
        path = self.folder / (role + ".tsv")
        fields = reconcile.FIXED + reconcile.VOTE
        rows = forms.read(path, fields)
        rows[index].update(person="test-" + role, decision=decision, active_seconds="40",
                           rework_seconds="2", wait_seconds="9999", evidence_sha256="a" * 64)
        rows[index].update(changes)
        path.unlink()
        forms.write(path, fields, rows)

    def test_inspect_unsampled_neighbours_and_keep_source_reviews_unchanged(self):
        before = {p: releases.digest(p) for p in self.root.glob("*/*") if p.is_file()}
        result = self.run_pairs()
        self.assertFalse(self.folder.exists())
        self.assertEqual(result, self.run_pairs(queue="pairs"))
        self.assertEqual(result["population_rows"], 4)
        self.assertEqual(result["sampled_rows"], 2)
        self.assertEqual(result["population_pairs"], {"spelling": 1, "reordered": 1, "across_pools": 2})
        self.assertEqual(result["sampled_with_other_pool_neighbours"], 2)
        self.assertEqual(result["pairs_by_sampled_members"], {1: 2})
        self.assertEqual(result["sampled_with_neighbours_by_source"], {"DOID": 1, "NCIT": 1})
        pairs = [json.loads(line) for line in (self.folder / "pairs.jsonl").read_text().splitlines()]
        self.assertEqual([(p["left"]["key"], p["right"]["key"], p["match"]) for p in pairs],
                         [("DOID:1", "OBI:4", "reordered"), ("NCIT:C3", "ORPHA:2", "spelling")])
        self.assertEqual(pairs[0]["right"]["description"], "Beta Alpha")
        self.assertFalse(pairs[0]["right"]["sampled"])
        self.assertEqual(self.run_pairs(check="pairs")["review"]["states"], {"pending": 2})
        self.assertEqual(before, {p: releases.digest(p) for p in before})
        with self.assertRaises(FileExistsError):
            self.run_pairs(queue="pairs")
        self.assertFalse((self.root / "terms").exists())

    def test_take_complete_group_and_count_unordered_pairs_once(self):
        rows = self.pools["initial"] + self.pools["investigations"] + [
            Candidate("SYMP", "5", "ALPHA\u00a0beta", True), Candidate("DOID", "6", "Alpha beta!", True),
        ]
        result, pairs = reconcile.screen(rows, {"SYMP:5"})
        self.assertEqual(result["population_pairs"], {"spelling": 2, "reordered": 2, "across_pools": 3})
        self.assertEqual(result["pairs_by_match"], {"spelling": 1, "reordered": 2})
        self.assertEqual(result["pairs_by_sampled_members"], {0: 1, 1: 2})
        self.assertEqual(result["pairs_across_pools"], 2)
        self.assertTrue(all(p["group_size"] == 3 for p in pairs))
        self.assertEqual(reconcile.screen(rows[::-1], {"SYMP:5"}), (result, pairs))
        self.assertEqual(reconcile.screen(rows, {"DOID:6"})[1], [])
        with self.assertRaises(ValueError):
            reconcile.screen(rows, {"DOID:20"})
        with self.assertRaises(ValueError):
            reconcile.screen(rows + rows[:1], {"DOID:1"})

    def test_evidence_separation_adjudication_and_private_routes(self):
        self.run_pairs(queue="pairs")
        for role in ("author", "reviewer"):
            self.vote(role, 0, "different_meanings")
        self.vote("author", 1, "same_meaning")
        self.vote("reviewer", 1, "different_meanings")
        pending = self.run_pairs(check="pairs")["review"]
        self.assertEqual(pending["states"], {"different_meanings": 1, "needs_adjudication": 1})
        self.assertEqual(pending["awaiting"], {"adjudicator": 1})
        self.vote("adjudicator", 1, "same_meaning")
        report = self.run_pairs(check="pairs", route="first")
        self.assertEqual(report["review"], {
            "states": {"different_meanings": 1, "same_meaning": 1}, "disagreements": 1, "awaiting": {},
            "person_seconds_by_role": {"author": 84, "reviewer": 84, "adjudicator": 42},
        })
        routing = self.folder / "first/routing.jsonl"
        self.assertEqual(json.loads(routing.read_text().splitlines()[1]),
                         {"left": "NCIT:C3", "right": "ORPHA:2", "state": "same_meaning"})
        self.assertEqual(json.loads((routing.parent / "checksums.json").read_text())[routing.name],
                         releases.digest(routing))
        text = routing.read_text() + json.dumps(report) + (self.folder / "manifest.json").read_text()
        for private in ("Alpha", "Gamma", "GAMMA", "test-author", "a" * 64):
            self.assertNotIn(private, text)
        self.assertNotIn("DOID:1", json.dumps(report))
        self.assertNotIn("Alpha", (self.folder / "author.tsv").read_text())
        with self.assertRaises(FileExistsError):
            self.run_pairs(check="pairs", route="first")
        self.vote("reviewer", 1, "hold")
        with self.assertRaisesRegex(ValueError, "hold"):
            self.run_pairs(check="pairs")

    def test_single_pair_hold_preserves_the_other_assessment_outstanding(self):
        self.run_pairs(queue="pairs")
        self.vote("reviewer", 0, "hold")
        report = self.run_pairs(check="pairs", route="stop")["review"]
        self.assertEqual(report["states"], {"hold": 1, "pending": 1})
        self.assertEqual(report["awaiting"], {"author": 2, "reviewer": 1})
        self.assertEqual(report["disagreements"], 0)
        route = self.folder / "stop/routing.jsonl"
        self.assertEqual(list(map(json.loads, route.read_text().splitlines())), [
            {"left": "DOID:1", "right": "OBI:4", "state": "hold", "awaiting": ["author"]},
            {"left": "NCIT:C3", "right": "ORPHA:2", "state": "pending", "awaiting": ["author", "reviewer"]},
        ])
        self.vote("author", 0, "different_meanings")
        report = self.run_pairs(check="pairs")["review"]
        self.assertEqual(report["states"], {"hold": 1, "pending": 1})
        self.assertEqual(report["awaiting"], {"author": 1, "reviewer": 1})
        self.assertEqual(report["disagreements"], 1)

    def test_reject_incomplete_or_stale_work(self):
        self.run_pairs(queue="pairs")
        self.vote("author", 0, "same_meaning")
        for decision, change in (
            ("hold", {"evidence_sha256": ""}), ("hold", {"person": "test-author"}),
            ("accept", {}), ("hold", {"active_seconds": "0"}), ("hold", {"left": "NCIT:C3"}),
            ("hold", {"manifest_sha256": "b" * 64}),
        ):
            with self.subTest(change=change):
                path = self.folder / "reviewer.tsv"
                original = path.read_bytes()
                self.vote("reviewer", 0, decision, **change)
                with self.assertRaises(ValueError):
                    self.run_pairs(check="pairs", route="bad")
                path.write_bytes(original)
        self.assertFalse((self.folder / "bad").exists())
        for path in (self.folder / "pairs.jsonl", self.folder / "manifest.json",
                     self.root / "initial/manifest.json", self.root / "investigations/candidates.jsonl",
                     self.root / "initial/trace-first.txt", self.root / "investigations/trace-first.txt"):
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            with self.assertRaises(ValueError):
                self.run_pairs(check="pairs")
            path.write_bytes(original)
        self.assertEqual(self.run_pairs(check="pairs")["review"]["states"], {"pending": 2})
        with self.assertRaises(ValueError):
            self.run_pairs(route="bad")

    def test_pair_replay_includes_both_selections_and_only_the_pair_responses(self):
        self.run_pairs(queue="pairs")
        original = self.run_pairs(check="pairs")
        names = [d + "/" + f for d in ("initial", "investigations")
                 for f in ("manifest.json", "candidates.jsonl", "trace-first.txt")]
        names.extend("pairs/" + f for f in ("manifest.json", "pairs.jsonl", "author.tsv", "reviewer.tsv",
                                             "adjudicator.tsv"))
        sums = {name: hashlib.sha256((self.root / name).read_bytes()).hexdigest() for name in names}
        digest = hashlib.sha256("".join(f"{k}:{v}\n" for k, v in sums.items()).encode()).hexdigest()
        self.assertEqual(original["inputs_sha256"], digest)
        (self.root / "initial/author.tsv").unlink()
        self.assertEqual(self.run_pairs(check="pairs", expect=digest, route="replay"), original)
        route = self.folder / "replay/routing.jsonl"
        self.assertEqual(json.loads((route.parent / "checksums.json").read_text()),
                         {**sums, "routing.jsonl": releases.digest(route)})
        self.vote("author", 0, "hold")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            self.run_pairs(check="pairs", expect=digest, route="bad")
        with self.assertRaisesRegex(ValueError, "require --check"):
            self.run_pairs(queue="bad", expect=digest)
        self.assertFalse((self.folder / "bad").exists())
        self.assertFalse((self.root / "bad").exists())
        with self.assertRaisesRegex(ValueError, "repeated input"):
            reconcile.run(self.root, "initial", "initial")
        screen = reconcile.screen

        def change(*args):
            (self.root / "initial/trace-first.txt").write_bytes(b"changed")
            return screen(*args)

        for kwargs in ({}, {"queue": "bad"}, {"check": "pairs", "route": "bad"}):
            (self.root / "initial/trace-first.txt").write_bytes(b"")
            with patch.object(reconcile, "screen", side_effect=change), self.assertRaisesRegex(ValueError, "changed"):
                self.run_pairs(**kwargs)
            self.assertFalse((self.folder / "bad").exists())
            self.assertFalse((self.root / "bad").exists())
