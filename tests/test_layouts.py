# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H1/H2: a text merge can be clean even when evidence needs review."""

import hashlib
import json
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import oct_terminology as oct
from tools import compare_layouts as layouts


def profile(root, data):
    root.mkdir()
    (root / "terms").write_bytes(b"2026-01-01T00:00:00Z 000000")
    for path, raw in data.items():
        (root / path).parent.mkdir(exist_ok=True)
        (root / path).write_bytes(raw)


class LayoutTests(unittest.TestCase):
    def test_alternative_preserves_exact_bytes_and_reversed_credits(self):
        languages = ("en-GB", "hi", "zh-Hant-TW")
        item = layouts.fixture(0, languages)
        originals = layouts.render("000000", item, False, True)
        self.assertEqual(originals["en-GB/000000.oct"], b"Fixture 0 en-GB\xc2\xa0e\xcc\x81\nAlt 0 en-GB\n")
        self.assertIn("\u200d".encode(), originals["hi/000000.oct"])
        for pretty in (True, False):
            files = layouts.render("000000", item, True, pretty)
            self.assertEqual(list(files), ["concepts/000000.json"])
            decoded = json.loads(files["concepts/000000.json"])
            self.assertEqual(layouts.render("000000", decoded, False, True), originals)
        with TemporaryDirectory() as tmp:
            original, joined = Path(tmp) / "original", Path(tmp) / "joined"
            profile(original, originals)
            profile(joined, files)
            with self.assertRaisesRegex(ValueError, "unsupported namespace"):
                oct.build(joined)
            result = oct.resolve(original, "000000")
            self.assertFalse(result["active"])
            self.assertEqual(result["credits"][0]["language"], "zh-Hant-TW")
            self.assertEqual([c["position"] for c in result["credits"]], [2, 1] * 3)
            self.assertEqual(result["credits"][0]["origin"]["evidence"], "https://example.org/zh-Hant-TW")
            self.assertNotIn("origin", result["credits"][1])
            for credit in result["credits"]:
                line = result["descriptions"][credit["language"]][credit["position"] - 1]
                self.assertEqual(credit["sha256"], hashlib.sha256(line.encode()).hexdigest())

    def test_cli_round_trip_and_binding_agree(self):
        tags = ("en-GB", "ja")
        result = layouts.round_trip(Path(__file__).resolve().parents[1] / "oct", 1, tags, pack=True)
        self.assertEqual(result["separate"]["files"], 4)
        self.assertEqual(result["joined"]["files"], 2)
        for name in ("separate", "joined"):
            self.assertGreater(result[name]["pack_bytes"], 0)
            self.assertGreater(result[name]["index_bytes"], 0)
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "terms"
            profile(root, layouts.render("000000", layouts.fixture(0, tags), False, True))
            snapshot = json.dumps(oct.build(root), ensure_ascii=False, separators=(",", ":")) + "\n"
            self.assertEqual(result["build_sha256"], hashlib.sha256(snapshot.encode()).hexdigest())
            self.assertEqual(result["log_sha256"], hashlib.sha256((root / "terms").read_bytes()).hexdigest())
            self.assertEqual(result["separate"]["pretty_bytes"],
                             sum(p.stat().st_size for p in root.rglob("*") if p.is_file()))
            self.assertLess(result["joined"]["compact_bytes"], result["joined"]["pretty_bytes"])
        for count, tags in ((0, ("ja",)), (20001, ("ja",)), (1, ()), (1, ("ja", "ja")), (1, ("../dir",))):
            with self.assertRaises(ValueError):
                layouts.round_trip(Path("unused"), count, tags)

    def test_count_includes_the_log_without_git_objects(self):
        result = layouts.round_trip(Path(__file__).resolve().parents[1] / "oct", 3, tuple(layouts.MARKS))
        self.assertEqual(result["separate"]["files"], 31)
        self.assertEqual(result["joined"]["files"], 4)
        self.assertNotIn("pack_bytes", result["joined"])
        log = b"\r\n".join(b"2026-01-01T00:00:00Z " + k for k in (b"000000", b"00ygj3", b"01x146"))
        self.assertEqual(result["log_sha256"], hashlib.sha256(log).hexdigest())

    def test_merge_matrix_combines_only_disjoint_updates(self):
        counts = Counter()
        for kind, a, b, compatible in layouts.cases():
            counts[kind] += 1
            if compatible:
                self.assertEqual(layouts.fixture(1, layouts.PRESENT, a, b), layouts.fixture(1, layouts.PRESENT, b, a))
        self.assertEqual(counts, {"preferred": 10, "append": 10, "credit": 10, "translate": 6,
                                  "alternative": 5, "origin": 5, "withdraw": 5, "same_credit": 5,
                                  "same_line": 5, "same_language": 4})
        result = layouts.edits()
        self.assertEqual(set(result), {"separate_pretty", "separate_compact", "joined_pretty", "joined_compact"})
        for name, groups in result.items():
            self.assertEqual(counts.keys(), groups.keys())
            for kind, group in groups.items():
                self.assertEqual(group["pairs"], counts[kind])
                self.assertEqual(group["unexpected_clean"], 0)
                self.assertEqual(group["clean_exact"] + group["conflicts"], group["pairs"])
                if name.endswith("compact") or kind in {"same_line", "same_language"}:
                    self.assertEqual(group["conflicts"], counts[kind])
                elif kind in {"preferred", "credit", "origin", "withdraw", "same_credit"}:
                    self.assertEqual(group["clean_exact"], counts[kind])

    def test_wrong_clean_result_cannot_count_as_success(self):
        with patch.object(layouts, "merge", return_value={"ignored": b"test"}):
            for groups in layouts.edits().values():
                for row in groups.values():
                    self.assertEqual(row["clean_exact"], 0)
                    self.assertEqual(row["unexpected_clean"], row["pairs"])

    def test_changed_evidence_can_merge_with_a_change_of_wording(self):
        def draw(*actions):
            return layouts.render("000000", layouts.fixture(1, ("hi",), *actions), False, True)

        before = draw()
        left = draw(("alternative", "hi", "left"))
        right = draw(("credit", "hi", "right"))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            merged = layouts.merge(root, before, left, right)
            self.assertIsNotNone(merged)
            profile(root / "original", before)
            profile(root / "merged", merged)
            row, = oct.changes(root / "merged", root / "original")["changes"]
            edit, = row["descriptions"]
            self.assertEqual((edit["language"], edit["position"], edit["wording"], edit["origin_changed"]),
                             ("hi", 2, "replaced", True))
