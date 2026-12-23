# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Synthetic evidence, with no clinical wording, people or external requests."""

import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from tools.pilot import obo_history, releases, review, sources, triage


OBO = """format-version: 1.2

[Term]
id: SYMP:01
name: First
created_by: fixture
creation_date: 2019-01-01T00:00:00Z
xref: other:1

[Term]
id: SYMP:2
name: Second
is_obsolete: true

[Term]
id: SYMP:3
name: Third
property_value: skos:exactMatch another:3
"""
EDIT = "\n".join(f"Prefix({key}:=<{uri}>)" for key, uri in obo_history.PREFIXES.items()) + """
Ontology(<http://purl.obolibrary.org/obo/symp.owl>
Annotation(terms:license <https://creativecommons.org/publicdomain/zero/1.0/>)
Declaration(Class(obo:SYMP_01))
Declaration(Class(obo:SYMP_2))
Declaration(Class(obo:SYMP_3))
AnnotationAssertion(oboInOwl:id obo:SYMP_01 "SYMP:01")
AnnotationAssertion(oboInOwl:id obo:SYMP_2 "SYMP:2")
AnnotationAssertion(oboInOwl:id obo:SYMP_3 "SYMP:3")
AnnotationAssertion(rdfs:label obo:SYMP_01 "First")
AnnotationAssertion(rdfs:label obo:SYMP_2 "Old")
AnnotationAssertion(rdfs:label obo:SYMP_3 "Third")
AnnotationAssertion(owl:deprecated obo:SYMP_2 "true"^^xsd:boolean)
)
"""


class OboHistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "file.obo"
        self.path.write_bytes(OBO.replace("\n", "\r\n").encode())
        self.current = sources.obo_records(self.path, "SYMP")
        self.edit = self.root / "editor.owl"
        self.edit.write_text(EDIT)

    def test_locations_survive_skipped_records_and_crlf(self):
        self.assertEqual(self.current, {
            "01": sources.OboRecord("First", 5, 6, 7, True),
            "3": sources.OboRecord("Third", 17, None, None, True),
        })
        self.assertEqual(obo_history.editor_lines(self.edit, "SYMP", self.current), {"01": 15, "3": 17})
        for field in ("created_by", "creation_date"):
            self.path.write_text(OBO.replace("name: First", f"name: First\n{field}: other"))
            with self.assertRaisesRegex(ValueError, "repeated"):
                sources.obo_records(self.path, "SYMP")

    def test_reject_changed_namespace_licence_identity_status_and_wording(self):
        for old, new in [
            ("www.w3.org", "other.org"), ("symp.owl", "other.owl"), ("zero/1.0/", "other/"),
            ("SYMP:01", "SYMP:1"), ("SYMP_01))", "SYMP_1))"), ("true", "false"),
            ('SYMP_2 "true"', 'SYMP_3 "true"'), ('"First"', '"FIRST"'), ('"Third"', '"Third"@fr'),
            ("AnnotationAssertion(rdfs:label obo:SYMP_2", "AnnotationAssertion(other obo:SYMP_2"),
            ("Declaration(Class(obo:SYMP_3))", "Declaration(Class(obo:SYMP_01))"),
            ("Declaration(Class(obo:SYMP_3))", ""),
            ("AnnotationAssertion(owl:deprecated", "AnnotationAssertion(Annotation(test) owl:deprecated"),
        ]:
            self.edit.write_text(EDIT.replace(old, new))
            with self.subTest(old=old), self.assertRaises(ValueError):
                obo_history.editor_lines(self.edit, "SYMP", self.current)

    def test_creator_belongs_to_a_particular_active_name(self):
        current = {k: sources.OboRecord(k, 1, None, None, False) for k in "abcd"}
        old = {k: replace(item, creator_line=2) for k, item in current.items()}
        old["a"] = replace(old["a"], name="A")
        middle = {"a": old["a"], "b": old["b"], "c": replace(old["c"], name="C"), "other": old["c"]}
        current["b"] = replace(current["b"], creator_line=4, has_reference=True)
        years = {2019: old, 2022: middle, 2026: current}
        self.assertEqual(obo_history.changes(middle, current), {"entered": 1, "left": 1, "renamed": 2})
        self.assertEqual(obo_history.evidence(years, set(current)), {
            "current": 4, "same_name_by_year": {2019: 3, 2022: 1, 2026: 4}, "same_name_all_snapshots": 1,
            "creator_matching_name_by_year": {2019: 3, 2022: 1, 2026: 1},
            "creator_current": 1, "creator_matching_name_any_year": 3, "creator_only_in_history": 2,
            "current_with_reference": 1, "creator_matching_name_without_current_reference": 2,
        })
        trace = obo_history.trace(years, sources.Candidate("SYMP", "d", "d", True), 12)
        self.assertIsNone(trace["years"][2022])
        self.assertIsNotNone(trace["years"][2019])
        self.assertTrue(trace["years"][2019]["matches_current"])
        self.assertEqual(trace["years"][2019]["name_sha256"], hashlib.sha256(b"d").hexdigest())
        self.assertEqual(trace["editor_label_line"], 12)
        changed = obo_history.trace(years, sources.Candidate("SYMP", "a", "a", False), 13)
        self.assertFalse(changed["years"][2019]["matches_current"])
        self.assertEqual(changed["years"][2019]["created_by_line"], 2)

    def test_pins_and_non_destructive_private_evidence(self):
        assets = releases.GROUPS["obo-history"]
        self.assertEqual(set(releases.OBO_EDIT), {"SYMP", "DOID"})
        for prefix, edit in releases.OBO_EDIT.items():
            source = sources.SOURCES[prefix]
            series = releases.OBO_SERIES[prefix]
            self.assertEqual(sorted(series), [2019, 2022, 2024 if prefix == "SYMP" else 2025, 2026])
            self.assertEqual((series[2019], series[2026]), (source.history, source.asset))
            for asset in (*series.values(), edit):
                self.assertIn(asset, assets)
        self.assertEqual(len(set(assets)), 10)
        rows = [sources.Candidate("SYMP", "01", "First", True), sources.Candidate("ORPHA", "01", "Other", True)]

        def fixture(path):
            return releases.Asset(path.name, "https://example.org", releases.digest(path), path.stat().st_size)

        source = replace(sources.SOURCES["SYMP"], history=fixture(self.path), asset=fixture(self.path),
                         release="v2022-11-30")
        orphanet = replace(sources.SOURCES["ORPHA"], release="2023-07-01")
        with (patch.dict(sources.SOURCES, {"SYMP": source, "ORPHA": orphanet}, clear=True),
              patch.dict(releases.OBO_SERIES, {"SYMP": dict.fromkeys((2019, 2022, 2024, 2026), fixture(self.path))},
                         clear=True),
              patch.dict(releases.OBO_EDIT, {"SYMP": fixture(self.edit)}, clear=True),
              patch.object(sources, "harvest", return_value=rows)):
            self.assertNotIn("review_subset", obo_history.analyse(self.root, None, None, None)["sources"]["SYMP"])
            folder = triage.write_queue(self.root, "sample", date(2024, 1, 1), rows, triage.Index(rows))
            review.prepare(folder, rows)
            original = {p: releases.digest(p) for p in folder.iterdir()}
            with (patch.dict(sources.LATER_DATES, {("SYMP", "v2022-11-30"): date(2023, 1, 1)}),
                  self.assertRaisesRegex(ValueError, "predates")):
                obo_history.analyse(self.root, "sample", "rejected", date(2022, 12, 31))
            result = obo_history.analyse(self.root, "sample", "trace", date(2025, 1, 1))
            self.assertEqual(result["sources"]["SYMP"]["review_subset"]["current"], 1)
            self.assertNotIn("SYMP:01", json.dumps(result))
            self.assertEqual(original, {p: releases.digest(p) for p in original})
            path = folder / "trace/history.jsonl"
            report = json.loads(path.read_text())
            self.assertEqual((report["key"], report["state"]), ("SYMP:01", "needs_human_review"))
            for text in ("First", "fixture", "other:1"):
                self.assertNotIn(text, path.read_text())
            manifest = json.loads((path.parent / "manifest.json").read_text())
            self.assertEqual(manifest["history_sha256"], releases.digest(path))
            self.assertEqual(manifest["review_manifest_sha256"], original[folder / "manifest.json"])
            self.assertEqual(manifest["retrieved"]["2026"], "2024-01-01")
            self.assertEqual(manifest["retrieved"]["editor"], "2025-01-01")
            with self.assertRaises(FileExistsError):
                obo_history.analyse(self.root, "sample", "trace", releases.today())
            for when in (None, date(2022, 11, 29), releases.today() + timedelta(days=1)):
                with self.assertRaises(ValueError):
                    obo_history.analyse(self.root, "sample", "rejected", when)
            self.edit.write_text(EDIT + "\n")
            with self.assertRaisesRegex(ValueError, "unexpected input"):
                obo_history.analyse(self.root, "sample", "rejected", releases.today())
            self.assertFalse((folder / "rejected").exists())
