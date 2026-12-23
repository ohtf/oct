# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Test the installed wheel against the same cases as the reference binary."""

import hashlib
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

    def test_description_key_uses_lookup_lowercasing_not_full_case_folding(self):
        self.assertEqual(oct.description_key(" É\u00a0  TEST "), "é test")
        self.assertEqual(oct.description_key("E\u0301 TEST"), "é test")
        self.assertEqual(oct.description_key("ΣΟΣ"), "σος")
        self.assertNotEqual(oct.description_key("Straße"), oct.description_key("STRASSE"))
        self.assertNotEqual(oct.description_key("É"), oct.description_key("E"))
        with self.assertRaises(TypeError):
            oct.description_key(b"test")

    def test_revision_cases(self):
        write_fixture(self.root, self.suite["files"])
        cases = json.loads((Path(__file__).parent / "conformance/revisions.json").read_text("utf-8"))
        for case in cases:
            with self.subTest(case=case["name"]), TemporaryDirectory() as tmp:
                current = Path(tmp)
                write_fixture(current, self.suite["files"])
                write_fixture(current, case["replace"])
                if "error" in case:
                    with self.assertRaisesRegex(ValueError, case["error"]):
                        oct.changes(current, self.root)
                    continue
                result = oct.changes(current, self.root)
                self.assertEqual(result["schema"], 1)
                self.assertEqual(result["status"], "research-only")
                self.assertEqual(result["verification"], "structural-only")
                self.assertEqual(result["changes"], case["expected"])
                for label, path in (("previous", self.root), ("current", current)):
                    log = (path / "terms").read_bytes()
                    snapshot = oct.build(path)
                    payload = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")) + "\n"
                    self.assertEqual(result[label], {
                        "concepts": len(snapshot["concepts"]), "log_sha256": hashlib.sha256(log).hexdigest(),
                        "build_sha256": hashlib.sha256(payload.encode()).hexdigest(),
                    })
                self.assertEqual(result, oct.changes(current, self.root))

    def test_origin_text_and_urls(self):
        files = self.suite["files"]
        key = "provenance/aaaaaa.json"
        record = files[key]
        write_fixture(self.root, files)
        original = record["origin"]["evidence"]
        vectors = json.loads((Path(__file__).parent / "conformance/evidence.json").read_text("utf-8"))
        for valid, urls in vectors.items():
            for url in urls:
                with self.subTest(url=url):
                    record["origin"]["evidence"] = url
                    write_fixture(self.root, {key: record})
                    if valid == "valid":
                        self.assertEqual(oct.resolve(self.root, "aaaaaa")["origin"]["evidence"], url)
                    else:
                        with self.assertRaisesRegex(ValueError, "public HTTPS evidence"):
                            oct.build(self.root)
        record["origin"]["evidence"] = original
        for bad in [" X", "X ", "\u200c", "\u200d", "\u00ad", "\ufe0f", "\U000e0101", "\U000e0041",
                    "\u2800", "\u3164", "\u0301", "\u2066", "\u061c", "\ufeff", "one\u202etwo"]:
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "invalid contributor"):
                record["origin"]["contributor"] = bad
                write_fixture(self.root, {key: record})
                oct.validate(self.root)
        for good in ["A\u0301", "A\u00a0B", "A\u200cB", "A\u200dB", "赤"]:
            record["origin"]["contributor"] = good
            files["ja-JP/aaaaaa.oct"] = good
            record["credits"][2]["sha256"] = hashlib.sha256(good.encode()).hexdigest()
            write_fixture(self.root, files)
            concept = oct.resolve(self.root, "aaaaaa")
            self.assertEqual(concept["origin"]["contributor"], good)
            self.assertEqual(concept["descriptions"]["ja-JP"], [good])

    def test_revisions_require_a_separate_valid_namespace(self):
        write_fixture(self.root, self.suite["files"])
        with self.assertRaisesRegex(ValueError, "separate previous"):
            oct.changes(self.root, self.root / "en-GB" / "..")
        previous = self.root.parent / "previous"
        write_fixture(previous, self.suite["files"])
        self.assertEqual(oct.changes(self.root, previous)["changes"], [])
        (previous / "ja-JP/aaaaaa.oct").write_text("Invalid", "utf-8")
        with self.assertRaisesRegex(ValueError, "previous namespace.*stale provenance"):
            oct.changes(self.root, previous)

    def test_credit_order_and_inheritance_on_prior_assignments(self):
        write_fixture(self.root, self.suite["files"])
        prior = self.root.parent / "prior"
        write_fixture(prior, self.suite["files"])
        path = "provenance/aaaaaa.json"
        record = self.suite["files"][path]
        record["credits"].reverse()
        write_fixture(self.root, {path: record})
        change, = oct.changes(self.root, prior)["changes"]
        self.assertTrue(change["credit_sequence_changed"])
        self.assertEqual(change["descriptions"], [])
        record["credits"].reverse()
        record["origin"]["contributor"] = "New"
        write_fixture(self.root, {path: record})
        change, = oct.changes(self.root, prior)["changes"]
        self.assertTrue(change["origin_changed"])
        self.assertFalse(change["credit_sequence_changed"])
        self.assertEqual(change["descriptions"], [
            {"language": "en-GB", "position": n, "origin_changed": True,
             "wording": "unchanged", "previous_identifiers": []} for n in (1, 2)
        ])
        path = "provenance/bbbbbb.json"
        record = self.suite["files"][path]
        record["origin"]["licence"] = "CC-BY-4.0"
        write_fixture(self.root, {path: record})
        _, inactive = oct.changes(self.root, prior)["changes"]
        self.assertEqual(inactive["identifier"], "bbbbbb")
        self.assertFalse(inactive["active_after"])
        self.assertTrue(inactive["origin_changed"])
        self.assertTrue(inactive["descriptions"][0]["origin_changed"])

    def test_reactivation_checks_previous_uses_even_if_no_text_changed(self):
        files = self.suite["files"]
        files["en-GB/bbbbbb.oct"] = "ALPHA"
        files["provenance/bbbbbb.json"]["credits"][0]["sha256"] = hashlib.sha256(b"ALPHA").hexdigest()
        previous = self.root.parent / "previous"
        write_fixture(previous, files)
        files["provenance/aaaaaa.json"]["active"] = False
        files["provenance/bbbbbb.json"]["active"] = True
        write_fixture(self.root, files)
        withdrawn, active = oct.changes(self.root, previous)["changes"]
        self.assertFalse(withdrawn["active_after"])
        self.assertEqual(active["descriptions"], [
            {"language": "en-GB", "position": 1, "wording": "unchanged", "origin_changed": False,
             "previous_identifiers": ["aaaaaa"]}
        ])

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
