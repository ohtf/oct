# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H1/H2: synthetic history checks for unreadable, ambiguous and changed evidence."""

import hashlib
import json
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from tools.pilot import doid_editor, obo_history, source_git, source_history

HEADER = """Prefix(obo:=<http://purl.obolibrary.org/obo/>)
Prefix(owl:=<http://www.w3.org/2002/07/owl#>)
Prefix(xsd:=<http://www.w3.org/2001/XMLSchema#>)
Prefix(rdfs:=<http://www.w3.org/2000/01/rdf-schema#>)
Prefix(terms:=<http://purl.org/dc/terms/>)
Prefix(oboInOwl:=<http://www.geneontology.org/formats/oboInOwl#>)
Ontology(<http://purl.obolibrary.org/obo/doid.owl>
Annotation(terms:license <https://creativecommons.org/publicdomain/zero/1.0/>)
"""
FIRST = """Declaration(Class(obo:DOID_01))
AnnotationAssertion(oboInOwl:id obo:DOID_01 "DOID:01")
AnnotationAssertion(rdfs:label obo:DOID_01 "Alpha")
"""
SECOND = """Declaration(Class(obo:DOID_1))
AnnotationAssertion(oboInOwl:id obo:DOID_1 "DOID:1")
AnnotationAssertion(rdfs:label obo:DOID_1 "B & C")
"""
CREATOR = 'AnnotationAssertion(oboInOwl:created_by obo:DOID_01 "Fixture"^^xsd:string)\n'
RETIRED = 'AnnotationAssertion(owl:deprecated obo:DOID_1 "true"^^xsd:boolean)\n'
XML = b"""<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
 xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#" xmlns:owl="http://www.w3.org/2002/07/owl#"
 xmlns:dc="http://purl.org/dc/terms/" xmlns:oio="http://www.geneontology.org/formats/oboInOwl#">
 <owl:Ontology rdf:about="http://purl.obolibrary.org/obo/doid.owl">
  <dc:license rdf:resource="https://creativecommons.org/publicdomain/zero/1.0/"/>
 </owl:Ontology>
 <!-- Ignore comments and non-native classes. -->
 <owl:Class rdf:about="http://example.org/OTHER_2"/>
 <owl:Class rdf:about="http://purl.obolibrary.org/obo/DOID_01">
  <oio:id>DOID:01</oio:id>
  <rdfs:label xml:lang="en">Alpha</rdfs:label>
  <oio:created_by>Fixture</oio:created_by>
 </owl:Class>
 <owl:Class rdf:about="http://purl.obolibrary.org/obo/DOID_1">
  <oio:id rdf:datatype="http://www.w3.org/2001/XMLSchema#string">DOID:1</oio:id>
  <rdfs:label>B &amp; C</rdfs:label>
 </owl:Class>
</rdf:RDF>"""
CONFLICT = b"<<<<<<< HEAD\nfirst\n=======\nsecond\n>>>>>>> other\n"
SERIES = source_git.SERIES["doid-editor"]


def owl(body):
    return (HEADER + body + ")").encode()


def snapshot(raw, commit="a" * 40):
    return {"commit": commit, "bytes": len(raw), "path": "src/ontology/doid-edit.owl",
            "other_message_numbers": [], "sha256": hashlib.sha256(raw).hexdigest()}, raw


def observed(raw):
    info, raw = snapshot(raw)
    return doid_editor.read(info, raw), info


