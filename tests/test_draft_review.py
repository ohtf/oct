# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H1/H2: separate original authorship, evidence and duplicate reviews."""

import json
import unittest
from dataclasses import replace as changed
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import call, patch

from tests.draft_fixtures import Drafts, replace, sha
from tools.pilot import authoring, draft_review as dr, forms, gaps, releases, sources

SNAPSHOT = {"concepts": [
    {"identifier": "aaaaaa", "active": False, "descriptions": {"en-GB": ["Box green", "GREEN BOX"]}},
    {"identifier": "bbbbbb", "active": True, "descriptions": {"en-GB": ["Striped", "Tag blue"]}},
    {"identifier": "cccccc", "active": True, "descriptions": {"en": ["Stripe"]}},
]}


class OriginalReview(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.drafts = Drafts(self.root)
        self.folder = self.root / "round"
        self.archive = self.drafts.archive
        self.pins = []
        self.enterContext(patch.object(gaps, "load_snapshot", return_value=SNAPSHOT))
        self.harvest = self.enterContext(patch.object(sources, "harvest", side_effect=AssertionError("source access")))

    def pin(self, name):
        result = authoring.run(self.root, "check", name, archive=self.archive)
        self.pins.append((name, result["inputs_sha256"]))

    def batch(self, name="one", texts=("Box",), **kwargs):
        self.drafts.complete(name, texts, **kwargs)
        self.pin(name)

    def run_review(self, action="check", name="round", *, prepared="2025-02-05", pins=None, **options):
        return dr.run(self.root, action, name, self.pins if pins is None else pins, self.archive, prepared, **options)

    def vote(self, role="evidence", index=None, *, alter=None, notes=b"Private decision\n", **changes):
        path = self.folder / (role + ".tsv")
        rows = forms.read(path, dr.FIELDS, limit=dr.FORM_LIMIT)
        for i, row in enumerate(rows):
            if index is not None and i != index:
                continue
            choice, reason = ("recorded", "checked") if role == "evidence" else ("different_meanings", "compared")
            row.update(person="extra-" + role, reviewed="2025-02-06", decision=choice, reason=reason,
                       active_seconds="60", rework_seconds="15", wait_seconds="800")
            row.update(changes)
            header = [row[k] for k in dr.FIXED + dr.DECISION]
            if alter:
                header[alter[0]] = alter[1]
            if "review_sha256" not in changes:
                row["review_sha256"] = self.drafts.store(header, notes)
        replace(path, dr.FIELDS, rows)
        return rows

    def test_all_neighbours_and_cross_batch_keys_preserve_every_private_original(self):
        self.batch("two", ["blue tag", "Red", "STRIPE", "Green box"])
        self.batch("one", ["Tag blue", "blue\u00a0tag", None, "Stripe", "Black"])
        before = {f: f.read_bytes() for f in self.root.rglob("*") if f.is_file()}
        result = self.run_review("prepare")
        self.assertEqual((result["batches"], result["commissioned"], result["submitted"]), (2, 9, 8))
        self.assertEqual(result["original_documents"], 25)
        self.assertEqual(result["evidence_checks"], {"brief": 1, "batch": 2, "draft": 8})
        self.assertEqual(result["candidate_rows_compared"], 0)
        self.assertEqual(result["pairs"], 8)
        self.assertEqual(result["pairs_by_kind"], {"within_batch": 1, "across_batches": 3, "oct": 4})
        self.assertEqual(result["pairs_by_match"], {"spelling": 4, "reordered": 4})
        manifest = (self.folder / "manifest.json").read_bytes()
        doc = json.loads(manifest)
        self.assertEqual([item["name"] for item in doc["batches"]], ["one", "two"])
        self.assertEqual([item["inputs_sha256"] for item in doc["batches"]], [p[1] for p in self.pins[::-1]])
        self.assertEqual(doc["prepared"], "2025-02-05")
        self.assertEqual(doc["latest_record"], "2025-02-03")
        self.assertIsNone(doc["candidate_pools"])
        self.assertEqual([(p["left"], p["right"], p["match"], p.get("active")) for p in doc["pairs"]], [
            ("draft:one:draft-0001", "draft:one:draft-0002", "reordered", None),
            ("draft:one:draft-0001", "draft:two:draft-0001", "reordered", None),
            ("draft:one:draft-0001", "oct:bbbbbb", "spelling", True),
            ("draft:one:draft-0002", "draft:two:draft-0001", "spelling", None),
            ("draft:one:draft-0002", "oct:bbbbbb", "reordered", True),
            ("draft:one:draft-0004", "draft:two:draft-0003", "spelling", None),
            ("draft:two:draft-0001", "oct:bbbbbb", "reordered", True),
            ("draft:two:draft-0004", "oct:aaaaaa", "spelling", False),
        ])
        self.assertNotIn("draft:one:draft-0003", doc["evidence"])
        for role in dr.ROLES:
            rows = forms.read(self.folder / (role + ".tsv"), dr.FIELDS)
            self.assertEqual(len(rows), 11 if role == "evidence" else 8)
            self.assertEqual({r["manifest_sha256"] for r in rows}, {sha(manifest)})
            self.assertTrue(all(not any(r[k] for k in dr.FIELDS[3:]) and r["role"] == role for r in rows))
        self.vote()
        self.vote("reviewer-a")
        self.vote("reviewer-b")
        checked = self.run_review(pins=self.pins[::-1], route="stages")
        self.assertEqual(checked["records_by_type"], {
            "brief": {"recorded": 1}, "batch": {"recorded": 2}, "draft": {"recorded": 8}})
        self.assertEqual(checked["pair_states"], {"different_meanings": 8})
        self.assertEqual(checked["draft_states"], {"check_neighbours": 6, "records_checked": 2})
        self.assertEqual(checked["additional_person_hours"], 27 * 75 / 3600)
        self.assertEqual(checked["additional_effort_by_role"]["reviewer-b"], {
            "assessments": 8, "active_seconds": 480, "rework_seconds": 120, "wait_seconds": 6400})
        statuses = self.folder / "stages/routing.jsonl"
        routing = {r["item"]: r for r in map(json.loads, statuses.read_text().splitlines())}
        self.assertEqual(len(routing), 19)
        self.assertEqual(routing["draft:one:draft-0004"], {
            "item": "draft:one:draft-0004", "state": "check_neighbours", "panel": "propose",
            "evidence": "recorded", "pairs": {"different_meanings": 1}})
        self.assertEqual(routing["pair-00001"]["state"], "different_meanings")
        self.assertEqual(routing["brief:" + self.drafts.brief]["state"], "recorded")
        files = ["manifest.json", "evidence.tsv", "reviewer-a.tsv", "reviewer-b.tsv", "adjudicator.tsv"]
        sums = {n: sha((self.folder / n).read_bytes()) for n in files}
        self.assertEqual(json.loads((statuses.parent / "checksums.json").read_bytes()),
                         {**sums, "routing.jsonl": sha(statuses.read_bytes())})
        digest = sha("".join(f"{n}:{v}\n" for n, v in sums.items()).encode())
        self.assertEqual(checked["inputs_sha256"], digest)
        self.assertEqual(self.run_review(expect=digest), checked)
        private = ("Black", "Stripe", "blue", "Private description", "member-", "Private decision", "extra-reviewer")
        for value in (*private, "draft-", "oct:aaaaaa", self.drafts.brief, self.pins[1][1]):
            self.assertNotIn(value, json.dumps(checked))
        for value in private:
            self.assertNotIn(value, manifest.decode() + statuses.read_text())
        self.harvest.assert_not_called()
        self.assertFalse((self.root / "terms").exists())
        for path, data in before.items():
            self.assertEqual(path.read_bytes(), data)
        with self.assertRaises(FileExistsError):
            self.run_review("prepare")
        with self.assertRaises(FileExistsError):
            self.run_review(route="stages")

    def test_include_only_both_full_pools_at_independent_stage(self):
        self.batch(texts=["Béta Alpha", "alpha BÉTA", "Unmatched"])
        self.harvest.assert_not_called()
        pools = {
            "initial": [sources.Candidate(k, "1", "Alpha be\u0301ta" if k == "DOID" else "Z", True)
                        for k in sources.SOURCES],
            "investigations": [sources.Candidate(k, "2", "Béta Alpha" if k == "OBI" else "Z", False)
                               for k in sources.INVESTIGATIONS],
        }
        self.harvest.side_effect = lambda path, pool: pools[pool]
        checked = self.enterContext(patch.object(releases.Asset, "checked", autospec=True))
        options = {"include_pools": True, "prepared": "2026-12-07"}
        with (patch.dict(sources.LATER_DATES, {("OBI", "2026-11-03"): date(2026, 12, 8)}),
              self.assertRaisesRegex(ValueError, "predates a candidate")):
            self.run_review("prepare", **options)
        self.harvest.assert_not_called()
        self.assertFalse(self.folder.exists())
        result = self.run_review("prepare", **options)
        self.assertEqual(self.harvest.call_args_list, [call(self.root, "initial"), call(self.root, "investigations")])
        self.assertEqual(checked.call_args_list, [call(asset, self.root)
                         for asset in (*releases.CANDIDATES, *releases.INVESTIGATIONS)])
        self.assertEqual(result["candidate_rows_compared"], 6)
        self.assertEqual(result["pairs"], 5)
        self.assertEqual(result["pairs_by_kind"], {"within_batch": 1, "candidate": 4})
        self.assertEqual(result["pairs_by_match"], {"reordered": 3, "spelling": 2})
        doc = json.loads((self.folder / "manifest.json").read_bytes())
        self.assertEqual(set(doc["candidate_pools"]["sources"]), set(sources.ALL_SOURCES))
        self.assertEqual({row["right"] for row in doc["pairs"] if row["kind"] == "candidate"},
                         {"candidate:DOID:1", "candidate:OBI:2"})
        self.assertNotIn("Béta", json.dumps(doc, ensure_ascii=False))
        first = self.run_review(**options)
        self.assertEqual(first["pair_states"], {"pending": 5})
        with self.assertRaisesRegex(ValueError, "manifest"):
            self.run_review(prepared="2026-12-07")
        pools["initial"].reverse()
        self.assertEqual(self.run_review(**options), first)
        old = pools["initial"][0]
        pools["initial"][0] = changed(old, description="XYZ")
        with self.assertRaisesRegex(ValueError, "manifest"):
            self.run_review(**options)
        pools["initial"].append(old)
        with self.assertRaisesRegex(ValueError, "repeated"):
            self.run_review(**options)
        pools["initial"] = []
        with self.assertRaisesRegex(ValueError, "registered"):
            self.run_review(**options)

    def test_must_finish_first_pass_and_provide_original_pins(self):
        self.drafts.submit("one", ["Box"])
        self.pin("one")
        with self.assertRaisesRegex(ValueError, "finish"):
            self.run_review("prepare", include_pools=True, prepared="2026-12-07")
        self.drafts.votes("one", "reviewer-a")
        self.drafts.votes("one", "reviewer-b", decision="exclude", reason="obsolete")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            self.run_review("prepare")
        self.pins.clear()
        self.pin("one")
        with self.assertRaisesRegex(ValueError, "finish"):
            self.run_review("prepare")
        self.harvest.assert_not_called()
        self.drafts.votes("one", "adjudicator", stamp="2025-02-08")
        self.pins.clear()
        self.pin("one")
        with self.assertRaisesRegex(ValueError, "predates the completed"):
            self.run_review("prepare")
        with self.assertRaisesRegex(ValueError, "candidate release"):
            self.run_review("prepare", include_pools=True, prepared="2026-12-06")
        self.assertFalse(self.folder.exists())
        self.run_review("prepare", prepared="2025-02-08")
        self.assertEqual(self.run_review(prepared="2025-02-08")["draft_states"], {"incomplete": 1})

    def test_a_hold_alone_cannot_advance_a_submission_past_its_first_panel(self):
        self.drafts.submit("one", ["Box"])
        self.drafts.votes("one", "reviewer-a", decision="hold", reason="unsafe")
        self.pin("one")
        with self.assertRaisesRegex(ValueError, "finish"):
            self.run_review("prepare")
        self.assertFalse(self.folder.exists())
        self.drafts.votes("one", "reviewer-b")
        self.pins.clear()
        self.pin("one")
        self.run_review("prepare")
        self.assertEqual(self.run_review()["draft_states"], {"hold": 1})

    def test_no_omitted_or_duplicate_batches_different_round_date_or_changed_assessments(self):
        self.batch()
        self.batch("two", ["Tag blue"])
        for pins in ([], self.pins * 2, [("one", "")], [(f"test-{i}", "a" * 64) for i in range(101)]):
            with self.subTest(pins=len(pins)), self.assertRaisesRegex(ValueError, "distinct batches|SHA-256"):
                self.run_review("prepare", pins=pins)
        for opts in ({"route": "test"}, {"expect": "b" * 64}):
            with self.assertRaisesRegex(ValueError, "only with check"):
                self.run_review("prepare", **opts)
        self.assertFalse(self.folder.exists())
        self.run_review("prepare")
        blank = self.run_review()
        self.vote()
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            self.run_review(expect=blank["inputs_sha256"])
        for opts in ({"pins": self.pins[:-1]}, {"prepared": "2025-02-06"}):
            with self.assertRaisesRegex(ValueError, "manifest"):
                self.run_review(**opts)
        self.run_review("prepare", name="another")
        path = self.folder / "evidence.tsv"
        (self.root / "another/evidence.tsv").write_bytes(path.read_bytes())
        with self.assertRaisesRegex(ValueError, "assignment"):
            self.run_review(name="another")
        self.drafts.votes("two", "reviewer-a", person="later")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            self.run_review(route="bad")
        self.assertFalse((self.folder / "bad").exists())

    def test_batch_with_all_withdrawals_and_shared_briefs(self):
        self.batch("removed", [None])
        self.batch()
        brief = self.drafts.store(["brief", "en-GB", "2025-02-02"])
        self.batch("two", ["New"], brief=brief)
        result = self.run_review("prepare")
        self.assertEqual(result["original_documents"], 8)
        self.assertEqual(result["evidence_checks"], {"brief": 2, "batch": 3, "draft": 2})
        self.assertEqual(result["pairs"], 0)
        self.vote()
        self.assertEqual(self.run_review()["draft_states"], {"records_checked": 2})
        work = forms.read(self.folder / "evidence.tsv", dr.FIELDS)
        for item, n in (("brief:" + self.drafts.brief, 1), ("batch:removed", 0),
                        ("batch:two", 1), ("draft:one:draft-0001", 1)):
            self.vote()
            index = next(i for i, r in enumerate(work) if r["item"] == item)
            self.vote(index=index, decision="hold", reason="rights")
            self.assertEqual(self.run_review()["draft_states"].get("hold", 0), n)
        self.vote()
        self.vote(index=work.index(next(r for r in work if r["item"] == "batch:removed")),
                  decision="hold", reason="independence")
        self.assertEqual(self.run_review()["records_by_type"]["batch"], {"hold": 1, "recorded": 2})

    def test_held_and_excluded_submissions_still_need_duplicate_checks(self):
        self.drafts.complete("one", ["Stripe", "Stripe"])
        self.drafts.votes("one", "reviewer-a", index=0, decision="hold", reason="rights")
        for role in ("reviewer-a", "reviewer-b"):
            self.drafts.votes("one", role, index=1, decision="exclude", reason="obsolete")
        self.pin("one")
        self.batch("two", ["Stripe"])
        result = self.run_review("prepare")
        self.assertEqual(result["pairs_by_kind"], {"across_batches": 2, "within_batch": 1})
        self.assertEqual(self.run_review()["draft_states"], {"hold": 1, "incomplete": 2})
        self.vote()
        self.vote("reviewer-a")
        self.vote("reviewer-b")
        self.assertEqual(self.run_review()["draft_states"], {"hold": 1, "exclude": 1, "check_neighbours": 1})
        self.vote(index=0, decision="hold", reason="scope")
        self.assertEqual(self.run_review()["draft_states"], {"hold": 3})

    def test_escalate_one_hold_and_reject_arbitration_over_a_hold(self):
        self.batch()
        self.batch("two", ["BOX"])
        self.run_review("prepare")
        self.vote("reviewer-a", decision="hold", reason="safety")
        first = self.run_review(route="stopped")
        self.assertEqual(first["draft_states"], {"hold": 2})
        self.assertEqual(first["pair_states"], {"hold": 1})
        self.assertEqual(first["pairs_awaiting"], {"reviewer-b": 1})
        route = self.folder / "stopped/routing.jsonl"
        pair, = [r for r in map(json.loads, route.read_text().splitlines()) if r["item"].startswith("pair-")]
        self.assertEqual(pair, {"item": "pair-00001", "state": "hold", "awaiting": ["reviewer-b"]})
        self.assertEqual(first["reasons"], {"safety": 1})
        self.vote("reviewer-b")
        checked = self.run_review()
        self.assertEqual(checked["pair_states"], {"hold": 1})
        self.assertEqual(checked["pairs_awaiting"], {})
        self.vote("adjudicator")
        with self.assertRaisesRegex(ValueError, "hold"):
            self.run_review()

    def test_separate_rosters_across_all_batches_and_roles(self):
        self.batch()
        self.batch("two", [None], writer="member-reviewer-a")
        with self.assertRaisesRegex(ValueError, "separate writers"):
            self.run_review("prepare")
        self.assertFalse(self.folder.exists())
        self.pins.pop()
        self.batch("three", ["BOX", "Box"], writer="writer-three")
        self.run_review("prepare")
        for alias in ("writer", "writer-three", "member-reviewer-a", "member-reviewer-b"):
            self.vote(index=0, person=alias)
            with self.subTest(alias=alias), self.assertRaisesRegex(ValueError, "separate"):
                self.run_review()
        self.vote()
        self.vote("reviewer-a", index=0, person="extra-evidence")
        with self.assertRaisesRegex(ValueError, "separate"):
            self.run_review()
        self.vote("reviewer-a", index=0)
        self.vote("reviewer-b", index=1, person="extra-reviewer-a")
        with self.assertRaisesRegex(ValueError, "separate"):
            self.run_review()
        self.vote("reviewer-b", index=1, decision="same_meaning")
        self.vote("reviewer-a", index=1)
        self.vote("adjudicator", index=1, person="member-reviewer-b")
        with self.assertRaisesRegex(ValueError, "separate"):
            self.run_review()

    def test_disputes_dates_and_no_automatic_merging(self):
        self.batch()
        self.batch("two", ["Box"])
        self.run_review("prepare")
        self.vote()
        self.vote("reviewer-a", reviewed="2025-02-09")
        incomplete = self.run_review()
        self.assertEqual(incomplete["pair_states"], {"pending": 1})
        self.assertEqual(incomplete["draft_states"], {"incomplete": 2})
        self.vote("reviewer-b", reviewed="2025-02-05")
        self.vote("adjudicator", reviewed="2025-02-10")
        with self.assertRaisesRegex(ValueError, "different initial"):
            self.run_review()
        self.vote("reviewer-b", reviewed="2025-02-05", decision="same_meaning")
        self.vote("adjudicator", reviewed="2025-02-08")
        with self.assertRaisesRegex(ValueError, "predates"):
            self.run_review()
        self.vote("adjudicator", reviewed="2025-02-09", decision="same_meaning")
        result = self.run_review()
        self.assertEqual(result["pair_states"], {"same_meaning": 1})
        self.assertEqual(result["pair_disagreements"], 1)
        self.assertEqual(result["draft_states"], {"check_neighbours": 2})
        self.assertEqual(result["additional_person_hours"], 8 * 75 / 3600)
        self.assertEqual(result["reasons"], {"compared": 3, "checked": 5})
        self.assertEqual(result["additional_effort_by_role"]["adjudicator"]["assessments"], 1)
        self.vote("adjudicator", reviewed="2025-02-09", decision="hold", reason="uncertain")
        self.assertEqual(self.run_review()["draft_states"], {"hold": 2})
        path = self.folder / "adjudicator.tsv"
        blank = {k: v for k, v in forms.read(path, dr.FIELDS)[0].items() if k in dr.FIXED}
        replace(path, dr.FIELDS, [blank])
        pending = self.run_review()
        self.assertEqual(pending["pair_states"], {"needs_adjudication": 1})
        self.assertEqual(pending["pairs_awaiting"], {"adjudicator": 1})
        self.assertEqual(pending["draft_states"], {"incomplete": 2})

    def test_exact_assignment_independent_documents_and_validation(self):
        self.batch(texts=["Box", "Box"])
        self.run_review("prepare")
        for i, value in enumerate(("a" * 64, "reviewer-a", "batch:one", "other", "2025-02-05", "hold", "scope")):
            self.vote(index=0, alter=(i, value))
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, "exact assignment"):
                self.run_review()
        for changes in (
            {"decision": "approve"}, {"reason": "compared"}, {"decision": "hold"}, {"active_seconds": "0"},
            {"wait_seconds": ""}, {"person": "A"}, {"reviewed": "20250207"}, {"notes": b""},
            {"reviewed": "2025-02-04"}, {"reviewed": str(date.max)},
            {"review_sha256": self.drafts.brief}, {"review_sha256": "f" * 64}, {"review_sha256": ""},
        ):
            self.vote(index=0, **changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.run_review()
        first = self.vote(index=0)[0]["review_sha256"]
        self.vote(index=1, review_sha256=first)
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.run_review()
        self.vote()
        for changes in ({"decision": "recorded"}, {"reason": "checked"}, {"decision": "hold"}):
            self.vote("reviewer-a", **changes)
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "decision|hold"):
                self.run_review()
        path = self.folder / "evidence.tsv"
        rows = forms.read(path, dr.FIELDS)
        for bad in (rows[:-1], rows[::-1], [rows[0] | {"item": "other"}, *rows[1:]]):
            replace(path, dr.FIELDS, bad)
            with self.assertRaisesRegex(ValueError, "assignment|rows"):
                self.run_review()

    def test_stop_at_pair_limit_without_creating_partial_files(self):
        self.batch(texts=["Box", "Box", "Box"])
        with patch.object(dr, "MAX_PAIRS", 2), self.assertRaisesRegex(ValueError, "10,000 pairs"):
            self.run_review("prepare")
        self.assertFalse(self.folder.exists())
        with patch.object(dr, "MAX_PAIRS", 3):
            self.assertEqual(self.run_review("prepare")["pairs"], 3)
        self.assertEqual(len(forms.read(self.folder / "reviewer-a.tsv", dr.FIELDS)), 3)

    def test_changes_on_either_side_of_review_block_routing(self):
        self.batch()
        self.run_review("prepare")
        rows = self.vote()
        digest = self.run_review()["inputs_sha256"]
        read = dr.assess
        for path in (self.root / "one/authors.tsv", self.folder / "reviewer-a.tsv",
                     self.archive / self.drafts.brief, self.archive / rows[-1]["review_sha256"]):
            original = path.read_bytes()

            def change(*args):
                result = read(*args)
                path.write_bytes(original + b" ")
                return result

            with patch.object(dr, "assess", side_effect=change), self.assertRaisesRegex(ValueError, "changed"):
                self.run_review(expect=digest, route="bad")
            path.write_bytes(original)
        self.assertFalse((self.folder / "bad").exists())
        self.assertEqual(self.run_review(expect=digest)["inputs_sha256"], digest)

    def test_release_dates_and_non_matching_nci_version(self):
        self.assertEqual(sources.release_date("ORPHA"), "2026-07-01")
        self.assertEqual(sources.release_date("DOID"), "2026-11-30")
        self.assertEqual(sources.release_date("NCIT"), "2026-11-30")
        with patch.dict(sources.ALL_SOURCES, {"NCIT": changed(sources.ALL_SOURCES["NCIT"], release="other")}):
            with self.assertRaisesRegex(ValueError, "current release"):
                sources.release_date("NCIT")
