# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Test the installed wheel against the same cases as the reference binary."""

import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import oct_terminology as oct


def write_fixture(root, files):
    for path, content in files.items():
        target = root / path
        if not target.resolve().is_relative_to(root.resolve()):
            raise ValueError("fixture outside temporary directory")
        target.parent.mkdir(parents=True, exist_ok=True)
        if content is None:
            target.unlink()
        elif isinstance(content, list):
            target.write_bytes(bytes(content))
        elif isinstance(content, str):
            target.write_bytes(content.encode("utf-8"))
        else:
            target.write_text(json.dumps(content), encoding="utf-8")


class BindingTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "terms"
        self.log = self.root / "terms"
        self.suite = json.loads((Path(__file__).parent / "conformance/cases.json").read_text("utf-8"))

    def test_conformance(self):
        self.assertEqual(self.suite["schema"], 1)
        for case in self.suite["cases"]:
            with self.subTest(case=case["name"]), TemporaryDirectory() as tmp:
                root = Path(tmp)
                write_fixture(root, self.suite["files"])
                write_fixture(root, case.get("replace", {}))
                if "error" in case:
                    with self.assertRaises(ValueError) as raised:
                        oct.run("--terms", root, *case["args"])
                    self.assertIn(case["error"], str(raised.exception))
                else:
                    self.assertEqual(oct.run("--terms", root, *case["args"]), case["expected"])

    def test_lookup_and_baseline(self):
        write_fixture(self.root, self.suite["files"])
        self.assertEqual(oct.validate(self.root, baseline_log=self.log)["active"], 1)
        self.assertEqual(oct.build(self.root)["concepts"][1]["active"], False)
        for concept in oct.build(self.root)["concepts"]:
            self.assertEqual(oct.resolve(self.root, concept["identifier"]), concept)
        self.assertEqual(oct.find(self.root, "Beta")[0]["preferred"], "Alpha")
        self.assertEqual(oct.find(self.root, "Gamma", include_inactive=True)[0]["identifier"], "bbbbbb")
        self.assertEqual(oct.find(self.root, "赤", lang="ja-JP")[0]["matched"], "赤")
        self.assertEqual(oct.missing(self.root, "es-419"), ["aaaaaa"])
        self.assertEqual(oct.search(self.root, "Alpha")[0]["text"], "Alpha\nBeta")
        self.assertAlmostEqual(oct.similar(self.root, "Alpha Beta")[0]["score"], 1)
        with self.assertRaises(ValueError):
            oct.find(self.root, "Alpha", lang="../../invalid")
        with self.assertRaises(ValueError):
            oct.run("no-such-command")
        self.assertEqual(oct.run("version")["name"], "oct")

    def test_custom_destination_preserves_unterminated_history(self):
        custom = self.root.parent / "custom"
        self.assertTrue(oct.new(self.root, directory=custom, dry_run=True)["dry_run"])
        self.assertFalse(self.root.exists())
        self.assertFalse(custom.exists())
        self.root.mkdir()
        self.log.write_text("2025-01-01T00:00:00+00:00 bbbbbb", encoding="utf-8")
        result = oct.new(self.root, directory=custom)
        self.assertTrue((custom / f"{result['identifier']}.oct").exists())
        old, new = self.log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(old, "2025-01-01T00:00:00+00:00 bbbbbb")
        timestamp, identifier = new.split()
        self.assertEqual(identifier, result["identifier"])
        self.assertEqual(datetime.fromisoformat(timestamp).utcoffset(), timedelta())

    def test_joined_records_block_creation(self):
        self.root.mkdir()
        self.log.write_text("2025-01-01 aaaaaa2025-01-02 bbbbbb\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "line 1"):
            oct.new(self.root)
        self.assertFalse(list(self.root.rglob("*.oct")))

    def test_reject_empty_or_changed_baseline_before_writing(self):
        write_fixture(self.root, self.suite["files"])
        original = self.log.read_bytes()
        prior = self.root.parent / "previous"
        for old in [b"", original.replace(b"\n", b"\r\n"), original.replace(b"aaaaaa", b"cccccc"),
                    original + b"2026-01-03T00:00:00Z cccccc\n"]:
            prior.write_bytes(old)
            for fn in [oct.validate, oct.build, oct.new]:
                with self.subTest(fn=fn, old=old), self.assertRaises(ValueError):
                    fn(self.root, baseline_log=prior)
            with self.assertRaises(ValueError):
                oct.new(self.root, baseline_log=prior, dry_run=True)
            self.assertEqual(self.log.read_bytes(), original)
            self.assertEqual(len(list(self.root.rglob("*.oct"))), 3)
        prior.write_bytes(original)
        self.assertTrue(oct.new(self.root, baseline_log=prior, dry_run=True)["dry_run"])
        result = oct.new(self.root, baseline_log=prior)
        self.assertIn(result["identifier"], self.log.read_text())
        self.assertTrue(self.log.read_bytes().startswith(original))
        self.assertEqual(prior.read_bytes(), original)

    def test_preview_rejects_missing_history_and_bad_targets_without_writes(self):
        self.root.mkdir()
        (self.root / "en").mkdir()
        with self.assertRaisesRegex(ValueError, "missing or empty"):
            oct.new(self.root, dry_run=True)
        self.assertFalse(self.log.exists())
        self.log.write_bytes(b"2025-01-01T00:00:00Z aaaaaa\n")
        for child in ("en/subdir", "terms", "provenance"):
            with self.assertRaises(ValueError):
                oct.new(self.root, directory=self.root / child, dry_run=True)
        self.assertEqual({f.name for f in self.root.iterdir()}, {"en", "terms"})

    def test_simultaneous_creations(self):
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda lang: oct.new(self.root, lang=lang), ["en-GB", "ja-JP"] * 4))
        expected = {entry["identifier"] for entry in results}
        self.assertEqual(len(expected), 8)
        self.assertEqual({p.stem for p in self.root.rglob("*.oct")}, expected)
        self.assertEqual({line.split()[1] for line in self.log.read_text().splitlines()}, expected)
