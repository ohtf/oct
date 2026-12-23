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
