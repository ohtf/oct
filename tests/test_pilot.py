# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
import csv
import hashlib
import json
import unittest
from collections import Counter
from datetime import date
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from tools.pilot import dispensing, releases, sources, triage, usage


class PilotTests(unittest.TestCase):
    """Synthetic non-clinical markers only. No tests contact upstream services."""

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_release_register(self):
        assets = set()
        for group in releases.GROUPS.values():
            for asset in group:
                self.assertTrue(asset.url.startswith("https://"))
                self.assertRegex(asset.sha256, r"^[a-f0-9]{64}$")
                self.assertGreater(asset.size, 0)
                assets.add(asset)
        self.assertEqual(len(assets), len({a.filename for a in assets}))
        prefixes = set()
        for name, pool in sources.POOLS.items():
            group = releases.GROUPS["candidates" if name == "initial" else name]
            self.assertFalse(prefixes.intersection(pool))
            prefixes.update(pool)
            self.assertFalse(set(group).intersection(releases.GP_SERIES))
            self.assertNotIn(releases.PRESCRIBING_MAP, group)
            for source in pool.values():
                self.assertTrue(all([source.licence, source.field, source.release, source.attribution]))
                self.assertTrue(source.licence_url.startswith("https://"))
                self.assertIn(source.asset, group)
                if source.history:
                    self.assertIn(source.history, group)
                if isinstance(source, sources.EditedSource):
                    self.assertIn(source.edits, group)
        self.assertEqual(prefixes, sources.ALL_SOURCES.keys())

    def test_fetch_never_replaces_a_file_or_keeps_unverified_bytes(self):
        asset = releases.Asset("file", "https://example.org", hashlib.sha256(b"a").hexdigest(), 1)
        with patch("urllib.request.urlopen") as fetch:
            for value in (b"b", b"aa", b""):
                fetch.return_value = BytesIO(value)
                fetch.return_value.geturl = lambda: asset.url
                with self.assertRaises(ValueError):
                    asset.fetch(self.root)
                self.assertEqual(list(self.root.iterdir()), [])
            fetch.return_value = BytesIO(b"a")
            fetch.return_value.geturl = lambda: asset.url
            path = asset.fetch(self.root)
            self.assertEqual(path.read_bytes(), b"a")
            path.write_bytes(b"b")
            with self.assertRaises(ValueError):
                asset.fetch(self.root)
            self.assertEqual(path.read_bytes(), b"b")
            self.assertEqual(fetch.call_count, 4)

    def test_obo_native_active_plain_names_only(self):
        path = self.root / "file.obo"
        valid = ("[Term]\nid: X:001\nname: One\nsynonym: Two\ndef: Three\n"
                 "[Term]\nid: X:2\nname: Four\nis_obsolete: true\n"
                 "[Term]\nid: Y:1\nname: Five\n[Typedef]\nid: X:3\nname: Six\n")
        path.write_text(valid)
        self.assertEqual(sources.obo_names(path, "X"), {"001": "One"})
        for bad in ("id: X:1", "id: X:1\nname: A ! B", "id: X:001\nname: A",
                    "id: X:1\nname: A\nname: B", "id: X:1\nname: A\nis_obsolete: no"):
            path.write_text(valid + "[Term]\n" + bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                sources.obo_names(path, "X")

    def test_orphanet_filters_status_level_and_flag_and_skips_associations(self):
        rows = ""
        for code, status, flag, level in [
            (1, "Active", 1, "Disorder"), (2, "Active", 1, "Other"),
            (3, "Active", 129, "Disorder"), (4, "Inactive", 1, "Disorder"),
        ]:
            rows += (f"<Disorder><OrphaCode>{code}</OrphaCode><Name lang='en'>A&#160;B</Name>"
                     f"<Totalstatus>{status}</Totalstatus><FlagValue>{flag}</FlagValue>"
                     f"<ClassificationLevel><Name>{level}</Name></ClassificationLevel>"
                     "<Association><Disorder><Name>C</Name></Disorder></Association></Disorder>")
        path = self.root / "sample.zip"
        with ZipFile(path, "w") as archive:
            archive.writestr("Orphanet_Nomenclature_Pack_EN/ORPHAnomenclature_en_2026.xml",
                             f"<JDBOR><DisorderList count='4'>{rows}</DisorderList></JDBOR>")
        self.assertEqual(sources.orpha_names(path, historical=False), {"1": "A\u00a0B"})
        self.assertEqual(sources.checked_text("A\u0301"), "A\u0301")
        for bad in ("", "  ", " A", "\nA", "x\u200by", "x\u202ey", "\u2800", "\u3164", "\u0301\ufe0f"):
            with self.assertRaises(ValueError):
                sources.checked_text(bad)

    def test_rxnorm_no_brand_synonym_translation_or_third_party(self):
        rows = []
        for i, (source, kind, language, suppression) in enumerate([
            ("RXNORM", "IN", "ENG", "N"), ("RXNORM", "SY", "ENG", "N"),
            ("RXNORM", "BN", "ENG", "N"), ("OTHER", "IN", "ENG", "N"),
            ("RXNORM", "IN", "ENG", "Y"), ("RXNORM", "IN", "FRA", "N"),
        ]):
            row = [""] * 19
            row[0], row[1], row[7], row[11], row[12] = str(i), language, "012", source, kind
            row[13], row[14], row[16], row[17] = str(i), "Test", suppression, "4096"
            rows.append("|".join(row))
        path = self.root / "sample.zip"
        with ZipFile(path, "w") as archive:
            archive.writestr("rrf/RXNCONSO.RRF", "\n".join(rows))
        self.assertEqual(list(sources.rxnorm(path)), [
            sources.Candidate("RXNORM", "0", "Test", None, "012", "IN")
        ])

    def test_triage_preserves_original_and_never_assigns_an_identifier(self):
        rows = [sources.Candidate("SYMP", "01", "One\u00a0Two", True),
                sources.Candidate("ORPHA", "1", "ONE two", False),
                sources.Candidate("DOID", "1", "two one", True),
                sources.Candidate("DOID", "2", "one-two", False)]
        index = triage.Index(rows)
        self.assertEqual(index.summary()["distinct_normalised_spellings"], 3)
        self.assertEqual(index.summary()["spellings_with_multiple_candidates"], 1)
        self.assertEqual(triage.sample(rows, 3), triage.sample(rows[::-1], 3))
        self.assertEqual(len({r.source for r in triage.sample(rows, 3)}), 3)
        queue = triage.write_queue(self.root, "sample-1", date(2026, 12, 7), rows[:1], index)
        entry = json.loads((queue / "candidates.jsonl").read_text())
        self.assertEqual(entry["key"], "SYMP:01")
        self.assertEqual(entry["description"], rows[0].description)
        self.assertEqual(entry["same_spelling"], ["ORPHA:1"])
        self.assertEqual(entry["reordered_tokens"], ["DOID:1"])
        self.assertEqual(entry["state"], "needs_human_review")
        self.assertNotIn("identifier", entry)
        manifest = json.loads((queue / "manifest.json").read_text())
        self.assertEqual(manifest["queue_sha256"], releases.digest(queue / "candidates.jsonl"))
        self.assertEqual(manifest["sources"][entry["source"]]["licence"], "CC0-1.0")
        with self.assertRaises(FileExistsError):
            triage.write_queue(self.root, "sample-1", date(2026, 12, 7), rows, index)
        with self.assertRaises(ValueError):
            triage.write_queue(self.root, "../terms", date(2026, 12, 7), rows, index)

    def test_overlap_preserves_denominator_and_removes_only_one_suffix(self):
        path = self.root / "target.tsv"
        with path.open("w", encoding="utf-8") as stream:
            csv.writer(stream, delimiter="\t").writerows([
                usage.HEADER, ["01", "Alpha (B) (finding)", 10, 1, 1],
                ["02", "Alpha (finding)", 20, 1, 0], ["03", "Gamma", 70, 0, 0],
            ])
        rows = usage.read_usage(path, Counter({"Alpha (B)": 2, "Alpha": 1}).__getitem__)
        result = usage.overlap(rows, 2)
        self.assertEqual(result["all"]["any_wording_match"]["percent"], 30)
        self.assertEqual(result["all"]["single_candidate"]["percent"], 20)
        self.assertEqual(result["top_2"]["any_wording_match"]["identifiers"], 1)
        self.assertNotIn("Alpha", json.dumps(result))

    def test_dispensing_never_multiplies_items_or_conflates_missing_keys(self):
        items = Counter(a=10, b=20, c=30, d=40, e=50)
        keys = {"a": {"a"}, "b": {"b"}, "c": {"c"}, "d": {"a", "b"}, "e": {"e"}}
        products = {"a": {("1", "A", "Name")}, "b": {("1", "", ""), ("2", "", "")},
                    "c": {("3", "", "")}}
        result = dispensing.breakdown(items, keys, products, {"name"})
        self.assertEqual(sum(row["items"] for row in result.values()), 150)
        self.assertEqual(result["one_product_moiety_spelling_in_rxnorm"]["items"], 10)
        self.assertEqual(result["multiple_virtual_products"]["items"], 20)
        self.assertEqual(result["one_product_no_moiety"]["items"], 30)
        self.assertEqual(result["missing_or_conflicting_key"]["items"], 40)
        self.assertEqual(result["no_virtual_product"]["items"], 50)
