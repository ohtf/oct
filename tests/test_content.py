# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.check_content import check, git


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
        self.change("terms/terms", "baseline", "-m", "existing log")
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
        self.change("terms/terms", "baseline", "-s", "-m", "restore")
        git(self.path, "checkout", "-q", "proposal")
        self.change("README.md", "outside", "-s", "-m", "code")
        git(self.path, "merge", "-q", "--no-ff", "-s", "ort", "--signoff", "-m", "merge", "side")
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
