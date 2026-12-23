# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tests.git_fixtures import git
from tools.check_content import check

LOG = "2024-01-01T00:00:00Z aaaaaa\r\n2024-01-02T00:00:00+00:00 bbbbbb"


class ContributionTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        env = patch.dict(os.environ, {
            "PATH": os.environ["PATH"], "HOME": tmp.name, "GIT_CONFIG_NOSYSTEM": "1",
        }, clear=True)
        env.start()
        self.addCleanup(env.stop)
        git(self.path, "init", "-q", "-b", "main")
        for key, value in [("commit.gpgsign", "false"), ("user.name", "Test Author"),
                           ("user.email", "test@example.org")]:
            git(self.path, "config", key, value)
        self.change("terms/terms", LOG, "-m", "existing log")
        git(self.path, "checkout", "-q", "-b", "proposal")

    def change(self, filename, value, *args):
        path = self.path / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")
        git(self.path, "add", "--", filename)
        git(self.path, "commit", "-q", *args)

    def test_existing_register_and_separate_merge_tip(self):
        self.change("README.md", "x", "-m", "docs outside the content check")
        self.assertEqual(check(self.path, "main", "proposal", "HEAD"), 0)
        self.change("terms/provenance/aaaaaa.json", "{}", "-s", "-m", "register")
        git(self.path, "checkout", "-q", "main")
        git(self.path, "merge", "-q", "--no-ff", "-m", "test merge", "proposal")
        self.assertEqual(check(self.path, "HEAD^1", "HEAD^2", "HEAD"), 1)
        self.change("terms/provenance/aaaaaa.json", "changed", "-s", "-m", "rewrite")
        with self.assertRaisesRegex(ValueError, "R12"):
            check(self.path, "HEAD^", "HEAD", "HEAD")
        with self.assertRaisesRegex(ValueError, "R12"):
            check(self.path, "HEAD~2", "proposal", "HEAD")

    def test_sign_off_must_match_in_each_commit(self):
        self.change("terms/provenance/aaaaaa.json", "{}", "-m", "credit\n\nSigned-off-by: Other <other@example.org>")
        self.change("terms/provenance/bbbbbb.json", "{}", "-s", "-m", "credit")
        with self.assertRaisesRegex(ValueError, "DCO"):
            check(self.path, "main", "proposal", "HEAD")

    def test_a_body_line_or_part_of_a_trailer_value_is_not_a_sign_off(self):
        name = "Test Author <test@example.org>"
        for text in (f"{name}\n\nBody", f"Other <other@example.org>\u2028{name}"):
            self.change("terms/provenance/aaaaaa.json", text, "-m", f"fixture\n\nSigned-off-by: {text}")
            with self.assertRaisesRegex(ValueError, "DCO"):
                check(self.path, "HEAD^", "HEAD", "HEAD")

    def test_only_an_existing_assignment_can_receive_its_first_credit(self):
        self.change("terms/provenance/bbbbbb.json", "{}", "-s", "-m", "last record")
        self.assertEqual(check(self.path, "main", "proposal", "HEAD"), 1)
        for name in ("cccccc", "AAAAAA", "aaaaa", "aaaaaa\n", "a.aaaa"):
            self.change(f"terms/provenance/{name}.json", "{}", "-s", "-m", "unassigned")
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "R12"):
                check(self.path, "HEAD^", "HEAD", "HEAD")

    def test_use_the_target_log_even_if_the_working_log_has_changed(self):
        self.change("terms/provenance/cccccc.json", "{}", "-s", "-m", "unassigned")
        (self.path / "terms/terms").write_text(LOG + "\n2024-01-02T00:00:00Z cccccc\n")
        with self.assertRaisesRegex(ValueError, "R12"):
            check(self.path, "main", "proposal", "HEAD")

    def test_require_the_actual_target_and_proposal_of_the_test_merge(self):
        self.change("terms/provenance/aaaaaa.json", "{}", "-s", "-m", "first credit")
        git(self.path, "switch", "-q", "-c", "other", "main")
        self.change("terms/provenance/aaaaaa.json", "{}", "-m", "same tree, no sign-off")
        with self.assertRaisesRegex(ValueError, "R12"):
            check(self.path, "main", "proposal", "other")
        git(self.path, "switch", "-q", "main")
        self.change("README.md", "x", "-m", "advance")
        with self.assertRaisesRegex(ValueError, "R12"):
            check(self.path, "main", "proposal", "proposal")
        git(self.path, "merge", "-q", "--no-ff", "-m", "test merge", "proposal")
        self.assertEqual(check(self.path, "HEAD^1", "proposal", "HEAD"), 1)
        for target, tip in (("HEAD^1", "other"), ("HEAD~2", "proposal"), ("proposal", "HEAD^1")):
            with self.assertRaisesRegex(ValueError, "R12"):
                check(self.path, target, tip, "HEAD")

    def test_shallow_history_cannot_establish_absence_of_content(self):
        self.change("README.md", "one", "-m", "outside")
        self.change("README.md", "two", "-m", "outside")
        clone = self.path / "partial"
        git(self.path, "clone", "-q", "--depth=2", "--no-local", str(self.path), str(clone))
        with self.assertRaisesRegex(ValueError, "complete"):
            check(clone, "HEAD^", "HEAD", "HEAD")

    def test_integration_cannot_edit_or_add_to_the_signed_provenance(self):
        self.change("terms/provenance/aaaaaa.json", "first", "-s", "-m", "credit")
        for name in ("aaaaaa", "bbbbbb"):
            git(self.path, "switch", "-q", "-c", f"merge-{name}", "main")
            git(self.path, "merge", "-q", "--no-ff", "-m", "integration", "proposal")
            self.change(f"terms/provenance/{name}.json", "different", "-s", "--amend", "--no-edit")
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "R12"):
                check(self.path, "main", "proposal", "HEAD")

    def test_a_complete_matching_value_among_several_trailers_counts(self):
        message = "credit\n\nSigned-off-by: First <first@example.org>\nSigned-off-by: Test Author <test@example.org>"
        self.change("terms/provenance/aaaaaa.json", "{}", "-m", message)
        self.assertEqual(check(self.path, "main", "HEAD", "HEAD"), 1)

    def test_read_committed_objects_without_local_replacements_or_git_environment(self):
        self.change("terms/terms", "changed", "-s", "-m", "changed")
        git(self.path, "replace", "HEAD", "main")
        with patch.dict(os.environ, {"GIT_DIR": "elsewhere"}), self.assertRaisesRegex(ValueError, "R12"):
            check(self.path, "main", "HEAD", "HEAD")

    def test_signed_changes_to_the_assignment_or_wording_are_on_hold(self):
        for path in ("terms/terms", "terms/en-GB/aaaaaa.oct"):
            self.change(path, "synthetic", "-s", "-m", "content")
            with self.assertRaisesRegex(ValueError, "R12"):
                check(self.path, "HEAD^", "HEAD", "HEAD")

    def test_a_later_deletion_does_not_remove_an_incoming_contribution(self):
        path = "terms/en-GB/aaaaaa.oct"
        self.change(path, "synthetic", "-s", "-m", "temporary")
        git(self.path, "rm", "-q", path)
        git(self.path, "commit", "-q", "-s", "-m", "remove")
        self.assertEqual(git(self.path, "diff", "main", "HEAD"), "")
        with self.assertRaisesRegex(ValueError, "R12"):
            check(self.path, "main", "HEAD", "HEAD")

    def test_original_evidence_must_survive_unchanged(self):
        path = "terms/provenance/aaaaaa.json"
        self.change(path, "first", "-s", "-m", "evidence")
        self.change(path, "revised", "-s", "-m", "replace")
        with self.assertRaisesRegex(ValueError, "R12"):
            check(self.path, "main", "HEAD", "HEAD")
        with self.assertRaisesRegex(ValueError, "R12"):
            check(self.path, "main", "HEAD^", "HEAD")
        with self.assertRaisesRegex(ValueError, "R12"):
            check(self.path, "main", "HEAD^", "main")

    def test_a_merged_side_branch_keeps_its_history(self):
        git(self.path, "checkout", "-q", "-b", "side")
        self.change("terms/terms", "temporary", "-s", "-m", "temporary")
        self.change("terms/terms", LOG, "-s", "-m", "restore")
        git(self.path, "checkout", "-q", "proposal")
        self.change("README.md", "outside", "-s", "-m", "code")
        git(self.path, "merge", "-q", "--no-ff", "-s", "ort", "--signoff", "-m", "merge", "side")
        with self.assertRaisesRegex(ValueError, "R12"):
            check(self.path, "main", "HEAD", "HEAD")

    def test_a_side_branch_and_its_merge_need_separate_sign_offs(self):
        git(self.path, "switch", "-q", "-c", "side")
        self.change("terms/provenance/aaaaaa.json", "{}", "-s", "-m", "credit")
        git(self.path, "switch", "-q", "proposal")
        self.change("README.md", "only docs", "-m", "outside")
        git(self.path, "merge", "-q", "--no-ff", "-m", "integration", "side")
        with self.assertRaisesRegex(ValueError, "DCO"):
            check(self.path, "main", "HEAD", "HEAD")
        git(self.path, "commit", "-q", "--amend", "--no-edit", "-s")
        self.assertEqual(check(self.path, "main", "HEAD", "HEAD"), 2)

    def test_a_merge_that_drops_signed_evidence_still_fails(self):
        git(self.path, "switch", "-q", "-c", "side")
        self.change("terms/provenance/aaaaaa.json", "{}", "-s", "-m", "credit")
        git(self.path, "switch", "-q", "proposal")
        git(self.path, "merge", "-q", "--no-ff", "-s", "ours", "--signoff", "-m", "drop", "side")
        with self.assertRaisesRegex(ValueError, "R12"):
            check(self.path, "main", "HEAD", "HEAD")

    def test_only_ordinary_files_in_the_register(self):
        link = self.path / "terms/provenance/aaaaaa.json"
        link.parent.mkdir()
        link.symlink_to("../terms")
        git(self.path, "add", "terms")
        git(self.path, "commit", "-q", "-s", "-m", "link")
        with self.assertRaisesRegex(ValueError, "R12"):
            check(self.path, "main", "HEAD", "HEAD")
        self.change("terms/provenance/nested/aaaaaa.json", "{}", "-s", "-m", "nested")
        with self.assertRaisesRegex(ValueError, "R12"):
            check(self.path, "HEAD^", "HEAD", "HEAD")

    def test_valid_language_files_are_visible_to_git(self):
        (self.path / ".gitignore").write_bytes((Path(__file__).parents[1] / ".gitignore").read_bytes())
        tags = ("lib", "env", "var", "en", "en-GB")
        for tag in tags:
            folder = self.path / "terms" / tag
            folder.mkdir()
            (folder / "aaaaaa.oct").touch()
        (self.path / "terms/.mint.lock").touch()
        paths = git(self.path, "ls-files", "--others", "--exclude-standard", "--", "terms").splitlines()
        self.assertEqual(set(paths), {f"terms/{tag}/aaaaaa.oct" for tag in tags})
