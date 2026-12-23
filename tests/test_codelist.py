# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0

import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import oct_terminology as oct


class CodelistTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = shutil.copytree(Path(__file__).parent / "conformance/codelists", Path(tmp.name) / "lists")
        self.file = self.root / "qualified.codelist"
        self.original = self.file.read_text("utf-8")

    def test_order_and_provenance(self):
        for name, rows in json.loads((self.root / "expected.json").read_text()).items():
            result = oct.codelist(self.root / f"{name}.codelist")
            self.assertEqual(result["root"], name)
            self.assertEqual(result["status"], "research-only")
            self.assertEqual(result["verification"], "structural-only")
            actual = [[m[k] for k in ("reference", "display", "source", "line")] for m in result["members"]]
            self.assertEqual(actual, rows)
            for key, source in result["sources"].items():
                data = (self.root / f"{key}.codelist").read_bytes()
                self.assertEqual(source["sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(result["sources"]["classic"]["metadata"]["warnings"][0]["code"], "synthetic")
            self.assertEqual(result["sources"]["left"]["excluded"][0]["reference"], "sct:123456")
            self.assertEqual(result["sources"]["base"]["pending"][0]["reference"], "sct:444444")
        self.file.write_bytes(self.original.replace("\n", "\r\n").encode())
        self.assertEqual(oct.codelist(self.file)["members"], result["members"])

    def test_fail_closed(self):
        for before, after in [
            ("profile: 2", "profile: 1"), ("profile: 2", "profile: 2\n  typo: 2"),
            ("version: 1", "version: 0"), ("version: 1", "version: 1\nversion: 2"),
            ("status: draft", "status: approved"), ("licence: Apache-2.0", "licence: '  '"),
            ("licence: Apache-2.0", "licence: '\u200d'"), ("title: Multi", "title: \u202eMulti"),
            ("fixture-3", "\u200c"), ("2026-01-02", "+2026-01-02"), ("2026-01-02", "0000-01-01"),
            ("2026-01-03", "2026-01-01"), ("2026-01-03", "2026-02-30"),
            ("fixture-2", "incompatible"), ("id: qualified", "id: wrong"),
            ("title: Multi", "title: &x Multi"), ("title: Multi", "title: !tag Multi"),
            ("oct:123456", "123456"), ("oct:123456", "unlisted:123456"),
            ("oct:123456", "oct:12345l"), ("sct:456789", "sct:AB6789"),
            ("oct:123456", "oct:1234560"), ("# ? oct:aaaaaa", "# ? oct:0aaaaaa"),
            ("# sct:666666", "# oct:0000001"), ("profile: 2", "profile: 3"),
            ("oct:123456", "example:123456"), ("oct:123456", "oct:aaaaaa"),
            ("Other A", "# missing display"), ("Other A", "Other\u202eA"),
            ("Other A", "\u0301\u200c"), ("Other A", "\U000e0020"),
            ("# ? oct:aaaaaa", "# ? oct:"), ("# sct:666666", "# 666666"),
            ("example:123456", "example:ab:cd"), ("# sct:666666", "# sct:456789"),
            ("includes:", "include:"), ("classic.codelist", "qualified"),
            ("classic.codelist", "missing"), ("classic.codelist", "../classic.codelist"),
            ("classic.codelist", "classic, classic.codelist"),
            ("classic.codelist", "'https://example.org/test'"),
        ]:
            with self.subTest(after=after):
                self.assertIn(before, self.original)
                self.file.write_text(self.original.replace(before, after), "utf-8")
                with self.assertRaises(ValueError):
                    oct.codelist(self.file)

    def test_qualified_identifiers_do_not_undergo_numeric_conversion(self):
        extra = ["oct:000001", "oct:1234e2", "oct:123400"]
        self.file.write_text(self.original + "".join(f"\n{ref}  Fixture" for ref in extra), "utf-8")
        members = oct.codelist(self.file)["members"]
        self.assertEqual([row["reference"] for row in members[-3:]], extra)

    def test_incompatible_releases_pending_and_ordered_merge(self):
        other = self.root / "other.codelist"
        other.write_text(self.original.replace("id: qualified", "id: other")
                         .replace("includes: [classic.codelist]", "includes: [qualified]")
                         .split("sct:456789")[0] + "# ? oct:000000   Pending\n")
        result = oct.codelist(other)
        self.assertEqual(result["members"][-1]["reference"], "oct:000000")
        self.assertEqual(result["sources"]["other"]["pending"][0]["reference"], "oct:000000")
        other.write_text(other.read_text().replace("fixture-1", "another-release"))
        with self.assertRaisesRegex(ValueError, "incompatible"):
            oct.codelist(other)
        classic = self.root / "classic.codelist"
        classic.write_text(classic.read_text().replace("- left", "- qualified"))
        with self.assertRaisesRegex(ValueError, "incompatible"):
            oct.codelist(classic)

    def test_cycles_repeated_subtrees_and_limits(self):
        sample = (self.root / "left.codelist").read_text()
        for i in range(1, 17):
            path = self.root / f"list-{i}.codelist"
            parent = "base" if i == 1 else f"list-{i - 1}"
            path.write_text(sample.replace("id: left", f"id: list-{i}").replace("base.codelist", parent))
        oct.codelist(self.root / "list-15.codelist")
        with self.assertRaisesRegex(ValueError, "limit"):
            oct.codelist(self.root / "list-16.codelist")
        base = self.root / "base.codelist"
        base.write_text(base.read_text().replace("version: 2", "version: 2\nincludes: [left]"))
        with self.assertRaisesRegex(ValueError, "cycle"):
            oct.codelist(self.file)
        base.write_text("a" * (4 * 1024 * 1024 + 1))
        with self.assertRaisesRegex(ValueError, "size limit"):
            oct.codelist(self.file)
        base.unlink()
        base.symlink_to(self.file)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            oct.codelist(self.file)
