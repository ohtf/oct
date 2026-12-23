# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Synthetic checks for comparisons outside the two private review pools."""

import csv
import gzip
import json
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.pilot import measurements as m, releases, sources, triage, usage


def term(key, text):
    return f"[Term]\nid: X:{key}\nname: {text}\n"


def item(key, text, prefix="X"):
    return sources.Candidate(prefix, key, text, None)


HEADER = """Prefix(dce:=<http://purl.org/dc/elements/1.1/>)
Prefix(dcterms:=<http://purl.org/dc/terms/>)
Prefix(owl:=<http://www.w3.org/2002/07/owl#>)
Prefix(rdfs:=<http://www.w3.org/2000/01/rdf-schema#>)
Prefix(xsd:=<http://www.w3.org/2001/XMLSchema#>)
Ontology(<http://purl.obolibrary.org/obo/maxo.owl>
Annotation(dcterms:license <https://creativecommons.org/licenses/by/4.0/>)
"""


class MeasurementTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "sample.obo"

    def test_history_quarantines_edge_spaces_and_multiple_names_even_when_one_agrees(self):
        data = (term("01", "Alpha") + term("1", "Beta ") + term("2", "\u00a0Gamma") + term("3", "Alpha")
                + "name: Beta\n" + term("4", "Four") + "is_obsolete: true\n"
                + term("5", "Two  words") + "[Typedef]\nid: X:6\nname: Ignored\n")
        for compressed in [False, True]:
            raw = data.replace("\n", "\r\n").encode()
            path = self.path.with_suffix(".gz") if compressed else self.path
            path.write_bytes(gzip.compress(raw) if compressed else raw)
            self.assertEqual(m.historical(path, "X"), (
                {"01": "Alpha", "5": "Two  words"},
                {"active": 5, "multiple_names_excluded": 1, "edge_space_excluded": 2},
            ))
        # Quarantine applies only to historical comparisons. The source reader still rejects these.
        with self.assertRaises(ValueError):
            sources.obo_names(self.path, "X")
        for bad in (term("01", "Again"), term("2", "Wrong ! Syntax"), term("2", ""),
                    term("3", "Third") + "is_obsolete: 0\n", "[Term]\nid: X:2\n",
                    term("2", "Second") + "is_obsolete:true\n", term("2", "Second") + "name:extra\n",
                    term("2", "Second") + " is_obsolete: true\n",
                    "[Term]\nid: Y:3\nname: Other\n", term("4", "Four") + "id: X:5\n"):
            self.path.write_text(term("01", "One") + bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                m.historical(self.path, "X")

    def test_stability_requires_exact_active_identity_in_every_snapshot(self):
        data = (term("1", "Alpha") + term("2", "Second") + term("3", "Third") + "xref: Ref:12\n"
                + term("4", "Fourth score") + term("5", "Fifth") + term("6", "Six"))
        self.path.write_text(data)
        current = sources.obo_records(self.path, "X")
        interim = self.root / "middle"
        interim.write_text(data.replace("Alpha", "ALPHA").replace("Second\n", "Second\nis_obsolete: true\n"))
        summary, groups = m.evidence("X", current, {"1", "2", "3", "4", "5"},
                                     {2019: self.path, 2022: interim, 2025: self.path})
        self.assertEqual(summary["earlier"][2019]["same_identifier_and_name"], 6)
        self.assertEqual(summary["earlier"][2022]["same_identifier_and_name"], 4)
        self.assertEqual(groups["stable"], {"X:3", "X:4", "X:5", "X:6"})
        self.assertEqual(groups["marked_without_hold"], {"X:1", "X:2", "X:3", "X:5"})
        self.assertEqual(groups["stable_marked_without_hold"], {"X:3", "X:5"})
        self.assertEqual(groups["also_without_reference"], {"X:5"})
        self.assertNotIn("Alpha", json.dumps(summary))

    def test_editor_requires_matching_declared_label_and_creator_on_same_subject(self):
        self.path.write_text("".join(term(str(i), t) for i, t in enumerate(["Alpha", "Beta", "Third", "Fourth"])))
        current = sources.obo_records(self.path, "X")
        editor = self.root / "editor.owl"
        iri = "<http://purl.obolibrary.org/obo/MAXO_"
        author = "<https://orcid.org/0000-0000-0000-0000>"
        data = (HEADER + f"Declaration(Class({iri}0>))\nDeclaration(Class({iri}1>))\nDeclaration(Class({iri}2>))\n"
                + f'AnnotationAssertion(rdfs:label {iri}0> "Alpha"@en)\nAnnotationAssertion(rdfs:label {iri}1> "Beta")\n'
                + f'AnnotationAssertion(rdfs:label {iri}3> "Fourth")\nAnnotationAssertion(rdfs:label {iri}4> "Fifth")\n'
                + f"AnnotationAssertion(dcterms:creator {iri}0> {author})\n"
                + f"AnnotationAssertion(dce:creator {iri}2> {author})\n"
                + f"AnnotationAssertion(dcterms:creator {iri}3> {author})\n")
        editor.write_text(data)
        self.assertEqual(m.maxo_markers(editor, current), (
            {"0"}, {"0", "1", "3"}, {"editor_labels": 4, "matching_active_labels": 3, "matching_declared": 2},
        ))
        for bad in (data.replace("@en", "@xx"), data.replace("Alpha", "ALPHA"), data.replace("4.0/", "3.0/"),
                    data.replace("orcid.org/", "example.org/"), data.replace("orcid.org/", "orcidXorg/"),
                    data + "Prefix(rdfs:=<https://example.org/>)\n", data + HEADER,
                    data + f'Declaration(Class({iri}0>))\n',
                    data + f'AnnotationAssertion(rdfs:label {iri}0> "Alpha")\n',
                    data + f'AnnotationAssertion(owl:deprecated {iri}0> "true"^^xsd:boolean)\n'):
            editor.write_text(bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                m.maxo_markers(editor, current)

    def test_production_files_must_partition_the_active_release_verbatim(self):
        self.path.write_text(term("1", "Alpha") + term("2", "Beta") + term("3", "Gamma"))
        current = sources.obo_records(self.path, "X")
        paths = {"patterns": self.root / "p", "template": self.root / "t"}
        prefix = "AnnotationAssertion(rdfs:label <http://purl.obolibrary.org/obo/MAXO_"
        paths["patterns"].write_text(HEADER + prefix + '2> "Beta")\n')
        paths["template"].write_text(HEADER + prefix + '3> "Gamma")\n')
        self.assertEqual(m.maxo_partition(current, {"1"}, paths),
                         {"editor": {"MAXO:1"}, "patterns": {"MAXO:2"}, "template": {"MAXO:3"}})
        with self.assertRaisesRegex(ValueError, "unaccounted"):
            m.maxo_partition(current, set(), paths)
        with self.assertRaisesRegex(ValueError, "overlap"):
            m.maxo_partition(current, {"1", "2"}, paths)
        paths["template"].write_text(HEADER + prefix + '2> "Beta")\n' + prefix + '3> "Gamma")\n')
        with self.assertRaisesRegex(ValueError, "overlap"):
            m.maxo_partition(current, {"1"}, paths)
        for bad in ('1> "Alpha")', '2> "Beta")', '3> "gamma")', '4> "Fourth")'):
            paths["template"].write_text(HEADER + prefix + bad + "\n")
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                m.maxo_partition(current, {"1"}, paths)

    def test_ambiguity_across_sources_groups_and_activity_survives_evidence_filters(self):
        with self.path.open("w", newline="") as output:
            writer = csv.writer(output, delimiter="\t")
            writer.writerow(usage.HEADER)
            entries = [("Alpha", 100), ("PRIVATE", 80), ("Gamma", 40), ("Two  Words", 20), ("Never", 10)]
            for i, (text, count) in enumerate(entries):
                writer.writerow([str(11000 + i), text + " (procedure)", count, 1, 1])
            writer.writerow(["22000", "alpha (finding)", "*", 1, 0])
        rows = [item("0", "alpha"), item("1", "PRIVATE"), item("2", "gamma"), item("3", "Two Words")]
        groups = {"one": rows, "two": rows + [item("1", "private", "Y")]}
        checks = {"two": {"marked": {"X:1", "X:2"}}}
        results = m.gp(self.path, groups, checks, detailed=True, cut=2)
        self.assertEqual(results["one"]["top_2"]["unique_both"]["estimated_additions"], 80)
        self.assertEqual(results["two"]["top_2"]["unique_both"]["estimated_additions"], 0)
        self.assertEqual(results["two"]["all"]["normalised"]["estimated_additions"], 242.5)
        scope = results["two"]["procedure"]
        self.assertEqual(scope["estimated_additions"], 250)
        self.assertEqual(scope["normalised"]["identifiers"], 4)
        self.assertEqual(scope["first_character"]["estimated_additions"], 220)
        self.assertEqual(scope["verbatim"]["estimated_additions"], 80)
        self.assertEqual(scope["unique_both"]["estimated_additions"], 60)
        self.assertEqual(scope["marked"]["normalised"]["estimated_additions"], 120)
        self.assertEqual(scope["marked"]["unique_both"]["estimated_additions"], 40)
        for private in ("11000", "X:1", "Alpha", "PRIVATE", "Never", "Gamma"):
            self.assertNotIn(private, json.dumps(results))
        with self.assertRaises(ValueError):
            m.gp(self.path, {"bad": rows * 2}, {}, detailed=False, cut=2)
        with self.assertRaises(ValueError):
            m.gp(self.path, groups, checks, detailed=False, cut=7)

    def test_concentration_orders_only_matched_identifiers_and_retains_all_denominators(self):
        with self.path.open("w", newline="") as output:
            writer = csv.writer(output, delimiter="\t")
            writer.writerow(usage.HEADER)
            for i in range(1, 13):
                writer.writerow([str(i), f"Tag {i} (observable entity)", i * 10, 1, 1])
        groups = {"X": [item(str(i), f"Tag {i}") for i in range(1, 12)]}
        scope = m.gp(self.path, groups, {}, detailed=True, cut=10)["X"]["observable entity"]
        self.assertEqual(scope["largest_ten"]["estimated_additions"], 650)
        self.assertEqual(scope["after_largest_ten"]["estimated_additions"], 10)
        self.assertAlmostEqual(scope["after_largest_ten"]["percent"], 100 * 10 / 780)
        earlier = m.gp(self.path, groups, {}, detailed=False, cut=10)
        self.assertEqual(list(earlier["X"]), ["observable entity"])
        self.assertEqual(earlier["X"]["observable entity"]["unique_both"], scope["normalised"])

    def test_sources_are_ineligible_for_authoring(self):
        assets = set(releases.GROUPS["measurements"])
        for group in ("candidates", "investigations"):
            self.assertTrue(assets.isdisjoint(releases.GROUPS[group]))
        self.assertEqual(set(releases.MEASUREMENT_SERIES), {"CMO", "MMO", "MAXO"})
        for series in releases.MEASUREMENT_SERIES.values():
            self.assertEqual(set(series), {2019, 2022, 2025, 2026})
            self.assertTrue(set(series.values()) <= assets)
        self.assertTrue({releases.MAXO_EDIT, *releases.MAXO_COMPONENTS.values(), releases.UNITS,
                         *releases.GP_SERIES} <= assets)
        for prefix in ("CMO", "MMO", "MAXO", "UO"):
            rows = [item("1", "Marker", prefix)]
            with self.subTest(prefix=prefix), self.assertRaises(ValueError):
                triage.write_queue(self.root, "queue", date(2026, 12, 7), rows, triage.Index(rows))
            self.assertFalse((self.root / "queue").exists())
