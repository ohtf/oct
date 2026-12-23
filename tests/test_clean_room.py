# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H2/H3: exercise commissioning with synthetic paperwork and non-clinical drafts only."""

import argparse
import csv
import json
import unittest
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from tests.commission_fixtures import Commission
from tests.draft_fixtures import Drafts, replace, sha
from tools.pilot import authoring, clean_room, commission as c, draft_review, forms, gaps, releases, sources


class CleanRoom(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.drafts = Drafts(self.root)
        self.archive = self.drafts.archive
        self.room = Commission(self.drafts)
        self.folder = self.room.folder
        self.packs = self.folder / "packets"
        self.enterContext(patch.object(sources, "harvest", side_effect=AssertionError("source access")))
        self.snapshot = self.enterContext(patch.object(gaps, "load_snapshot", return_value={"concepts": []}))

    def verify(self):
        return self.room.stage("verify", "--issue", self.room.issued)

    def review(self, pins, *, rooms=None, action="prepare", **kwargs):
        return draft_review.run(self.root, action, "checks", pins, self.archive, "2025-02-07", rooms=rooms, **kwargs)

    def ready(self, *rooms, expect=None):
        args = []
        for room in rooms:
            args.extend(("--room", *room.ref))
            for name in room.batches:
                args.extend(("--batch", name))
        return self.room.stage("ready", *args, *([] if expect is None else ["--expect", expect]))

    def test_only_the_brief_and_own_blank_slots_reach_each_packet(self):
        self.room.start()
        (self.root / "unrelated").write_text("Keep outside")
        self.room.plan()
        raw = (self.packs / "plan.json").read_bytes()
        self.assertEqual(sha(raw), self.room.digest)
        self.assertEqual(set(json.loads(raw)["forms"]), set(c.INPUTS))
        packets = self.room.packets()
        self.assertEqual([p["person"] for p in packets], ["writer-one", "writer-two"])
        for i, row in enumerate(packets, 1):
            path = self.packs / row["file"]
            self.assertEqual(path.name, f"writer-{i:04}.zip")
            self.assertEqual(sha(path.read_bytes()), row["packet_sha256"])
            key = f"draft-{i:04}"
            with ZipFile(path) as packet:
                self.assertEqual(packet.namelist(), [
                    "brief.txt", "one/authors.tsv", f"one/text/{key}.txt",
                    "two/authors.tsv", f"two/text/{key}.txt",
                ])
                self.assertEqual(sha(packet.read("brief.txt")), self.drafts.brief)
                for batch in self.room.batches:
                    self.assertEqual(packet.read(f"{batch}/text/{key}.txt"), b"")
                    lines = packet.read(f"{batch}/authors.tsv").decode().splitlines()
                    rows = list(csv.reader(lines, delimiter="\t"))
                    self.assertEqual(rows, [list(authoring.AUTHOR), [key, row["person"], *([""] * 10)]])
                for item in packet.infolist():
                    self.assertEqual(item.date_time, (1980, 1, 1, 0, 0, 0))
                    self.assertEqual(item.external_attr >> 16, 0o100600)
            for secret in (b"other-team", b"Keep outside", b"monitor", b"planner", b"keeper",
                           packets[i % 2]["person"].encode(), self.room.boundary.encode()):
                self.assertNotIn(secret, path.read_bytes())
        self.room.issue()
        self.assertEqual(self.verify()["issue_sha256"], sha((self.folder / "issue.json").read_bytes()))
        self.snapshot.assert_not_called()
        self.assertFalse((self.root / "terms").exists())

    def test_check_audit_and_replay_before_panel_and_cross_batch_review(self):
        self.room.deliver()
        self.room.returns()
        pending = self.room.check()
        self.assertEqual(pending["state"], "awaiting_audit")
        self.assertEqual(pending["archived_documents"], 18)
        result = self.room.close()
        self.assertEqual(result["state"], "records_checked")
        self.assertEqual(result["archived_documents"], 19)
        self.assertEqual(result["additional_seconds"], {"active_seconds": 550, "rework_seconds": 50, "wait_seconds": 4500})
        self.assertAlmostEqual(result["additional_person_hours"], 1 / 6)
        self.assertEqual([result[k] for k in ("writers", "batches", "slots", "submitted")], [2, 2, 4, 2])
        self.assertEqual(result["inputs_sha256"], pending["inputs_sha256"])
        self.snapshot.assert_not_called()
        pins = self.room.panel()
        panel = json.loads((self.root / "one/panel/manifest.json").read_bytes())
        self.assertEqual(panel["audit_sha256"], self.room.audit)
        rooms = [self.room.ref]
        status = self.review(pins, rooms=rooms)
        manifest = json.loads((self.root / "checks/manifest.json").read_bytes())
        self.assertEqual(manifest.get("commissions"), [{
            "room": self.room.name, "issue_sha256": self.room.issued,
            "inputs_sha256": self.room.inputs, "audit_sha256": self.room.audit,
        }])
        self.assertEqual(status["commissions_checked"], 1)
        self.assertEqual(status["pairs_by_kind"], {"across_batches": 1})
        self.assertEqual(status["commission_person_hours"], 1 / 6)
        final = self.review(pins, rooms=rooms, action="check")
        self.assertEqual(final["draft_states"], {"incomplete": 2})
        self.assertEqual(final["additional_person_hours"], 0)
        self.assertEqual(final, self.review(pins[::-1], rooms=rooms, action="check", expect=final["inputs_sha256"]))
        for secret in ("writer-one", "other-team", "monitor", "Green box", "Private fixture",
                       self.room.audit, self.room.boundary, "draft-0001"):
            self.assertNotIn(secret, json.dumps([result, final]))
        with self.assertRaisesRegex(ValueError, "before the panel"):
            self.room.check()
        self.assertEqual(self.room.check("--expect", self.room.inputs, "--audit", self.room.audit), result)

    def test_all_withdrawn_still_need_complete_signed_returns(self):
        self.room.deliver()
        self.room.returns(withdrawals=True)
        result = self.room.close()
        self.assertEqual((result["submitted"], result["slots"], result["archived_documents"]), (0, 4, 17))
        pins = self.room.panel()
        outcome = self.review(pins, rooms=[self.room.ref])
        self.assertEqual(outcome["evidence_checks"], {"brief": 1, "batch": 2})
        self.assertEqual(outcome["pairs"], 0)
        self.room.edit("sessions.tsv", c.SESSION, 1, status="")
        with self.assertRaisesRegex(ValueError, "every writer"):
            self.room.pin("one")

    def test_no_legacy_panel_or_cross_batch_shortcut_for_registered_work(self):
        self.room.deliver()
        self.room.returns()
        self.room.close()
        with self.assertRaisesRegex(ValueError, "--room"):
            authoring.run(self.root, "freeze", "one")
        with self.assertRaisesRegex(ValueError, "--archive"):
            authoring.run(self.root, "freeze", "one", room=self.room.ref)
        self.assertFalse((self.root / "one/panel").exists())
        self.snapshot.assert_not_called()
        pins = self.room.panel()
        with self.assertRaisesRegex(ValueError, "registered batches"):
            self.review(pins)
        with self.assertRaisesRegex(ValueError, "all commissioned batches"):
            self.review(pins[:1], rooms=[self.room.ref])
        with self.assertRaisesRegex(ValueError, "two commissions"):
            self.review(pins, rooms=[self.room.ref, self.room.ref])
        with self.assertRaisesRegex(ValueError, "registered batches"):
            authoring.run(self.root, "check", "two", archive=self.archive)
        self.assertFalse((self.root / "checks").exists())

    def test_cli_never_silently_falls_back_to_standalone_forms(self):
        parser = argparse.ArgumentParser()
        commands = parser.add_subparsers(required=True)
        authoring.register(commands)
        draft_review.register(commands)
        self.room.deliver()
        self.room.returns()
        self.room.close()

        def run(*args):
            ns = parser.parse_args(args)
            with patch.object(releases, "workspace", return_value=self.root):
                return ns.run(ns)

        for flags in [("--unregistered-fixture",), ("--unregistered-fixture", "--room", *self.room.ref)]:
            with self.assertRaisesRegex(ValueError, "--room"):
                run("authoring", "freeze", "one", *flags)
        (self.root / "one/commission.json").unlink()
        with self.assertRaisesRegex(ValueError, "explicitly"):
            run("authoring", "freeze", "one")
        self.assertFalse((self.root / "one/panel").exists())
        self.snapshot.assert_not_called()
        self.drafts.submit("legacy", ["Blue box"], freeze=False)
        result = run("authoring", "freeze", "legacy", "--unregistered-fixture")
        self.assertIs(result["commission_checked"], False)
        with patch("sys.stderr", new_callable=StringIO) as err, self.assertRaises(SystemExit) as exc:
            run("draft-review", "prepare", "older", "--archive", str(self.archive),
                "--batch", "legacy", "0" * 64, "--prepared", "2025-02-07")
        self.assertEqual(exc.exception.code, 2)
        self.assertIn("--unregistered-fixture", err.getvalue())
        self.assertFalse((self.root / "older").exists())

    def test_no_nonblank_batch_or_overlapping_registration(self):
        self.drafts.submit("old", ["Green box"], freeze=False)
        with self.assertRaisesRegex(ValueError, "blank"):
            c.initialise(self.root, "unused", ["old"], self.room.boundary)
        self.assertFalse((self.root / "unused").exists())
        self.room.start()
        with self.assertRaisesRegex(ValueError, "blank"):
            c.initialise(self.root, "overlap", ["one"], self.room.boundary)
        for target in ["two/text/draft-0001.txt", "two/secret"]:
            file = self.root / target
            file.write_text("Unissued note")
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, "blank"):
                self.room.plan()
            if "text/" in target:
                file.write_bytes(b"")
            else:
                file.unlink()
        self.room.edit("../one/authors.tsv", authoring.AUTHOR, 0, person="assigned")
        with self.assertRaisesRegex(ValueError, "blank author"):
            self.room.plan()
        self.assertFalse(self.packs.exists())

    def test_register_exact_scope_and_one_commission_per_batch(self):
        authoring.initialise(self.root, "fresh", 1)
        replace(self.root / "fresh/brief.tsv", authoring.BRIEF,
                [{"slots": "1", "language": "en-GB", "brief_sha256": self.drafts.brief}])
        with self.assertRaises((ValueError, OSError)):
            c.initialise(self.root, "new", ["fresh", "fresh"], self.room.boundary)
        self.assertFalse((self.root / "new").exists())
        self.assertFalse((self.root / "fresh/commission.json").exists())
        self.room.start()
        for names in ([], ["one", "one"], ["../one"], ["one", "two"] * 51):
            with self.subTest(names=names[:2]), self.assertRaises(ValueError):
                c.initialise(self.root, "new", names, self.room.boundary)
        with self.assertRaises(ValueError):
            c.initialise(self.root, "new", ["one"], "not-a-digest")
        path = self.folder / "batches.tsv"
        rows = forms.read(path, c.BATCH)
        replace(path, c.BATCH, rows[:1])
        with self.assertRaisesRegex(ValueError, "registration"):
            self.room.plan()
        replace(path, c.BATCH, rows)
        self.room.edit("../two/brief.tsv", authoring.BRIEF, 0, brief_sha256=self.room.boundary)
        with self.assertRaisesRegex(ValueError, "common human brief"):
            self.room.plan()
        self.assertFalse(self.packs.exists())

    def test_only_declared_writers_without_specific_or_uncertain_exposure(self):
        self.room.start()
        path = self.folder / "people.tsv"
        rows = forms.read(path, c.PERSON)
        for index, changes, message in (
            (0, {"role": "auditor"}, "one person"),
            (4, {"person": "other-team"}, "distinct alias"),
            (2, {"person": "Bad"}, "alias"),
            (3, {"exposure": "specific"}, "hold"),
            (4, {"exposure": ""}, "hold"),
            (0, {"exposure": "unknown"}, "hold"),
            (3, {"exposure": "none"}, "exact assignment"),
            (5, {"person": "outsider"}, "exact cited"),
            (5, {"exposure": "none"}, "only an alias"),
            (2, {"role": "writer"}, "commissioner"),
        ):
            replace(path, c.PERSON, rows)
            self.room.edit(path.name, c.PERSON, index, **changes)
            with self.subTest(index=index, changes=changes), self.assertRaisesRegex(ValueError, message):
                self.room.plan()
        replace(path, c.PERSON, rows)
        for who in ("", "unlisted", "monitor", "other-team"):
            self.room.edit("assignments.tsv", c.SLOT, 0, person=who)
            with self.subTest(who=who), self.assertRaisesRegex(ValueError, "declared writer"):
                self.room.plan()
            self.assertFalse(self.packs.exists())

    def test_declarations_bind_the_boundary_and_date_of_the_brief(self):
        self.room.start()
        for day in ("2025-01-19", "2025-02-02", "2025-02-29"):
            ref = self.drafts.store(["disclosure", "room", self.room.boundary, "auditor", "monitor", "none", day])
            self.room.edit("people.tsv", c.PERSON, 1, declaration_sha256=ref)
            with self.subTest(day=day), self.assertRaisesRegex(ValueError, "declare|actual date"):
                self.room.plan()
        self.assertFalse(self.packs.exists())

    def test_limits_before_issue(self):
        room = Commission(self.drafts, slots=126)
        room.start()
        with self.assertRaisesRegex(ValueError, "125"):
            room.plan()
        self.assertFalse(self.packs.exists())
        other = Commission(self.drafts, name="large", batches=("red", "blue", "grey"), slots=334)
        with self.assertRaisesRegex(ValueError, "1,000 slots"):
            other.start()
        self.assertFalse(other.folder.exists())

    def test_separate_archive_even_for_blank_work(self):
        self.room.start()
        for folder in (self.root, self.folder, self.folder / "archive", self.root / "one/text"):
            with self.subTest(path=folder.name), self.assertRaisesRegex(ValueError, "archive separate"):
                c.prepare(self.folder, folder, create=True, blank=True)
        self.assertFalse(self.packs.exists())

    def test_packet_and_issue_replay_never_replace_an_earlier_record(self):
        self.room.start()
        self.room.plan()
        with self.assertRaises(FileExistsError):
            self.room.plan()
        with self.assertRaisesRegex(ValueError, "retained fingerprint"):
            self.room.stage("issue", "--plan", "0" * 64)
        pack = self.packs / "writer-0002.zip"
        original = pack.read_bytes()
        for target in (pack, self.packs / "writer-0003.zip"):
            target.write_bytes(original + b"\n")
            with self.subTest(target=target.name), self.assertRaisesRegex(ValueError, "packets"):
                self.room.issue()
            target.unlink()
            pack.write_bytes(original)
        self.assertFalse((self.folder / "sessions.tsv").exists())
        self.room.issue()
        with self.assertRaisesRegex(ValueError, "preserve"):
            self.room.issue()
        with self.assertRaisesRegex(ValueError, "issue differs"):
            self.room.stage("verify", "--issue", "0" * 64)
        (self.folder / "issue.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "issue record"):
            self.verify()

    def test_approvals_are_separate_ordered_and_bound_to_plan_and_role(self):
        self.room.start()
        self.room.plan()
        for role, actor, digest, day in (
            ("commissioner", "planner", self.room.digest, "2025-02-02"),
            ("commissioner", "planner", self.room.digest, "2025-01-31"),
            ("auditor", "planner", self.room.digest, "2025-02-01"),
            ("commissioner", "planner", self.drafts.brief, "2025-02-01"),
        ):
            ref = self.drafts.store(["issue", "room", digest, role, actor, day])
            self.room.edit("approvals.tsv", c.APPROVAL, 0, record_sha256=ref)
            with self.subTest(day=day, role=role), self.assertRaisesRegex(ValueError, "predates|exact assignment"):
                self.room.issue()
        self.assertFalse((self.folder / "sessions.tsv").exists())

    def test_holds_block_every_stage_without_reading_submissions(self):
        self.room.deliver()
        self.room.edit("sessions.tsv", c.SESSION, 1, status="unrecognised")
        with self.assertRaisesRegex(ValueError, "unrecognised"):
            self.verify()
        self.room.edit("sessions.tsv", c.SESSION, 1, status="hold")
        with patch.object(authoring, "intake", side_effect=AssertionError("reads draft")):
            for run in (self.verify, self.room.check):
                with self.assertRaisesRegex(ValueError, "isolate"):
                    run()
        self.assertEqual(self.room.stage("hold")["state"], "hold")
        self.room.edit("sessions.tsv", c.SESSION, 1, status="")
        with self.assertRaisesRegex(ValueError, "isolate"):
            self.verify()
        with self.assertRaises(FileExistsError):
            self.room.stage("hold")

    def test_no_late_authoring_or_duplicate_review_after_a_hold(self):
        self.room.deliver()
        self.room.returns()
        self.room.close()
        pins = self.room.panel()
        self.review(pins, rooms=[self.room.ref])
        self.room.stage("hold")
        with self.assertRaisesRegex(ValueError, "isolate"):
            self.room.pin("one")
        with self.assertRaisesRegex(ValueError, "isolate"):
            self.review(pins, rooms=[self.room.ref], action="check", route="late")
        self.assertFalse((self.root / "checks/late").exists())

    def test_exact_return_includes_withdrawn_slots_and_times(self):
        self.room.deliver()
        self.room.returns()
        path = self.root / "two/authors.tsv"
        rows = forms.read(path, authoring.AUTHOR)
        for changes, error in [({"person": "writer-one"}, "assigned writer"),
                               ({"date": "2025-02-03"}, "access dates"),
                               ({"active_seconds": "310"}, "exact cited"),
                               ({"nation": "NI"}, "exact cited")]:
            replace(path, authoring.AUTHOR, rows)
            self.room.edit("../two/authors.tsv", authoring.AUTHOR, 1, **changes)
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, error):
                self.room.check()
        replace(path, authoring.AUTHOR, rows)
        self.room.edit("../one/authors.tsv", authoring.AUTHOR, 0, evidence_sha256=self.room.boundary)
        with self.assertRaisesRegex(ValueError, "distinct original"):
            self.room.check()

    def test_every_writer_needs_a_distinct_log_and_return_and_access_review(self):
        self.room.deliver()
        self.room.returns()
        path = self.folder / "sessions.tsv"
        rows = forms.read(path, c.SESSION)
        for key in ("log_sha256", "return_sha256", "access_sha256", "packet_sha256"):
            replace(path, c.SESSION, rows)
            self.room.edit(path.name, c.SESSION, 1, **{key: rows[0][key]})
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "distinct original|assignment"):
                self.room.check()
        replace(path, c.SESSION, rows)
        for key, day in [("opened", "2025-01-31"), ("opened", "2025-02-03"), ("closed", "2025-01-30")]:
            replace(path, c.SESSION, rows)
            self.room.edit(path.name, c.SESSION, 0, **{key: day})
            with self.subTest(day=day), self.assertRaisesRegex(ValueError, "access must"):
                self.room.check()
        replace(path, c.SESSION, rows)
        # A withdrawn draft already reserves the digest of the empty file.
        for size, error in ((clean_room.MAX_LOG + 1, "oversized"), (0, "empty|distinct original")):
            raw = b"x" * size
            ref = sha(raw)
            (self.archive / ref).write_bytes(raw)
            self.room.edit(path.name, c.SESSION, 0, log_sha256=ref)
            with self.subTest(size=size), self.assertRaisesRegex(ValueError, error):
                self.room.check()
        replace(path, c.SESSION, rows)
        log = self.archive / rows[0]["log_sha256"]
        data = log.read_bytes()
        log.unlink()
        real = self.root / "copy"
        real.write_bytes(data)
        log.symlink_to(real)
        with self.assertRaisesRegex(ValueError, "evidence document"):
            self.room.check()

    def test_chronology_of_return_access_review_and_audit(self):
        self.room.deliver()
        self.room.returns()
        path = self.folder / "sessions.tsv"
        rows = forms.read(path, c.SESSION)
        row = rows[0]
        for returned, checked in [("2025-02-01", "2025-02-03"), ("2025-02-03", "2025-02-02")]:
            raw = (self.archive / row["return_sha256"]).read_bytes()
            body = raw.partition(b"\n")[2]
            fields = [self.room.issued, row["person"], row["packet_sha256"], row["opened"], row["closed"]]
            sent = self.drafts.store(["return", *fields, returned], body)
            verified = self.drafts.store(["access", *fields, row["log_sha256"], sent, "keeper", checked])
            self.room.edit(path.name, c.SESSION, 0, return_sha256=sent, access_sha256=verified)
            with self.subTest(returned=returned), self.assertRaisesRegex(ValueError, "follow closure"):
                self.room.check()
        replace(path, c.SESSION, rows)
        pin = self.room.check()["inputs_sha256"]
        for date, auditor, digest, message in (
            ("2025-02-02", "monitor", pin, "audit predates"),
            ("2025-02-04", "keeper", pin, "exact assignment"),
            ("2025-02-04", "monitor", self.room.issued, "exact assignment"),
        ):
            audit = self.drafts.store(["audit", "room", digest, auditor, "recorded", date])
            with self.subTest(date=date, auditor=auditor), self.assertRaisesRegex(ValueError, message):
                self.room.check("--expect", pin, "--audit", audit)
        with self.assertRaisesRegex(ValueError, "--expect"):
            self.room.check("--audit", audit)

    def test_pinned_return_detects_changes_to_effort_records_and_new_files(self):
        self.room.deliver()
        self.room.returns()
        self.room.close()
        original = clean_room.audited(self.root, self.archive, self.room.ref)
        extra = self.root / "one/text/extra"
        extra.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "unexpected files"):
            original.check()
        extra.unlink()
        self.room.edit("effort.tsv", c.EFFORT, 1, active_seconds="200")
        with self.assertRaisesRegex(ValueError, "retained fingerprint"):
            self.room.check("--expect", self.room.inputs)
        with self.assertRaisesRegex(ValueError, "changed"):
            original.check()
        self.room.edit("effort.tsv", c.EFFORT, 1, active_seconds="0")
        with self.assertRaisesRegex(ValueError, "whole seconds"):
            self.room.check()
        (self.archive / self.room.audit).write_bytes(b"updated")
        with self.assertRaisesRegex(ValueError, "evidence document"):
            original.check()

    def test_first_panel_must_be_independent_and_follow_the_audit(self):
        self.room.deliver()
        self.room.returns()
        self.room.close()
        self.room.panel()
        for person, day, error in (("other-team", "2025-02-05", "outside teams"),
                                   ("keeper", "2025-02-05", "outside teams"),
                                   ("panel-member", "2025-02-03", "predates")):
            self.drafts.votes("two", "reviewer-a", person=person, stamp=day)
            with self.subTest(person=person), self.assertRaisesRegex(ValueError, error):
                self.room.pin("two")

    def test_additional_reviewers_exclude_whole_roster_and_outside_teams(self):
        self.room.deliver()
        self.room.returns()
        self.room.close()
        pins = self.room.panel()
        self.review(pins, rooms=[self.room.ref])
        path = self.root / "checks/evidence.tsv"
        rows = forms.read(path, draft_review.FIELDS)
        for who in ("other-team", "keeper", "monitor", "planner"):
            row = rows[0]
            row.update(person=who, decision="recorded", reason="checked", reviewed="2025-02-07",
                       active_seconds="45", rework_seconds="0", wait_seconds="0")
            row["review_sha256"] = self.drafts.store([row[k] for k in draft_review.FIXED + draft_review.DECISION])
            replace(path, draft_review.FIELDS, rows)
            with self.subTest(who=who), self.assertRaisesRegex(ValueError, "separate writers"):
                self.review(pins, rooms=[self.room.ref], action="check")

    def test_two_commissions_can_share_a_brief_but_cannot_switch_roles(self):
        rooms, pins = [], []
        other = Commission(self.drafts, "more", ("three",))
        conflict = Commission(self.drafts, "conflict", ("four",), lead="writer-one")
        for room in (self.room, other, conflict):
            room.deliver(first="writer-three" if room.name == "conflict" else "writer-one")
            room.returns()
            room.close()
            rooms.append(room.ref)
        with self.assertRaisesRegex(ValueError, "roles separate"):
            self.ready(self.room, other, conflict)
        before = self.ready(self.room, other)
        self.assertEqual(before["latest_audit"], "2025-02-04")
        self.assertEqual((before["commissions"], before["batches"], before["slots"], before["submitted"]), (2, 3, 6, 3))
        self.snapshot.assert_not_called()
        digest = before["round_sha256"]
        for room in (self.room, other, conflict):
            pins.extend(room.panel())
        with self.assertRaisesRegex(ValueError, "before starting any panel"):
            self.ready(self.room, other)
        self.assertEqual(self.ready(other, self.room, expect=digest), before)
        with self.assertRaisesRegex(ValueError, "round differs"):
            self.ready(self.room, expect=digest)
        with self.assertRaisesRegex(ValueError, "roles separate"):
            self.review(pins, rooms=rooms)
        with self.assertRaisesRegex(ValueError, "--round"):
            self.review(pins[:-1], rooms=rooms[:-1])
        with self.assertRaisesRegex(ValueError, "round differs"):
            self.review(pins[:2], rooms=[self.room.ref], round_sha256=digest)
        self.assertFalse((self.root / "checks").exists())
        summary = self.review(pins[:-1], rooms=rooms[1::-1], round_sha256=digest)
        self.assertEqual(summary["commissions_checked"], 2)
        self.assertEqual(summary["evidence_checks"], {"brief": 1, "batch": 3, "draft": 3})
        self.assertEqual(summary["commission_person_hours"], 1 / 3)
        self.assertEqual(summary["pairs_by_kind"], {"across_batches": 3})
        self.assertEqual(self.review(pins[:-1], rooms=rooms[:-1], action="check",
                                    round_sha256=digest)["commissions_checked"], 2)

    def test_no_log_can_reuse_the_working_files_of_another_commission(self):
        self.room.deliver()
        self.room.returns()
        self.room.close()
        raw = (self.root / "one/text/draft-0001.txt").read_bytes()
        (self.archive / sha(raw)).write_bytes(raw)
        other = Commission(self.drafts, "more", ("three",))
        other.deliver()
        other.returns(first_log=sha(raw))
        other.close()
        with self.assertRaisesRegex(ValueError, "another batch"):
            self.ready(other, self.room)
        self.snapshot.assert_not_called()

    def test_joint_review_rejects_a_panel_start_before_the_last_audit(self):
        other = Commission(self.drafts, "more", ("three",))
        for room in (self.room, other):
            room.deliver()
            room.returns()
            room.close()
        other.audit = self.drafts.store(["audit", other.name, other.inputs, "monitor", "recorded", "2025-02-06"])
        other.ref = other.name, other.issued, other.inputs, other.audit
        joint = self.ready(self.room, other)
        self.assertEqual(joint["latest_audit"], "2025-02-06")
        pins = self.room.panel()
        authoring.run(self.root, "freeze", "three", archive=self.archive, room=other.ref)
        for role in ("reviewer-a", "reviewer-b"):
            self.drafts.votes("three", role, stamp="2025-02-06")
        pins.append(other.pin("three"))
        with self.assertRaisesRegex(ValueError, "predates"):
            self.review(pins, rooms=[self.room.ref, other.ref], round_sha256=joint["round_sha256"])
        self.assertFalse((self.root / "checks").exists())

    def test_no_access_log_reuse_between_commissions(self):
        rooms, pins = [], []
        for room in (self.room, Commission(self.drafts, "more", ("three",))):
            room.deliver()
            room.returns(log_room=self.room.name)
            room.close()
            pins.extend(room.panel())
            rooms.append(room.ref)
        with self.assertRaisesRegex(ValueError, "shared across commissions"):
            self.review(pins, rooms=rooms)

    def test_interruption_during_comparison_blocks_output(self):
        self.room.deliver()
        self.room.returns()
        self.room.close()
        pins = self.room.panel()
        with patch.object(draft_review, "screen", side_effect=lambda *_: self.room.stage("hold") and []):
            with self.assertRaisesRegex(ValueError, "isolate"):
                self.review(pins, rooms=[self.room.ref])
        self.assertFalse((self.root / "checks").exists())

    def test_recheck_archive_and_issue_files_before_returning_a_result(self):
        self.room.deliver()
        self.room.returns()
        self.room.close()
        for path in (self.archive / self.room.audit, self.packs / "writer-0002.zip",
                     self.folder / "approvals.tsv", self.root / "one/commission.json"):
            record = clean_room.audited(self.root, self.archive, self.room.ref)
            raw = path.read_bytes()
            path.write_bytes(raw + b"\n")
            with self.subTest(path=path.name), self.assertRaises(ValueError):
                record.check()
            path.write_bytes(raw)
        frozen = clean_room.audited(self.root, self.archive, self.room.ref)
        self.room.edit("../two/authors.tsv", authoring.AUTHOR, 1, rework_seconds="300")
        with self.assertRaisesRegex(ValueError, "audited return"):
            authoring.read_batch(self.root / "two", freeze=True, receipt=frozen.receipt("two"))
        self.snapshot.assert_not_called()
        self.assertFalse((self.root / "two/panel").exists())
