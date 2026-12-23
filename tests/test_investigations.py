# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Synthetic field and review tests. No real descriptions or identifiers required."""

import json
import tempfile
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from tools.pilot import investigations, releases, review, sources, triage


def rdf(body):
    return (
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
        'xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#" '
        'xmlns:owl="http://www.w3.org/2002/07/owl#" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" '
        f'xmlns:obo="{investigations.OBO}" xmlns="{investigations.NCIT}">'
        + body + '</rdf:RDF>'
    ).encode()


def obi(key, text="Sample", editor="Tester", extra=""):
    return (f'<owl:Class rdf:about="{investigations.OBO}{key}"><rdfs:label xml:lang="en">{text}</rdfs:label>'
            f'<obo:IAO_0000117>{editor}</obo:IAO_0000117>{extra}</owl:Class>')


def nci(name="Sample", extra=""):
    return (f'<owl:Class rdf:about="{investigations.NCIT}C0000"><NHC0>C0000</NHC0><P106>Finding</P106>'
            f'<P108>{name}</P108><P90>{name}</P90>{extra}</owl:Class>')


def annotation(name="Sample", provider="NCI", kind="PT", prop="P90", extra=""):
    return (f'<owl:Axiom><owl:annotatedSource rdf:resource="{investigations.NCIT}C0000"/>'
            f'<owl:annotatedProperty rdf:resource="{investigations.NCIT}{prop}"/>'
            f'<owl:annotatedTarget>{name}</owl:annotatedTarget>'
            f'<P383>{kind}</P383><P384>{provider}</P384>{extra}</owl:Axiom>')


VERSION = '<owl:Ontology><owl:versionInfo>26.11e</owl:versionInfo></owl:Ontology>'


class InvestigationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_obi_requires_editor_and_release_agreement(self):
        current, edits, old = (self.root / n for n in ("current", "edits", "old"))
        current.write_bytes(rdf("".join(obi(f"OBI_00{i}") for i in range(7))
                                + obi("OBI_007", extra="<owl:deprecated>true</owl:deprecated>")))
        edits.write_bytes(rdf(
            obi("OTHER_000") + obi("OBI_000") + obi("OBI_001", editor=" ")
            + obi("OBI_002", extra="<dc:source>External</dc:source>") + obi("OBI_003", text="Changed")
            + obi("OBI_004") + obi("OBI_007")
        ))
        old.write_bytes(rdf(obi("OBI_000") + obi("OBI_004", text="Previous")))
        self.assertEqual(list(investigations.obi(current, edits, old)), [
            ("000", "Sample", True, "editor-file"), ("004", "Sample", False, "editor-file")
        ])
        for bad in (obi("OBI_000") * 2, obi("OBI_1", extra="<rdfs:label>B</rdfs:label>"),
                    obi("OBI_1").replace('lang="en"', 'lang="en" rdf:resource="other"'),
                    obi("OBI_1").replace('lang="en"', 'lang="fr"'), obi("OBI_invalid")):
            current.write_bytes(rdf(bad))
            with self.assertRaises(ValueError):
                investigations.obi_names(current)

    def test_nci_positive_requires_matching_subject_property_text_and_source(self):
        for body in (nci() + annotation(), annotation() + nci()):
            result = investigations.ncit_names(BytesIO(rdf(VERSION + body)))
            self.assertEqual(result, {"C0000": ("Sample", "finding")})
        for body in (nci(), nci() + annotation("Different"), nci() + annotation(kind="SY"),
                     nci() + annotation(provider="OTHER"), nci() + annotation(prop="P97"),
                     nci() + annotation().replace("C0000", "C0001"), nci() + annotation() * 2,
                     nci() + annotation() + annotation("Other", provider="Elsewhere"),
                     nci() + annotation(extra="<P386>Partner</P386>"),
                     nci("Sample v8") + annotation("Sample v8"),
                     nci().replace("<P90>", '<P90 xml:lang="fr">') + annotation(),
                     nci().replace("<P90>Sample</P90>", "") + annotation()):
            with self.subTest(body=body):
                self.assertEqual(investigations.ncit_names(BytesIO(rdf(VERSION + body))), {})

    def test_nci_omits_mixed_status_and_partner_content(self):
        for tag in ("P310", "P322", "P325", "P375", "A8", "owl:deprecated", "P106"):
            body = nci(extra=f"<{tag}>X</{tag}>") + annotation()
            with self.subTest(tag=tag):
                self.assertEqual(investigations.ncit_names(BytesIO(rdf(VERSION + body))), {})
        for body in (nci(), VERSION + nci() * 2, VERSION + nci().replace("<NHC0>C0000", "<NHC0>C0001"),
                     VERSION + nci() + annotation(extra="<owl:annotatedSource/>"),
                     VERSION + nci() + annotation(extra="<owl:annotatedProperty/>"),
                     VERSION.replace("</owl:Ontology>", "<owl:versionInfo>26.11e</owl:versionInfo></owl:Ontology>")):
            with self.assertRaises(ValueError):
                investigations.ncit_names(BytesIO(rdf(body)))

    def test_nci_earlier_other_source_requires_the_same_subject_property_and_verbatim_target(self):
        for form, expected in (
            (annotation(provider="Partner"), (2,)),
            (annotation(provider="Partner", kind="SY"), (2,)),
            (annotation(provider="Partner", prop="P97"), ()),
            (annotation("sample", provider="Partner"), ()),
            (annotation("Other", provider="Partner"), ()),
        ):
            with self.subTest(form=form):
                stream = BytesIO(rdf(VERSION + form + nci(extra="<A8>Other</A8>") + annotation()))
                selected, excluded = investigations.ncit_screen(stream, "26.11e", {"C0000": "Sample"})
                self.assertEqual(selected, {})
                self.assertEqual(excluded, {
                    "C0000": investigations.Exclusion(3, True, ("A8", "P384"), expected)
                })
        other = annotation(provider="Partner").replace("C0000", "C0001")
        stream = BytesIO(rdf(VERSION + nci() + other + annotation()))
        selected, excluded = investigations.ncit_screen(stream, "26.11e", {"C0000": "Sample"})
        self.assertEqual(excluded, {})
        self.assertEqual(selected, {"C0000": investigations.Record("Sample", "finding", 2, 4)})
        # The other source may have had the current text even when the earlier preferred name differed.
        stream = BytesIO(rdf(VERSION + nci("Earlier") + annotation("Earlier") + annotation(provider="Partner")))
        _, excluded = investigations.ncit_screen(stream, "26.11e", {"C0000": "Sample"})
        self.assertEqual(excluded, {"C0000": investigations.Exclusion(2, False, ("P384",), (4,))})

    def test_nci_history_compares_only_the_first_field_before_the_pipe(self):
        current = self.root / "current.zip"
        old = self.root / "old.zip"
        with ZipFile(current, "w") as archive:
            archive.writestr("Thesaurus.owl", rdf(VERSION + nci() + annotation()))
        for text, status, match in (("Sample|Other", "", True), ("Other|Sample", "", False),
                                    ("Sample", "Retired_Concept", False)):
            with ZipFile(old, "w") as archive:
                archive.writestr("Thesaurus.txt", f"C0000\t\t\t{text}\t\t\t{status}\tX\nC0001\t\t\tA\t\t\t\tX\n")
            self.assertEqual(list(investigations.ncit(current, old)), [("C0000", "Sample", match, "finding")])
        with ZipFile(old, "w") as archive:
            archive.writestr("Thesaurus.txt", "C0000\t\t\tX\t\t\t\tX\n" * 2)
        with self.assertRaises(ValueError):
            investigations.ncit_history(old)

    def test_new_pool_has_separate_evidence_and_cannot_rewrite_initial_sample(self):
        rows = [sources.Candidate("NCIT", "C0000", "One", True), sources.Candidate("OBI", "01", "Two", False)]
        folder = triage.write_queue(self.root, "additional", date(2026, 12, 7), rows, triage.Index(rows))
        review.prepare(folder, rows)
        metadata = json.loads((folder / "manifest.json").read_text())
        self.assertEqual(metadata["sources"].keys(), {"NCIT", "OBI"})
        self.assertEqual(metadata["sources"]["OBI"]["edits"]["sha256"], releases.OBI_EDIT.sha256)
        self.assertEqual(review.summarise(self.root, "additional", rows)["states"], {"pending": 2})
        first = [sources.Candidate("SYMP", "1", "One", True)]
        with self.assertRaisesRegex(ValueError, "stale"):
            review.verified(folder, first)
        with self.assertRaisesRegex(ValueError, "single"):
            triage.write_queue(self.root, "mixed", date(2025, 1, 1), rows, triage.Index(rows + first))
        self.assertFalse((self.root / "mixed").exists())
