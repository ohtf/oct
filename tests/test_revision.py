# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H1/H2: a recorded decision belongs to one integrated revision and one assignment."""

import hashlib
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tests.git_fixtures import git
from tools.check_content import check
from tools.compare_layouts import fixture, git_env, render
from tools.pilot import forms, revision

FIELDS = revision.FIXED + revision.RESPONSE


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.archive = self.root / "archive"
        self.archive.mkdir()
        self.folder = self.root / "round"
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.terms = self.repo / "terms"
        self.log = self.terms / "terms"
        stamp = "2024-03-02T01:10:00+0200"
        self.enterContext(patch.dict(os.environ, {
            **git_env(self.root), "GIT_COMMITTER_DATE": stamp, "GIT_AUTHOR_DATE": stamp,
        }, clear=True))
        git(self.repo, "init", "-q", "-b", "main")
        for key, value in [("commit.gpgsign", "false"), ("user.name", "Fixture"),
                           ("user.email", "fixture@example.org"), ("core.autocrlf", "false")]:
            git(self.repo, "config", key, value)
        self.write()
        self.log.write_bytes(b"2024-01-01T00:00:00Z 000001")
        self.base = self.commit("baseline")
        git(self.repo, "switch", "-q", "-c", "proposal")

    def write(self, *edits, number=1, tags=("en-GB", "fr")):
        for name, raw in render(f"{number:06d}", fixture(number, tags, *edits), False, True).items():
            path = self.terms / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)

    def commit(self, message):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-s", "--allow-empty", "-m", message)
        return git(self.repo, "rev-parse", "HEAD").strip()

    def run_step(self, action, name="round", base="main", result="HEAD", authors=("writer", "editor"), **opts):
        return revision.run(self.root, self.repo, action, name, base, result, list(authors), **opts)

    def start(self):
        self.write(("withdraw", "", ""))
        self.commit("withdrawal")
        return self.run_step("prepare")

    def store(self, raw):
        (self.archive / sha(raw)).write_bytes(raw)
        return sha(raw)

    def fill(self, role, index=0, *, notes=b"Test notes\n", **overrides):
        path = self.folder / f"{role}.tsv"
        rows = forms.read(path, FIELDS)
        row = rows[index]
        row.update(person=role, reviewed="2024-03-01", decision="recorded", reason="checked",
                   reference="https://example.org/rights" if role == "rights" else "",
                   active_seconds="54", rework_seconds="6", wait_seconds="180")
        row.update(overrides)
        if "review_sha256" not in overrides:
            header = "\t".join(row[k] for k in FIELDS[:9]).encode()
            row["review_sha256"] = self.store(header + b"\n" + notes)
        path.unlink()
        forms.write(path, FIELDS, rows)
        return row["review_sha256"]

    def checked(self, **opts):
        return self.run_step("check", archive=self.archive, **opts)

    def test_clean_merge_changes_credit_on_new_target_wording(self):
        self.write(("credit", "fr", "new-reference"))
        tip = self.commit("amend credit")
        git(self.repo, "switch", "-q", "main")
        self.write(("alternative", "fr", "new-wording"))
        target = self.commit("amend wording")
        git(self.repo, "merge", "-q", "--no-ff", "-m", "test integration", "proposal")
        integrated = git(self.repo, "rev-parse", "HEAD").strip()
        summary = self.run_step("prepare", base="HEAD^1")
        path = self.folder / "manifest.json"
        doc = json.loads(path.read_bytes())
        self.assertEqual(doc["commits"], {"base": target, "proposal": tip, "result": integrated,
                                          "committed_utc": "2024-03-01"})
        self.assertEqual(doc["contributors"], ["editor", "writer"])
        self.assertEqual(doc["affected"], [{"identifier": "000001", "languages": ["en-GB", "fr"],
                                           "changed_files": ["terms/provenance/000001.json"]}])
        merge = doc["integration"]
        self.assertEqual(merge["ancestor"], self.base)
        self.assertEqual(merge["proposed_files"], {"000001": ["terms/provenance/000001.json"]})
        self.assertEqual(merge["different_from_proposal"],
                         {"000001": ["terms/fr/000001.oct", "terms/provenance/000001.json"]})
        self.assertEqual(summary["integration"], {"different_from_proposal": 1, "unchanged_from_target": 0})
        self.assertNotEqual(merge["proposal_comparison"]["current"]["build_sha256"],
                            doc["comparison"]["current"]["build_sha256"])
        entry, = doc["comparison"]["changes"]
        change, = entry["descriptions"]
        self.assertEqual((change["language"], change["position"], change["wording"], change["origin_changed"]),
                         ("fr", 2, "unchanged", True))
        self.assertEqual(summary["checks"], {"rights": 1, "clinical": 2})
        self.assertEqual(summary["manifest_sha256"], sha(path.read_bytes()))
        for file in self.folder.iterdir():
            for text in (b"new-wording", b"new-reference", b"Fixture", b"example.org"):
                self.assertNotIn(text, file.read_bytes())
        # Only committed content is relevant. The archive must not alter the working files or R12 hold.
        draft = self.terms / "fr/000001.oct"
        draft.write_bytes(b"unstaged")
        with patch.dict(os.environ, {"GIT_DIR": "missing"}):
            self.assertEqual(self.checked(base=target, authors=("editor", "writer"))["by_concept"], {"pending": 1})
        self.assertEqual(draft.read_bytes(), b"unstaged")
        for wrong in (self.base, tip):
            with self.assertRaisesRegex(ValueError, "first parent"):
                self.run_step("prepare", "other", base=wrong)
        with self.assertRaisesRegex(ValueError, "R12"):
            check(self.repo, target, tip, integrated)

    def test_a_shallow_clone_does_not_establish_history(self):
        self.write(("translate", "hi", "added"))
        self.commit("translation")
        self.commit("later")
        limited = self.root / "limited"
        git(self.repo, "clone", "-q", "--depth=2", "--no-local", str(self.repo), str(limited))
        with self.assertRaisesRegex(ValueError, "complete"):
            revision.commits(limited, "HEAD^", "HEAD")

    def test_dropped_translation_still_needs_review(self):
        self.write(("translate", "hi", "added"))
        self.commit("translation")
        git(self.repo, "switch", "-q", "main")
        git(self.repo, "merge", "-q", "--no-ff", "-s", "ours", "-m", "discarded translation", "proposal")
        summary = self.run_step("prepare", base="HEAD^1")
        self.assertEqual(summary["structurally_changed"], 0)
        self.assertEqual(summary["integration"], {"different_from_proposal": 1, "unchanged_from_target": 1})
        self.assertEqual(summary["checks"], {"rights": 1, "clinical": 3})
        doc = json.loads((self.folder / "manifest.json").read_bytes())
        self.assertEqual(doc["integration"]["proposed_files"],
                         {"000001": ["terms/hi/000001.oct", "terms/provenance/000001.json"]})
        self.assertEqual(doc["integration"]["unchanged_from_target"], ["000001"])
        self.assertEqual(doc["affected"], [{"identifier": "000001", "changed_files": [],
                                           "languages": ["en-GB", "fr", "hi"]}])

    def test_lost_or_parallel_assignments_stop_even_when_result_validates(self):
        def add_assignment(note):
            self.write(("preferred", "fr", note), number=2)
            self.log.write_bytes(self.log.read_bytes() + b"\n2024-02-01T00:00:00Z 000002\n")
            self.commit(note)

        add_assignment("proposed")
        git(self.repo, "switch", "-q", "main")
        git(self.repo, "switch", "-q", "-c", "discard")
        git(self.repo, "merge", "-q", "--no-ff", "-s", "ours", "-m", "missing", "proposal")
        with self.assertRaisesRegex(ValueError, "previous assignments"):
            self.run_step("prepare", base="HEAD^1")
        git(self.repo, "switch", "-q", "main")
        add_assignment("parallel")
        git(self.repo, "merge", "-q", "--no-ff", "-s", "ours", "-m", "duplicate", "proposal")
        with self.assertRaisesRegex(ValueError, "both branches"):
            self.run_step("prepare", base="HEAD^1")
        self.assertFalse(self.folder.exists())

    def test_one_branch_can_append_but_neither_can_rewrite_history(self):
        self.write(number=2)
        self.log.write_bytes(self.log.read_bytes() + b"\n2024-02-01T00:00:00Z 000002\n")
        self.commit("proposal assignment")
        git(self.repo, "switch", "-q", "-c", "integrate", "main")
        self.write(("withdraw", "", ""))
        self.commit("withdrawal in target")
        git(self.repo, "merge", "-q", "--no-ff", "-m", "allow sole writer", "proposal")
        summary = self.run_step("prepare", base="HEAD^1")
        self.assertEqual(summary["checks"], {"rights": 1, "clinical": 2})
        self.assertEqual(summary["integration"], {"different_from_proposal": 0, "unchanged_from_target": 0})
        git(self.repo, "switch", "-q", "main")
        self.log.write_bytes(b"2024-01-02T00:00:00Z 000001")
        self.commit("rewritten target")
        git(self.repo, "merge", "-q", "--no-ff", "-s", "ours", "-m", "use target", "proposal")
        with self.assertRaisesRegex(ValueError, "previous assignments"):
            self.run_step("prepare", "next", base="HEAD^1")

    def test_changed_languages_raw_only_edits_and_new_assignment(self):
        self.write(tags=("fr", "zh-Hant-TW"))
        (self.terms / "en-GB/000001.oct").unlink()
        self.write(number=2, tags=("hi",))
        self.log.write_bytes(self.log.read_bytes() + b"\r\n2024-02-02T00:00:00Z 000002\r\n")
        self.commit("remove, add and translate")
        self.assertEqual(self.run_step("prepare")["checks"], {"rights": 2, "clinical": 4})
        assignments = forms.read(self.folder / "clinical.tsv", FIELDS)
        self.assertEqual([(r["identifier"], r["language"]) for r in assignments],
                         [("000001", "en-GB"), ("000001", "fr"), ("000001", "zh-Hant-TW"), ("000002", "hi")])
        doc = json.loads((self.folder / "manifest.json").read_bytes())
        self.assertEqual(doc["affected"][0]["changed_files"], [
            "terms/en-GB/000001.oct", "terms/provenance/000001.json", "terms/zh-Hant-TW/000001.oct",
        ])
        self.assertEqual(doc["comparison"]["current"]["log_sha256"], sha(self.log.read_bytes()))
        self.assertIsNone(doc["comparison"]["changes"][1]["active_before"])
        self.fill("rights")
        self.fill("clinical", 3, decision="hold", reason="language")
        self.assertEqual(self.checked()["by_concept"], {"pending": 1, "hold": 1})
        path = self.terms / "fr/000001.oct"
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.commit("line endings only")
        metadata = self.run_step("prepare", "raw", base="HEAD^")
        self.assertEqual((metadata["affected_concepts"], metadata["structurally_changed"]), (1, 0))
        self.assertEqual(metadata["checks"], {"rights": 1, "clinical": 2})

    def test_only_recorded_if_every_decision_present_and_none_held(self):
        self.start()
        self.assertEqual(self.checked()["by_role"], {"rights": {"pending": 1}, "clinical": {"pending": 2}})
        self.fill("rights", decision="hold", reason="credit", reference="")
        self.assertEqual(self.checked()["by_concept"], {"hold": 1})
        self.fill("rights")
        self.fill("clinical", 1)
        self.assertEqual(self.checked()["by_concept"], {"pending": 1})
        self.fill("clinical", decision="hold", reason="safety")
        self.assertEqual(self.checked()["by_concept"], {"hold": 1})
        self.fill("clinical")
        result = self.checked()
        self.assertEqual(result["by_concept"], {"recorded": 1})
        self.assertEqual(result["by_role"], {"rights": {"recorded": 1}, "clinical": {"recorded": 2}})
        self.assertEqual(result["reasons"], {"checked": 3})
        self.assertEqual(result["additional_effort"], {"active_seconds": 162, "rework_seconds": 18, "wait_seconds": 540})
        self.assertEqual(result["additional_person_hours"], 0.05)
        self.assertEqual(result, self.checked(expect=result["inputs_sha256"]))
        for text in ("000001", "example.org", "editor", "Test notes"):
            self.assertNotIn(text, json.dumps(result))
        self.fill("clinical", wait_seconds="181")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.checked(expect=result["inputs_sha256"])

    def test_records_are_bound_to_revision_role_language_and_decision(self):
        self.start()
        checksum = self.fill("clinical")
        self.checked()
        for field, value in (("decision", "hold"), ("reference", "https://example.org/trial"),
                             ("person", "other"), ("reviewed", "2024-03-02")):
            override = {field: value}
            if field == "decision":
                override["reason"] = "meaning"
            self.fill("clinical", review_sha256=checksum, **override)
            with self.assertRaisesRegex(ValueError, "exact assignment"):
                self.checked()
        self.fill("clinical", person="other")
        self.fill("clinical", 1, review_sha256=checksum)
        with self.assertRaisesRegex(ValueError, "exact assignment"):
            self.checked()
        self.fill("clinical", 1)
        self.fill("rights", review_sha256=checksum)
        with self.assertRaisesRegex(ValueError, "exact assignment"):
            self.checked()
        self.commit("new revision, identical tree")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.checked()
        self.run_step("prepare", "new")
        self.folder = self.root / "new"
        self.fill("clinical", review_sha256=checksum)
        with self.assertRaisesRegex(ValueError, "exact assignment"):
            self.checked(name="new")

    def test_originals_notes_limits_eligibility_and_dates(self):
        self.start()
        self.fill("rights")
        first = self.fill("clinical", notes=b"a")
        space = 65536 - (self.archive / first).stat().st_size + 1
        self.fill("clinical", notes=b"a" * space)
        self.checked()
        for role, changes, message in [
            ("clinical", {"person": "writer"}, "separate"), ("clinical", {"person": "rights"}, "separate"),
            ("clinical", {"reviewed": "2024-02-29"}, "commit date"),
            ("clinical", {"reviewed": "9999-12-31"}, "today"), ("clinical", {"reviewed": "20240301"}, "YYYY"),
            ("clinical", {"active_seconds": "0"}, "seconds"), ("clinical", {"notes": b" \t"}, "supporting"),
            ("clinical", {"notes": b"-" * (space + 1)}, "oversized"), ("clinical", {"decision": "accept"}, "hold"),
            ("rights", {"person": "editor"}, "separate"), ("rights", {"reference": ""}, "HTTPS"),
            ("rights", {"reference": "http://example.org/"}, "HTTPS"),
            ("rights", {"review_sha256": sha(self.log.read_bytes())}, "distinct"),
        ]:
            self.fill(role, **changes)
            with self.subTest(changes.keys()), self.assertRaisesRegex(ValueError, message):
                self.checked()
        self.fill("clinical")
        original = self.fill("rights")
        with self.assertRaisesRegex(ValueError, "archive"):
            self.run_step("check")
        (self.archive / original).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed evidence"):
            self.checked()

    def test_recheck_signed_records_before_reporting(self):
        self.start()
        checksum = self.fill("rights")
        read = revision.assess

        def change(*args):
            value = read(*args)
            (self.archive / checksum).write_bytes(b"changed")
            return value

        with patch.object(revision, "assess", side_effect=change), self.assertRaisesRegex(ValueError, "changed evidence"):
            self.checked()

    def test_manifest_forms_and_ancestors_must_match(self):
        self.start()
        for opts in ({"authors": ("writer",)}, {"authors": ("writer", "writer")}, {"authors": ()},
                     {"base": "HEAD"}, {"base": "missing"}, {"base": "HEAD", "result": "main"}):
            with self.assertRaises(ValueError):
                self.checked(**opts)
        with self.assertRaises(FileExistsError):
            self.run_step("prepare")
        with self.assertRaises(ValueError):
            self.run_step("prepare", "another", expect="anything")
        path = self.folder / "clinical.tsv"
        rows = forms.read(path, FIELDS)
        path.unlink()
        forms.write(path, FIELDS, reversed(rows))
        with self.assertRaisesRegex(ValueError, "reordered"):
            self.checked()
        path.unlink()
        forms.write(path, FIELDS, rows)
        manifest = self.folder / "manifest.json"
        manifest.write_bytes(manifest.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.checked()

    def test_invalid_or_unsupported_proposal_leaves_no_review_or_temporary_files(self):
        self.commit("identical")
        with self.assertRaisesRegex(ValueError, "expected a change"):
            self.run_step("prepare")
        self.write(("preferred", "fr", "changed"))
        self.commit("changed")
        for limit, threshold in (("MAX_FILES", 3), ("MAX_BYTES", 32), ("MAX_REVIEWS", 2)):
            with patch.object(revision, limit, threshold), self.assertRaises(ValueError):
                self.run_step("prepare")
        self.log.write_bytes(b"2024-01-02T00:00:00Z 000001")
        self.commit("rewrite existing assignment")
        with self.assertRaisesRegex(ValueError, "previous assignments"):
            self.run_step("prepare")
        path = self.terms / "fr/000001.oct"
        path.unlink()
        path.symlink_to("../terms")
        self.commit("link")
        with self.assertRaisesRegex(ValueError, "regular profile"):
            self.run_step("prepare")
        self.assertEqual(set(self.root.iterdir()), {self.archive, self.repo})

    def test_changes_during_preparation_or_while_reading_forms(self):
        self.write(("origin", "", "revised"))
        self.commit("origin")
        build = revision.manifest

        def advance(*args):
            data = build(*args)
            self.commit("moving tip")
            return data

        with patch.object(revision, "manifest", side_effect=advance), self.assertRaisesRegex(ValueError, "while reading"):
            self.run_step("prepare")
        self.assertFalse(self.folder.exists())
        self.run_step("prepare")
        evaluate = revision.assess

        def edit(*args):
            data = evaluate(*args)
            self.fill("rights")
            return data

        with patch.object(revision, "assess", side_effect=edit), self.assertRaisesRegex(ValueError, "during review"):
            self.checked()
