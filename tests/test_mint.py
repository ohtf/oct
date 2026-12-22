# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

from click.testing import CliRunner

from tools import oct


class MintTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "terms"
        self.root.mkdir()
        self.log = self.root / "terms"
        self.enterContext(patch.object(oct, "get_terms_directory", return_value=self.root))

    def test_custom_destination_respects_files_and_history(self):
        locale = self.root / "en-GB"
        locale.mkdir()
        (locale / "aaaaaa.oct").touch()
        self.log.write_text("2025-01-01T00:00:00+00:00 bbbbbb", encoding="utf-8")
        custom = self.root.parent / "custom"
        custom.mkdir()
        (custom / "cccccc.oct").touch()
        with patch.object(oct, "generate_crockford_base32_id",
                          side_effect=["aaaaaa", "bbbbbb", "cccccc", "dddddd"]):
            result = CliRunner().invoke(oct.cli, ["new", "--directory", str(custom)])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertTrue((custom / "dddddd.oct").exists())
        old, new = self.log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(old, "2025-01-01T00:00:00+00:00 bbbbbb")
        timestamp, identifier = new.split()
        self.assertEqual(identifier, "dddddd")
        self.assertEqual(datetime.fromisoformat(timestamp).utcoffset(), timedelta())

    def test_joined_records_block_creation(self):
        self.log.write_text("2025-01-01 aaaaaa2025-01-02 bbbbbb\n", encoding="utf-8")
        result = CliRunner().invoke(oct.cli, ["new"])
        self.assertEqual(result.exit_code, 1)
        self.assertIn("line 1", result.output)
        self.assertFalse(list(self.root.rglob("*.oct")))

    def test_concurrent_locales_retry_same_identifier(self):
        start = Barrier(2)

        def create(locale):
            start.wait(timeout=5)
            return oct.mint_concept(self.root / locale)

        with patch.object(oct, "generate_crockford_base32_id",
                          side_effect=["aaaaaa", "aaaaaa", "bbbbbb"]):
            with ThreadPoolExecutor(2) as pool:
                paths = list(pool.map(create, ["en-GB", "ja-JP"]))
        self.assertEqual({p.stem for p in paths if p.exists()}, {"aaaaaa", "bbbbbb"})
        lines = self.log.read_text(encoding="utf-8").splitlines()
        self.assertEqual([line.split()[1] for line in lines], ["aaaaaa", "bbbbbb"])