class EditorTests(unittest.TestCase):
    def test_same_class_different_serialisations_and_locations(self):
        body = FIRST.replace('"Alpha"', '"Alpha"@en') + SECOND.replace('"DOID:1"', '"DOID:1"^^xsd:string')
        first, meta = observed(owl(body + CREATOR + "Declaration(Class(obo:OTHER_2))\n"))
        other, xml_meta = observed(XML)
        self.assertEqual((meta["syntax"], xml_meta["syntax"]), ("functional_owl", "rdf_xml"))
        for view in first, other:
            self.assertEqual({k: v.name for k, v in view.entries.items()}, {"01": "Alpha", "1": "B & C"})
            self.assertEqual(view.licence, "CC0-1.0")
            self.assertEqual(view.conflicts, {})
        self.assertEqual((first.entries["01"].position, first.entries["01"].creator_line), (11, 15))
        self.assertEqual((other.entries["01"].position, other.entries["01"].creator_line), (3, 3))
        self.assertEqual(other.entries["1"].position, 4)
        self.assertIsNone(other.entries["1"].creator_line)
        retired, _ = observed(owl(body + RETIRED))
        self.assertEqual((retired.entries["1"].state, retired.entries["1"].name), ("inactive", None))
        removed = XML.replace(b"</rdfs:label>", b'</rdfs:label><owl:deprecated '
                              b'rdf:datatype="http://www.w3.org/2001/XMLSchema#boolean">true</owl:deprecated>')
        retired, _ = observed(removed)
        self.assertEqual(retired.entries["01"].state, "inactive")
        self.assertIsNone(retired.entries["01"].creator_line)

    def test_contradictory_identifiers_do_not_transfer_evidence(self):
        current = owl(FIRST + SECOND + CREATOR)
        for raw, position in ((current, 10), (XML, 3)):
            bad, info = observed(raw.replace(b"DOID:01", b"DOID:1"))
            self.assertEqual(info["issues"], {"contradictory_identifier": 1})
            self.assertEqual(bad.conflicts, {"01": [position], "1": [position]})
            self.assertEqual(bad.entries["01"].state, "identifier_mismatch")
            self.assertIsNone(bad.entries["01"].name)
            self.assertIsNone(bad.entries["01"].creator_line)
            self.assertEqual(bad.entries["1"].name, "B & C")
            for broken in (b"DOID_01", b" DOID:01"):
                malformed, report = observed(raw.replace(b"DOID:01", broken))
                self.assertEqual(report["issues"], {"malformed_identifier": 1})
                self.assertEqual(malformed.conflicts, {"01": [position]})
                self.assertIsNone(malformed.entries["01"].name)
        for subject in (":DOID_01", "<http://purl.obolibrary.org/obo/DOID:01>",
                        "<http://purl.obolibrary.org/obo/doid/DOID_01>",
                        "<http://purl.obolibrary.org/obo/doid.owl/DOID_01>"):
            foreign = FIRST.replace("obo:DOID_01", subject)
            obs, info = observed(owl(foreign + SECOND))
            self.assertEqual(info["issues"], {"non_native_subject": 1})
            self.assertEqual(obs.conflicts, {"01": [9, 10]})
            self.assertEqual(set(obs.entries), {"1"})
            with_native, _ = observed(owl(foreign.replace('"Alpha"', '"Unknown"') + FIRST))
            self.assertEqual(with_native.entries["01"].name, "Alpha")
            self.assertEqual(with_native.conflicts, {"01": [9, 10]})
            other_target, _ = observed(owl(foreign.replace('"DOID:01"', '"DOID:1"') + SECOND))
            self.assertEqual(other_target.conflicts, {"01": [9, 10], "1": [10]})

    def test_incomplete_and_ambiguous_assertions_are_local_holds(self):
        declaration, identifier, label = FIRST.splitlines(keepends=True)
        for row, issue, points in [
            (declaration, "incomplete", [9]), (label, "incomplete", [9]),
            (identifier + label, "incomplete", [9, 10]),
            (declaration + label, "incomplete", [9, 10]),
            (FIRST + label.replace("Alpha", "Other"), "multiple_labels", [9, 10, 11, 12]),
            (FIRST.replace('"DOID:01"', '"DOID:01"@en'), "unexpected_language_tag", [10]),
            (FIRST + RETIRED.replace("DOID_1", "DOID_01").replace("^^xsd:boolean", "@en"),
             "unexpected_language_tag", [12]),
        ]:
            with self.subTest(issue=issue, points=points):
                bad = owl(row + SECOND)
                obs, info = observed(bad)
                self.assertEqual(info["issues"], {issue: 1})
                self.assertEqual(obs.conflicts, {"01": points})
                self.assertEqual(obs.entries["01"].state, "ambiguous")
                self.assertIsNone(obs.entries["01"].name)
                self.assertEqual(obs.entries["1"].name, "B & C")
                with self.assertRaises(ValueError):
                    obo_history.editor_entries(bad.decode(), "DOID")
        with self.assertRaises(ValueError):
            observed(owl(FIRST + identifier))
        for body in (declaration + identifier.replace("DOID:01", "DOID:1"),
                     FIRST.replace('"DOID:01"', '"DOID:1"@en'),
                     FIRST.replace('"DOID:01"', '"DOID:01"@en') +
                     RETIRED.replace("DOID_1", "DOID_01").replace("^^xsd:boolean", "@en")):
            with self.assertRaises(ValueError):
                observed(owl(body + SECOND))

    def test_unsupported_syntax_cannot_be_silently_counted(self):
        raw = owl(FIRST + SECOND + CREATOR + RETIRED)
        for form in [
            raw[:-1], HEADER.splitlines(keepends=True)[0].encode() + raw,
            raw.replace(b"terms:license", b"other:license"),
            raw.replace(b"Prefix(obo:=", b"Prefix(obo:=<http://example.org/>)\nPrefix(obo:="),
            raw.replace(b"^^xsd:boolean", b""), raw.replace(b'"true"', b'"false"'),
            raw.replace(b'"Alpha"', b'"Alpha"@fr'), raw.replace(b'"Alpha"', b'"Alpha"^^xsd:boolean'),
            raw.replace(b"Fixture", b" "), raw.replace(b"DOID:01", b"OTHER:01"),
            raw.replace(b"AnnotationAssertion(rdfs:", b"AnnotationAssertion(Annotation(x) rdfs:"),
            raw.replace(b"DOID_01", b"DOID_01a"), raw.replace(b"obo:DOID_01", b"other:DOID_01"),
            owl(FIRST + FIRST), owl(FIRST + 2 * CREATOR), owl(SECOND + 2 * RETIRED), owl(""),
            XML[:-4], XML.replace(b"DOID_1", b"DOID_01"), XML.replace(b"DOID_1", b"DOID:1"),
            XML.replace(b'"en"', b'"fr"'), XML.replace(b"#string", b"#boolean"),
            XML.replace(b"<oio:id>DOID:01</oio:id>", b""), XML.replace(b"dc:license", b"owl:license"),
            XML.replace(b"</rdfs:label>", b"</rdfs:label><rdfs:label>Other</rdfs:label>"),
        ]:
            with self.subTest(form=hashlib.sha256(form).hexdigest()), self.assertRaises(ValueError):
                observed(form)
        for raw in (raw, XML):
            for old, new in [(b"/zero/1.0/", b"/by/4.0/"), (b"doid.owl", b"symp.owl")]:
                with self.subTest(old=old), self.assertRaises(ValueError):
                    observed(raw.replace(old, new))

    def test_quarantine_requires_the_specific_file_commit_and_count(self):
        info, raw = snapshot(CONFLICT)
        with self.assertRaises(ValueError):
            doid_editor.read(info, raw)
        with patch.dict(doid_editor.QUARANTINE, {info["commit"]: (info["sha256"], 1)}):
            self.assertIsNone(doid_editor.read(info, raw))
            self.assertEqual(info["conflict_blocks"], 1)
            for changed in (snapshot(raw, "f" * 40), snapshot(raw + b"\n"), snapshot(owl(FIRST)),
                            (info, raw + raw), (info, raw.replace(b"first", b"other")),
                            (info, raw.replace(b"=======", b"")),
                            (info, raw.replace(b">>>>>>>", b""))):
                with self.subTest(info=changed[0]), self.assertRaises(ValueError):
                    doid_editor.read(*changed)
        for changed, count in ((raw, 2), (raw.replace(b"=======", b""), 1), (raw.replace(b">>>>>>>", b""), 1)):
            info, changed = snapshot(changed)
            with patch.dict(doid_editor.QUARANTINE, {info["commit"]: (info["sha256"], count)}):
                with self.assertRaises(ValueError):
                    doid_editor.read(info, changed)

    def test_unknown_snapshots_do_not_create_false_losses_or_additions(self):
        final = owl(FIRST + SECOND)
        different = owl((FIRST + SECOND).replace("Alpha", "ALPHA"))
        ambiguous = owl(FIRST + SECOND + 'AnnotationAssertion(rdfs:label obo:DOID_1 "B")\n')
        clash = owl((FIRST + SECOND).replace("DOID:01", "DOID:1"))
        data = [owl(FIRST + CREATOR), CONFLICT, CONFLICT, XML, ambiguous, final, different, final, clash, final]
        gap, _ = snapshot(CONFLICT)
        series = replace(SERIES, anchors=(snapshot(final)[0]["sha256"],))
        names = {"01": "Alpha", "1": "B & C"}
        sequence = [snapshot(raw, gap["commit"] if raw == CONFLICT else "b" * 40) for raw in data]
        with patch.dict(doid_editor.QUARANTINE, {gap["commit"]: (gap["sha256"], 1)}), \
                patch.object(source_git, "snapshots", return_value=sequence):
            observations = list(source_history.observations(Path("unused"), series))
        result, ledger, rows = source_history.compare(series, observations, names, {}, {"1"})
        self.assertEqual((result["snapshots"], result["compared"], result["quarantined"]), (10, 8, 2))
        self.assertEqual(result["licences"], {"CC0-1.0": 8})
        self.assertEqual(result["syntax"], {"rdf_xml": 1, "functional_owl": 7})
        self.assertEqual(result["issues"], {"multiple_labels": 1, "contradictory_identifier": 1})
        self.assertEqual((result["snapshots_with_flags"], result["flagged_locations"]), (2, 5))
        self.assertIsNone(ledger[1]["matches"])
        self.assertIsNone(ledger[2]["creator_markers_on_matches"])
        self.assertEqual(ledger[3]["matches"], 2)
        pop, sample = result["population"], result["sample"]
        self.assertNotIn("matched_throughout", pop)
        self.assertEqual(pop["matched_across_readable_files"], 0)
        self.assertEqual(pop["first_match_by_previous_state"], {"start": 1, "unreadable": 1})
        self.assertEqual(pop["interruptions_by_state"], {"different": 1, "ambiguous": 1, "identifier_mismatch": 1})
        self.assertEqual((pop["interruptions"], pop["interrupted_identifiers"]), (3, 2))
        self.assertEqual((pop["creator_on_matching_name"], sample["creator_on_matching_name"]), (1, 0))
        self.assertEqual((pop["flagged_assertions_or_references"], pop["matched_despite_another_conflicting_assertion"]),
                         (2, 1))
        self.assertEqual(sample["interruptions_by_state"], {"ambiguous": 1})
        self.assertEqual(rows[0]["first_match"], 4)
        self.assertEqual([r["state"] for r in rows[0]["runs"]],
                         ["absent", "unreadable", "match", "ambiguous", "match", "match", "match"])
        skipped = rows[0]["runs"][1]
        self.assertEqual((skipped["first"]["snapshot"], skipped["last"]["snapshot"]), (2, 3))
        self.assertIsNone(skipped["first"]["position"])
        for word in ("Alpha", "ALPHA", "Fixture", "B & C", "HEAD", "======="):
            self.assertNotIn(word, json.dumps([result, ledger, rows]))
        for seq in (observations[1:], observations[:-8], observations[:-1], [*observations, observations[1]]):
            with self.assertRaises(ValueError):
                source_history.compare(series, seq, names, {}, set())

    def test_matching_names_on_both_sides_of_a_gap(self):
        start, gap, end = snapshot(owl(FIRST + SECOND)), snapshot(CONFLICT), snapshot(XML)
        before = observed(start[1])[0]
        after = observed(end[1])[0]
        snapshots = [(start[0], before), ({**gap[0], "conflict_blocks": 1}, None), (end[0], after)]
        series = replace(SERIES, anchors=(end[0]["sha256"],))
        result, _, _ = source_history.compare(series, snapshots, {"01": "Alpha", "1": "B & C"}, {}, set())
        self.assertEqual(result["population"]["matched_across_readable_files"], 2)
        self.assertEqual(result["population"]["interruptions"], 0)
        with self.assertRaises(ValueError):
            source_history.compare(replace(series, anchors=(gap[0]["sha256"],)), snapshots,
                                   {"01": "Alpha", "1": "B & C"}, {}, set())
