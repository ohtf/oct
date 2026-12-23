# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H2 and OCT-H3: synthetic original drafts, no patient or clinical text."""

import hashlib
import json
import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import authoring, forms, gaps, releases, sources

SNAPSHOT = {"concepts": [
    {"identifier": "aaaaaa", "active": False, "descriptions": {"en-GB": ["blue sample"]}},
    {"identifier": "bbbbbb", "active": True, "descriptions": {"en": ["Beta"]}},
]}


def replace(path, fields, rows):
    path.unlink()
    forms.write(path, fields, rows)


class AuthoringTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "independent"
        self.panel = self.folder / "panel"
        self.snapshot = self.enterContext(patch.object(gaps, "load_snapshot", return_value=SNAPSHOT))
        self.harvest = self.enterContext(patch.object(sources, "harvest", side_effect=AssertionError("source access")))

    def batch(self, action, **kwargs):
        return authoring.run(self.root, action, "independent", **kwargs)

    def submit(self, values=("Beta",)):
        self.batch("init", count=len(values))
        brief = self.folder / "brief.tsv"
        settings = forms.read(brief, authoring.BRIEF)
        settings[0]["brief_sha256"] = "b" * 64
        replace(brief, authoring.BRIEF, settings)
        path = self.folder / "authors.tsv"
        rows = forms.read(path, authoring.AUTHOR)
        for i, (value, row) in enumerate(zip(values, rows, strict=True)):
            row.update(person=f"writer-{i}", setting="gp", domain="other", nation="Wales",
                       date="2025-01-04", status="withdrawn", active_seconds="100", rework_seconds="10",
                       wait_seconds="900")
            if value is not None:
                text = self.folder / "text" / (row["draft"] + ".txt")
                text.write_bytes(f"{value}\r\nPrivate note {i}\r\n".encode())
                row.update(status="original", draft_sha256=releases.digest(text), evidence_sha256="a" * 64)
        replace(path, authoring.AUTHOR, rows)
        return rows

    def vote(self, role, /, i=0, **changes):
        path = self.panel / f"{role}.tsv"
        fields = authoring.FIXED + authoring.RESPONSE
        rows = forms.read(path, fields, limit=authoring.LIMIT)
        rows[i].update(person="user-" + role, decision="propose", reason="distinct", active_seconds="30",
                       rework_seconds="5", wait_seconds="600", evidence_sha256=hashlib.sha256(role.encode()).hexdigest())
        rows[i].update(changes)
        replace(path, fields, rows)

    def test_blank_commissions_only_and_guard_writes(self):
        for action, options in [("init", {}), ("init", {"count": 0}), ("init", {"count": 501}),
                                ("freeze", {"route": "wrong"}), ("check", {"count": 1})]:
            with self.assertRaises(ValueError):
                self.batch(action, **options)
        with self.assertRaises(ValueError):
            authoring.run(self.root, "init", "../terms", count=5)
        self.assertFalse(self.folder.exists())
        self.assertEqual(self.batch("init", count=30)["blank_slots"], 30)
        self.assertEqual(len(list((self.folder / "text").iterdir())), 30)
        self.assertTrue(all(not p.read_bytes() for p in (self.folder / "text").iterdir()))
        with self.assertRaises(FileExistsError):
            self.batch("init", count=1)
        with self.assertRaises(ValueError):
            self.batch("freeze")
        self.assertFalse(self.panel.exists())
        self.snapshot.assert_not_called()
        self.harvest.assert_not_called()
        self.assertFalse((self.root / "terms").exists())

    def test_private_screen_counts_withdrawn_hours_and_blocks_neighbouring_proposals(self):
        self.submit(("Sample BLUE", "Alpha Ω", None, "ω Alpha", "Beta"))
        pending = self.batch("freeze")
        self.assertEqual(pending["commissioned"], 5)
        self.assertEqual(pending["submitted"], 4)
        self.assertEqual(pending["withdrawn"], 1)
        self.assertEqual(pending["states"], {"pending": 4})
        self.assertEqual(pending["with_possible_oct"], 1)
        self.assertEqual(pending["with_possible_drafts"], 2)
        self.assertEqual(pending["submitted_by_nation"], {"Wales": 4})
        self.assertEqual(pending["submitted_by_setting"], {"gp": 4})
        self.assertEqual(pending["submitted_by_domain"], {"other": 4})
        self.assertEqual(pending["person_hours"], 550 / 3600)
        self.assertEqual(pending["first_pass"], {
            "withdrawal_percent": 20, "writing_minutes_per_slot": 110 / 60,
            "panel_minutes_per_submission": None, "total_minutes_per_unflagged_proposal": None,
        })
        self.snapshot.assert_called_once_with("en-GB")
        manifest = (self.panel / "manifest.json").read_text()
        checks = json.loads(manifest)["checks"]
        self.assertEqual(checks[0]["possible_oct"], [{"identifier": "aaaaaa", "active": False, "match": "reordered"}])
        self.assertEqual(checks[0]["description_sha256"], hashlib.sha256(b"Sample BLUE").hexdigest())
        self.assertEqual(checks[1]["possible_drafts"], ["draft-0004"])
        self.assertEqual(checks[-1]["possible_oct"], [])
        for role in authoring.ROLES[:2]:
            for i in range(4):
                self.vote(role, i)
        result = self.batch("check", route="first")
        self.assertEqual(result["states"], {"check_neighbours": 3, "propose": 1})
        self.assertEqual(result["person_hours"], (550 + 8 * 35) / 3600)
        self.assertEqual(result["effort_by_role"]["author"]["wait_seconds"], 4500)
        self.assertAlmostEqual(result["first_pass"]["panel_minutes_per_submission"], 70 / 60)
        self.assertAlmostEqual(result["first_pass"]["total_minutes_per_unflagged_proposal"], (550 + 8 * 35) / 60)
        route = self.panel / "first/routing.jsonl"
        statuses = [json.loads(r) for r in route.read_text().splitlines()]
        self.assertEqual(statuses[-1], {"draft": "draft-0005", "state": "propose"})
        self.assertEqual(json.loads((route.parent / "checksums.json").read_text())[route.name], releases.digest(route))
        self.assertNotIn("draft-0003", route.read_text())
        for private in ("BLUE", "Alpha", "Beta", "Private note", "writer-", "user-",
                        hashlib.sha256(b"reviewer-a").hexdigest()):
            self.assertNotIn(private, json.dumps(result) + manifest + route.read_text())
        for private in ("draft-0001", "aaaaaa", "sha256"):
            self.assertNotIn(private, json.dumps(result))
        self.assertFalse((self.root / "terms").exists())
        with self.assertRaises(FileExistsError):
            self.batch("check", route="first")
        with self.assertRaises(FileExistsError):
            self.batch("freeze")

    def test_adjudication_and_non_overridable_hold(self):
        self.submit()
        self.batch("freeze")
        self.vote("reviewer-a")
        self.vote("reviewer-b", decision="exclude", reason="unsuitable")
        pending = self.batch("check")
        self.assertEqual(pending["states"], {"needs_adjudication": 1})
        self.assertEqual(pending["panel_awaiting"], {"adjudicator": 1})
        self.assertIsNone(pending["first_pass"]["panel_minutes_per_submission"])
        self.vote("adjudicator", person="user-reviewer-a")
        with self.assertRaisesRegex(ValueError, "different people"):
            self.batch("check")
        self.vote("adjudicator")
        result = self.batch("check")
        self.assertEqual(result["states"], {"propose": 1})
        self.assertEqual(result["disagreements"], 1)
        self.assertEqual(result["reasons_across_assessments"], {"distinct": 2, "unsuitable": 1})
        self.assertEqual(result["first_pass"]["panel_minutes_per_submission"], 105 / 60)
        self.vote("reviewer-b", decision="hold", reason="unsafe")
        with self.assertRaisesRegex(ValueError, "hold"):
            self.batch("check")

    def test_no_submissions_have_writing_cost_but_no_panel_rate(self):
        self.submit((None, None))
        self.batch("freeze")
        result = self.batch("check")
        self.assertEqual(result["states"], {})
        self.assertEqual(result["person_hours"], 220 / 3600)
        self.assertEqual(result["first_pass"], {
            "withdrawal_percent": 100, "writing_minutes_per_slot": 110 / 60,
            "panel_minutes_per_submission": None, "total_minutes_per_unflagged_proposal": None,
        })

    def test_partial_panel_cannot_supply_a_cost_per_proposal(self):
        self.submit(("Blue", "Green"))
        self.batch("freeze")
        for role in authoring.ROLES[:2]:
            self.vote(role)
        result = self.batch("check")
        self.assertEqual(result["states"], {"propose": 1, "pending": 1})
        self.assertIsNone(result["first_pass"]["total_minutes_per_unflagged_proposal"])
        self.assertEqual(result["panel_awaiting"], {"reviewer-a": 1, "reviewer-b": 1})
        self.vote("reviewer-b", 1, decision="hold", reason="rights")
        result = self.batch("check", route="suspended")
        self.assertEqual(result["states"], {"propose": 1, "hold": 1})
        self.assertEqual(result["panel_awaiting"], {"reviewer-a": 1})
        self.assertIsNone(result["first_pass"]["panel_minutes_per_submission"])
        self.assertIsNone(result["first_pass"]["total_minutes_per_unflagged_proposal"])
        route = self.panel / "suspended/routing.jsonl"
        self.assertEqual(json.loads(route.read_text().splitlines()[1]),
                         {"draft": "draft-0002", "state": "hold", "awaiting": ["reviewer-a"]})
        self.vote("reviewer-a", 1, decision="hold", reason="rights")
        complete = self.batch("check")
        self.assertEqual(complete["states"], {"propose": 1, "hold": 1})
        self.assertEqual(complete["panel_awaiting"], {})
        self.assertAlmostEqual(complete["first_pass"]["total_minutes_per_unflagged_proposal"], 360 / 60)

    def test_do_not_route_when_the_panel_changes_during_review(self):
        self.submit()
        self.batch("freeze")
        self.vote("reviewer-a")
        original = authoring.review.resolve

        def change(*args, **kwargs):
            self.vote("reviewer-b")
            return original(*args, **kwargs)

        with patch.object(authoring.review, "resolve", side_effect=change), self.assertRaisesRegex(ValueError, "changed"):
            self.batch("check", route="bad")
        self.assertFalse((self.panel / "bad").exists())

    def test_no_self_review_partial_evidence_or_reordered_form(self):
        self.submit(("Beta", "Gamma"))
        self.batch("freeze")
        self.vote("reviewer-a")
        path = self.panel / "reviewer-b.tsv"
        blank = path.read_bytes()
        for change in ({"person": "writer-1"}, {"person": "user-reviewer-a"}, {"person": "X"},
                       {"evidence_sha256": "A" * 64}, {"evidence_sha256": "a" * 64},
                       {"evidence_sha256": hashlib.sha256(b"reviewer-a").hexdigest()},
                       {"active_seconds": "0"}, {"decision": "approve"},
                       {"draft": "draft-0002"}, {"manifest_sha256": "0" * 64}, {"role": "reviewer-a"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.vote("reviewer-b", **change)
                self.batch("check", route="failed")
            path.write_bytes(blank)
        self.assertFalse((self.panel / "failed").exists())
        self.vote("reviewer-b", decision="hold", reason="possible_duplicate")
        self.assertEqual(self.batch("check")["states"], {"pending": 1, "hold": 1})

    def test_written_evidence_dates_and_unchanged_inputs(self):
        rows = self.submit(("Test", None))
        path = self.folder / "authors.tsv"
        for change in ({"person": ""}, {"status": "adopted"},
                       {"date": (date.today() + timedelta(days=1)).isoformat()}, {"date": "20250104"},
                       {"nation": "uk"}, {"domain": "unknown"}, {"setting": "home"},
                       {"draft_sha256": "1" * 64}, {"evidence_sha256": ""}, {"wait_seconds": "-1"},
                       {"evidence_sha256": rows[0]["draft_sha256"]}):
            replace(path, authoring.AUTHOR, [rows[0] | change, rows[1]])
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.batch("freeze")
        replace(path, authoring.AUTHOR + ("note",), rows)
        with self.assertRaisesRegex(ValueError, "unexpected columns"):
            self.batch("freeze")
        replace(path, authoring.AUTHOR, rows)
        self.assertFalse(self.panel.exists())
        withdrawn = self.folder / "text/draft-0002.txt"
        withdrawn.write_text("unexpected")
        with self.assertRaisesRegex(ValueError, "withdrawn"):
            self.batch("freeze")
        withdrawn.write_bytes(b"")
        self.batch("freeze")
        for p in [path, self.panel / "manifest.json", self.folder / "brief.tsv", self.folder / "text/draft-0001.txt"]:
            original = p.read_bytes()
            p.write_bytes(original + b"\n")
            with self.assertRaises(ValueError):
                self.batch("check")
            p.write_bytes(original)
        self.snapshot.return_value = SNAPSHOT | {"schema": 2}
        with self.assertRaisesRegex(ValueError, "frozen"):
            self.batch("check")

    def test_draft_text_restrictions_and_symlinks(self):
        rows = self.submit()
        text = self.folder / "text/draft-0001.txt"
        for data in (b"", b"One line", b"One\nTwo\nThree", b"One \nTwo", b"One\n\xef\xbb\xbfTwo",
                     b"\xff\nTwo", b"\tOne\nTwo", b"x" * 16384 + b"\nTwo"):
            text.write_bytes(data)
            rows[0]["draft_sha256"] = releases.digest(text)
            replace(self.folder / "authors.tsv", authoring.AUTHOR, rows)
            with self.assertRaises(ValueError):
                self.batch("freeze")
        text.unlink()
        text.symlink_to(self.folder / "authors.tsv")
        with self.assertRaisesRegex(ValueError, "regular file"):
            self.batch("freeze")
        self.assertFalse(self.panel.exists())
