# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H1 and OCT-H2: identify exactly which private draft and decision were reviewed."""

import json
import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tests.draft_fixtures import Drafts, replace, sha
from tools.pilot import authoring, evidence, forms, gaps, sources


class DraftEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.drafts = Drafts(self.root)
        self.archive = self.drafts.archive
        self.folder = self.root / "batch"
        self.enterContext(patch.object(gaps, "load_snapshot", return_value={"concepts": []}))
        self.enterContext(patch.object(sources, "harvest", side_effect=AssertionError("catalogue access")))

    def check(self, name="batch", **opts):
        return authoring.run(self.root, "check", name, archive=self.archive, **opts)

    def test_initial_reviews_holds_withdrawals_and_replay(self):
        self.drafts.submit("batch", ["Box", None, "Stripe"])
        self.assertEqual(self.check()["archived_documents"], 3)
        self.drafts.votes("batch", "reviewer-a")
        self.drafts.votes("batch", "reviewer-b", index=0, decision="hold", reason="rights")
        pending = self.check()
        self.assertEqual(pending["archived_documents"], 6)
        self.assertEqual(pending["states"], {"hold": 1, "pending": 1})
        self.drafts.votes("batch", "reviewer-b", index=1)
        result = self.check(route="round")
        self.assertEqual(result["archived_documents"], 7)
        self.assertEqual(result["states"], {"hold": 1, "propose": 1})
        self.assertEqual(result["withdrawn"], 1)
        self.assertAlmostEqual(result["person_hours"], (360 * 3 + 135 * 4) / 3600)
        names = ["brief.tsv", "authors.tsv", *(f"text/draft-{i:04}.txt" for i in range(1, 4)),
                 "panel/manifest.json", "panel/reviewer-a.tsv", "panel/reviewer-b.tsv", "panel/adjudicator.tsv"]
        sums = {f: sha((self.folder / f).read_bytes()) for f in names}
        digest = sha("".join(f"{name}:{value}\n" for name, value in sums.items()).encode())
        self.assertEqual(result["inputs_sha256"], digest)
        self.assertEqual(self.check(expect=digest), result)
        route = self.folder / "panel/round"
        self.assertEqual(json.loads((route / "checksums.json").read_bytes()),
                         {**sums, "routing.jsonl": sha((route / "routing.jsonl").read_bytes())})
        for private in ("Stripe", "member-", "draft-", self.drafts.brief, "Private fixture notes", "writer", "batch"):
            self.assertNotIn(private, json.dumps(result))
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            self.check(expect=pending["inputs_sha256"], route="bad")
        path = self.folder / "panel/reviewer-a.tsv"
        path.write_bytes(path.read_bytes().replace(b"21600", b"21601"))
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            self.check(expect=digest, route="bad")
        self.assertFalse((self.folder / "panel/bad").exists())
        self.assertFalse((self.root / "terms").exists())

    def test_author_declaration_covers_every_field_and_exact_file_hash(self):
        for index, other in enumerate(("adopted", "other", "f" * 64, "draft-0002", "en", "other-writer",
                                       "2025-02-01", "community-mental-health", "finding", "NI", "a" * 64,
                                       "CC0-1.0")):
            name = f"issue-{index}"
            self.drafts.submit(name, ["Box"], alter=(index, other))
            with self.subTest(index=index), self.assertRaisesRegex(ValueError, "exact assignment"):
                self.check(name)

    def test_reviewer_declaration_identifies_the_panel_and_each_vote(self):
        self.drafts.submit("batch", ["Box", "Ball"])
        for index, other in enumerate(("other", "f" * 64, "draft-0002", "reviewer-b", "other", "hold", "rights")):
            self.drafts.votes("batch", "reviewer-a", index=0, alter=(index, other))
            with self.subTest(index=index), self.assertRaisesRegex(ValueError, "exact assignment"):
                self.check()
        first = self.drafts.votes("batch", "reviewer-a", index=0)[0]["evidence_sha256"]
        self.drafts.votes("batch", "reviewer-a", index=1, record=first)
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.check()

    def test_work_and_review_dates_including_a_later_withdrawal_and_a_dispute(self):
        self.drafts.submit("batch", ["Box", None], freeze=False)
        path = self.folder / "authors.tsv"
        rows = forms.read(path, authoring.AUTHOR)
        rows[1]["date"] = "2025-02-05"
        replace(path, authoring.AUTHOR, rows)
        authoring.run(self.root, "freeze", "batch")
        for stamp in ("", "20250204", "2025-02-04", str(date.today() + timedelta(days=1))):
            self.drafts.votes("batch", "reviewer-a", stamp=stamp)
            with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                self.check()
        self.drafts.votes("batch", "reviewer-a", stamp="2025-02-07")
        self.drafts.votes("batch", "reviewer-b", stamp="2025-02-05", decision="exclude", reason="unsuitable")
        self.assertEqual(self.check()["states"], {"needs_adjudication": 1})
        self.drafts.votes("batch", "adjudicator", stamp="2025-02-06")
        with self.assertRaisesRegex(ValueError, "predates"):
            self.check()
        self.drafts.votes("batch", "adjudicator", stamp="2025-02-07")
        try:
            agreed = self.check()
        except ValueError as exc:
            self.fail(f"adjudication later on the same day is permitted: {exc}")
        self.assertEqual(agreed["archived_documents"], 5)
        late = self.drafts.store(["brief", "en-GB", "2025-02-03"])
        self.drafts.submit("late", ["Box"], brief=late)
        with self.assertRaisesRegex(ValueError, "predates"):
            self.check("late")

    def test_validate_brief_even_if_every_slot_was_withdrawn(self):
        for n, (header, notes) in enumerate([
            (["brief", "en", "2025-02-02"], b"Notes"),
            (["brief", "en-GB", "2025-02-02\r"], b"Notes"),
            (["brief", "en-GB", "2025-02-02"], b"  \t"),
            (["brief", "en-GB", "2025-02-02"], " \u200b \r\n".encode()),
            (["brief", "en-GB", "2025-02-02"], b"Notes\0"),
            (["brief", "en-GB", "2025-02-02"], b"a" * 65536),
            (["brief", "en-GB", "2025-02-02"], b"\xff"),
        ]):
            name = f"invalid-{n}"
            self.drafts.submit(name, [None], brief=self.drafts.store(header, notes))
            with self.subTest(n=n), self.assertRaises(ValueError):
                self.check(name)
        self.drafts.submit("withdrawals", [None])
        self.assertEqual(self.check("withdrawals")["archived_documents"], 1)

    def test_missing_or_changed_records_are_not_silently_accepted_on_replay(self):
        self.drafts.complete("batch", ["Box"])
        fingerprint = self.check()["inputs_sha256"]
        docs = list(self.archive.iterdir())
        self.assertEqual(len(docs), 4)
        for path in docs:
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            with self.assertRaisesRegex(ValueError, "changed evidence"):
                self.check(expect=fingerprint)
            path.unlink()
            with self.assertRaisesRegex(ValueError, "missing"):
                self.check(expect=fingerprint)
            path.write_bytes(original)
        self.assertEqual(self.check(expect=fingerprint)["inputs_sha256"], fingerprint)

    def test_archive_and_signed_record_must_be_real_files(self):
        self.drafts.complete("batch", ["Box"])
        redirected = self.root / "redirected"
        redirected.symlink_to(self.archive, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "archive"):
            authoring.run(self.root, "check", "batch", archive=redirected)
        brief = self.archive / self.drafts.brief
        signed = brief.rename(self.root / "elsewhere")
        brief.symlink_to(signed)
        with self.assertRaisesRegex(ValueError, "evidence document"):
            self.check()

    def test_recheck_snapshot_after_reading_records(self):
        self.drafts.complete("batch", ["Box"])
        with patch.object(gaps, "load_snapshot", side_effect=[{"concepts": []}, {"concepts": [], "schema": 2}]):
            with self.assertRaisesRegex(ValueError, "snapshot changed"):
                self.check(route="bad")
        self.assertFalse((self.folder / "panel/bad").exists())

    def test_changes_before_freeze_and_during_archive_check_stop_routing(self):
        self.drafts.submit("batch", ["Box"], freeze=False)
        text = self.folder / "text/draft-0001.txt"
        original = text.read_bytes()

        def change(_):
            text.write_bytes(original + b" ")
            return {"concepts": []}

        with patch.object(gaps, "load_snapshot", side_effect=change), self.assertRaisesRegex(ValueError, "changed"):
            authoring.run(self.root, "freeze", "batch")
        self.assertFalse((self.folder / "panel").exists())
        text.write_bytes(original)
        authoring.run(self.root, "freeze", "batch")
        read = evidence.Archive.record
        for path in (text, self.archive / self.drafts.brief, self.folder / "text/unexpected"):
            before = path.read_bytes() if path.exists() else None

            def edit(*args, **opts):
                result = read(*args, **opts)
                if not opts.get("dated"):
                    path.write_bytes(b"changed")
                return result

            with patch.object(evidence.Archive, "record", edit), self.assertRaisesRegex(ValueError, "changed|unexpected"):
                self.check(route="bad")
            self.assertFalse((self.folder / "panel/bad").exists())
            if before is None:
                path.unlink()
            else:
                path.write_bytes(before)

    def test_options_never_turn_an_unverified_round_into_an_archive_replay(self):
        for action, opts in (("init", {"count": 1, "archive": self.archive}), ("freeze", {"archive": self.archive}),
                             ("check", {"expect": "a" * 64}), ("init", {"count": 1, "route": "x"})):
            with self.subTest(action=action), self.assertRaisesRegex(ValueError, "check only"):
                authoring.run(self.root, action, "batch", **opts)
        self.assertFalse(self.folder.exists())
