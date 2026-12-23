# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Synthetic tests for excluded wording, ambiguity and changed match counts (OCT-H2, OCT-H3)."""

import json
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from tools.pilot import alternative_sources as src, alternatives as alt, emergency, investigations as inv, releases, usage


def rdf(text, version="1"):
    return (f'<rdf:RDF xmlns:rdf="{inv.RDF[1:-1]}" xmlns:owl="{inv.OWL[1:-1]}" '
            'xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#" '
            f'xmlns:obo="{inv.OBO}" xmlns="{inv.NCIT}"><owl:Ontology>'
            f'<owl:versionInfo>{version}</owl:versionInfo></owl:Ontology>{text}</rdf:RDF>').encode()


def claim(text, kind, source="NCI", code="C1", extra=""):
    return (f'<owl:Axiom><owl:annotatedSource rdf:resource="{inv.NCIT}{code}"/>'
            f'<owl:annotatedProperty rdf:resource="{inv.NCIT}P90"/>'
            f'<owl:annotatedTarget>{text}</owl:annotatedTarget>'
            f'<P383>{kind}</P383><P384>{source}</P384>{extra}</owl:Axiom>')


def subject(code, *lines):
    return (f'<owl:Class rdf:about="{inv.NCIT}{code}">'
            + "".join(f"<P90>{line}</P90>" for line in lines) + "</owl:Class>")


class AlternativeTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_only_plain_exact_on_active_native_classes_and_same_editor_assertion(self):
        path, editor = self.root / "x.obo", self.root / "edit.owl"
        text = """[Term]
id: TEST:01
name: First
synonym: "Other" EXACT []
synonym: "Other" EXACT []
synonym: "Questionnaire 1" EXACT []
synonym: " Leading" EXACT []
synonym: "Two" RELATED []
synonym: "Three" NARROW []
synonym: "Four" BROAD []
synonym: "Five" EXACT TYPE:1 []
synonym: "Six" EXACT [OTHER:1]
synonym: "Seven" EXACT [] {comment="Other"}
[Term]
id: TEST:2
name: End
is_obsolete: true
synonym: "Old" EXACT []
[Term]
id: OTHER:01
name: Extra
synonym: "Imported" EXACT []
"""
        path.write_text(text)
        assertions = "".join(f'AnnotationAssertion(oboInOwl:hasExactSynonym obo:TEST_01 "{word}")\n'
                             for word in ("Other", " Leading", "Questionnaire 1", "Other"))
        with patch.object(src.obo_history, "editor_lines"):
            editor.write_text(assertions)
            found = src.obo(path, "TEST", editor)
            self.assertEqual(found.rows, {"01": ["First", "Other", "Other"]})
            self.assertEqual(found.counts(), {"preferred": 1, "alternatives": 2, "with_alternatives": 1,
                                              "excluded": {"other_scope": 3, "qualified_exact": 3,
                                                           "quarantined_text": 1, "hold": 1}})
            for edit in (assertions.split("\n", 1)[1], assertions.replace("_01", "_1"),
                         assertions.replace("Other", "OTHER"), assertions.replace(" Leading", "Leading")):
                editor.write_text(edit)
                with self.assertRaisesRegex(ValueError, "editor"):
                    src.obo(path, "TEST", editor)
        for line in ('"Other" EXACT', '"O\\"ther" EXACT []', '"Other" UNKNOWN []'):
            path.write_text(text.replace('"Other" EXACT []', line))
            with self.assertRaisesRegex(ValueError, "syntax"):
                src.obo(path, "TEST")

    def test_only_declared_language_with_eligible_preferred_name(self):
        template = """<root><DisorderList count="2">
<Disorder><OrphaCode>01</OrphaCode><Totalstatus>Aktiv</Totalstatus><FlagValue>1</FlagValue>
<ClassificationLevel id="36547"/><Name lang="de">First</Name>
<SynonymList count="3"><Synonym lang="de">Extra</Synonym><Synonym lang="en">Fallback</Synonym>
<Synonym lang="de"> Space</Synonym></SynonymList></Disorder>
<Disorder><OrphaCode>02</OrphaCode><Totalstatus>Aktiv</Totalstatus><FlagValue>1</FlagValue>
<ClassificationLevel id="36547"/><Name lang="en">Second</Name>
<SynonymList count="1"><Synonym lang="de">Isolated</Synonym></SynonymList></Disorder>
</DisorderList></root>"""

        def names(xml):
            path = self.root / "pack.zip"
            with ZipFile(path, "w") as archive:
                archive.writestr("Orphanet_Nomenclature_Pack_DE/ORPHAnomenclature_de_2026.xml", xml)
            return src.orpha(path, "de", {"01": "A", "02": "B"})

        selected = names(template)
        self.assertEqual(selected.rows, {"01": ["First", "Extra"]})
        self.assertEqual(selected.excluded, {"english_fallback": 1, "quarantined_text": 1, "unavailable_preferred": 1})
        for old, new in (('count="3"', 'count="4"'), ('"de">Extra', '"fr">Extra'),
                         ("Extra", "<other/>"), ("Extra", "Extra</Synonym></SynonymList><SynonymList><Synonym>")):
            with self.subTest(old=old), self.assertRaisesRegex(ValueError, "synonym"):
                names(template.replace(old, new))

    def test_obi_matches_subject_text_language_and_multiplicity(self):
        published, edited = self.root / "published", self.root / "edited"
        alt_line = '<obo:IAO_0000118 xml:lang="en">Other</obo:IAO_0000118>'
        text = (f'<owl:Class rdf:about="{inv.OBO}OBI_001"><rdfs:label>First</rdfs:label>'
                f'<obo:IAO_0000117>Example</obo:IAO_0000117>{alt_line * 2}</owl:Class>')
        published.write_bytes(rdf(text))
        edited.write_bytes(rdf(text))
        self.assertEqual(src.obi(published, edited, {"001": "First"}).rows, {"001": ["First", "Other", "Other"]})
        for old, new in (("001", "1"), ("Other", "other"), (' xml:lang="en"', ""),
                         ('"en"', '"pl"'), (alt_line * 2, alt_line)):
            edited.write_bytes(rdf(text.replace(old, new)))
            with self.assertRaisesRegex(ValueError, "OBI"):
                src.obi(published, edited, {"001": "First"})

    def test_one_nci_literal_can_have_two_kinds_but_needs_matching_evidence(self):
        pt, sy = claim("First", "PT"), claim("First", "SY")
        base = subject("C1", "First")

        def read(xml):
            return src.annotations(BytesIO(rdf(xml)), "1", {"C1": "First"}, current=True)

        kinds, outside = read(sy + base + pt)
        self.assertEqual(kinds, {("C1", "First"): ["SY", "PT"]})
        self.assertEqual(outside, set())
        for piece in (pt * 2, sy, pt + sy.replace("First", "other"), pt.replace("C1", "C2"),
                      pt.replace("P90", "P97"), pt.replace(">NCI<", ">Other<"),
                      claim("First", "PT", extra="<P386>Elsewhere</P386>"), pt + base,
                      pt.replace("<owl:annotatedTarget>", '<owl:annotatedTarget xml:lang="en">'),
                      pt.replace("<P384>", "<P384>NCI</P384><P384>")):
            with self.subTest(piece=piece), self.assertRaises(ValueError):
                read(base + piece)
        with self.assertRaisesRegex(ValueError, "synonym"):
            read(base.replace("<P90>", '<P90 xml:lang="en">') + pt)

    def test_historical_wording_and_class_holds_are_separate(self):
        current = (subject("C1", "First", "Other", "Extra") + claim("First", "PT") + claim("Other", "SY")
                   + claim("Extra", "SY") + subject("C2", "Next", "Other", "Abbr")
                   + claim("Next", "PT", code="C2") + claim("Other", "SY", code="C2") + claim("Abbr", "AB", code="C2"))
        prior = (claim("First", "PT", source="Partner") + claim("Other", "SY", extra="<P386>Alias</P386>")
                 + subject("C1", "First", "Other"))
        paths = {}
        for day, (version, asset) in releases.NCIT_SERIES.items():
            paths[asset] = self.root / asset.filename
            with ZipFile(paths[asset], "w") as archive:
                xml = current if asset == releases.NCIT else (prior if day[:4] in {"2019", "2022"} else "")
                archive.writestr("Thesaurus.owl", rdf(xml, version))
        selected, evidence = src.ncit(paths, {"C1": "First", "C2": "Next"})
        self.assertEqual(selected.rows, {"C1": ["First"], "C2": ["Next", "Other"]})
        self.assertEqual(selected.excluded, {"earlier_source_on_class": 2, "other_type": 1})
        self.assertEqual(selected.screens["stable"], set())
        self.assertEqual(evidence, {"earlier_external_or_subsource_classes": 1, "same_preferred_text": 1,
                                    "same_sy_text": 1, "current_literals_with_multiple_annotations": 0})

    def test_same_nci_preferred_and_alternative_must_keep_their_roles_at_every_date(self):
        paths = {}
        for day, (version, asset) in releases.NCIT_SERIES.items():
            paths[asset] = self.root / asset.filename
            xml = (subject("C1", "One", "Other", "Extra") + claim("One", "PT") + claim("Other", "SY")
                   + claim("Extra", "AB" if day[:4] == "2022" else "SY")
                   + subject("C2", "Two", "Third") + claim("Two", "PT", code="C2") + claim("Third", "SY", code="C2"))
            if day[:4] == "2025":
                xml = xml.replace("Two", "TWO")
            with ZipFile(paths[asset], "w") as archive:
                archive.writestr("Thesaurus.owl", rdf(xml, version))
        selected, _ = src.ncit(paths, {"C1": "One", "C2": "Two"})
        self.assertEqual(selected.screens["stable"], {("C1", "Other")})
        self.assertEqual(selected.counts()["alternatives"], 3)

    def test_measurement_history_compares_both_strings_and_keeps_references_separate(self):
        text = "".join(
            f'[Term]\nid: TEST:{k}\nname: Name{k}\nsynonym: "Extra{k}" EXACT []\n'
            + ("created_by: Example\ncreation_date: 2019\n" if k != 2 else "")
            + ("xref: Example:1\n" if k == 1 else "") for k in range(8)
        )
        before, after = self.root / "before", self.root / "after"
        before.write_text(text.replace("Name3", "NAME3").replace("Extra4", "EXTRA4")
                          .replace("Name5", "Name5\nname: Other").replace("Name6", "Name6 ")
                          .replace('"Extra7" EXACT []', '"Extra7" EXACT [REF:1]'))
        after.write_text(text)
        paths = {releases.CMO: before, releases.MMO: after}
        series = {2019: releases.MMO, 2022: releases.CMO, 2025: releases.MMO, 2026: releases.MMO}
        selected = src.measure(paths, "TEST", series)
        self.assertEqual(selected.counts()["evidence"], {
            "stable": 3, "stable_marked_without_hold": 2, "also_without_reference": 1,
        })
        self.assertEqual(selected.screens["also_without_reference"], {("0", "Extra0")})
        group = {"TEST": selected, "OTHER": src.Names({"0": "Other"})}
        group["OTHER"].add("0", "extra0")
        index = alt.Index.selected(group, ["TEST", "OTHER"])
        report = index.matches({"a": "Extra0", "b": "Extra7"}, {"extra0": 1, "extra7": 1})
        self.assertEqual(report["additional_from_TEST_stable"], {"a"})
        self.assertEqual(report["expanded_unique_both"], {"b"})
        selected.screens["stable"].add(("1", "Elsewhere"))
        with self.assertRaisesRegex(ValueError, "outside"):
            alt.Index.selected(group, ["TEST"])

    def test_maxo_alternative_origins_belong_to_the_exact_literal_and_can_overlap(self):
        def assertion(key, text):
            return ('AnnotationAssertion(<http://www.geneontology.org/formats/oboInOwl#hasExactSynonym> '
                    f'<http://purl.obolibrary.org/obo/MAXO_{key}> "{text}")\n')

        editor, patterns = self.root / "editor", self.root / "patterns"
        files = {"editor": editor, "patterns": patterns}
        selected = {("1", "First"), ("1", "Second"), ("2", "First")}
        editor.write_text(assertion("1", "First") + assertion("1", "Second"))
        patterns.write_text(assertion("2", "First") + assertion("1", "Second"))
        self.assertEqual(src.maxo_locations(selected, files), {
            "editor": {("1", "First")}, "patterns": {("2", "First")}, "editor_and_patterns": {("1", "Second")},
        })
        for change in (assertion("2", "FIRST"), assertion("1", "First"),
                       assertion("2", "First").replace('")', '"@fr)')):
            patterns.write_text(change)
            with self.assertRaisesRegex(ValueError, "MAxO"):
                src.maxo_locations(selected, files)

    def test_a_current_marker_does_not_cover_pattern_alternatives_or_a_flagged_name(self):
        path = self.root / "current"
        path.write_text('[Term]\nid: MAXO:1\nname: First\nsynonym: "Editor" EXACT []\n'
                        'synonym: "Shared" EXACT []\nsynonym: "Pattern" EXACT []\n'
                        '[Term]\nid: MAXO:2\nname: Second scale\nsynonym: "Held" EXACT []\n')
        series = releases.MEASUREMENT_SERIES["MAXO"]
        paths = {a: path for a in (*series.values(), releases.MAXO_EDIT, *releases.MAXO_COMPONENTS.values())}
        locations = {"editor": {("1", "Editor"), ("2", "Held")}, "editor_and_patterns": {("1", "Shared")},
                     "patterns": {("1", "Pattern")}}
        with (patch.object(src.measurements, "maxo_markers", return_value=({"1", "2"}, {"1", "2"}, {})),
              patch.object(src.measurements, "maxo_partition"),
              patch.object(src, "maxo_locations", return_value=locations)):
            group = src.measure(paths, "MAXO", series)
            self.assertEqual(group.screens["stable"], group.pairs())
            self.assertEqual(group.screens["stable_marked_without_hold"], {("1", "Editor")})
            del locations["editor"]
            self.assertEqual(src.measure(paths, "MAXO", series).screens["stable_marked_without_hold"], set())
        with self.assertRaisesRegex(ValueError, "earlier"):
            src.stable_alternatives(group, "MAXO", [])

    def test_compare_repetition_and_shared_spellings_under_four_rules(self):
        report = alt.profile({"01": ["First", "first", "M", "E\u0301  A"], "02": ["m", "FIRST", "É\u00a0A"],
                              "03": ["Straße", "m"], "04": ["STRASSE"]})
        self.assertEqual(report["verbatim"]["expanded_shared"], 1)
        self.assertEqual(report["case_sensitive"]["expanded_shared"], 2)
        self.assertEqual(report["comparison"]["preferred_shared"], 1)
        self.assertEqual(report["comparison"]["expanded_shared"], 4)
        self.assertEqual(report["profile_1"], {
            "preferred_spellings": 4, "preferred_shared": 0, "expanded_spellings": 5, "expanded_shared": 3,
            "shared_with_one_preferred": 2, "shared_only_by_alternatives": 1, "most_identifiers_per_spelling": 3,
            "identifiers_sharing_spelling": 3, "repeated_lines_after_first": 1,
            "identifiers_with_repeated_lines": 1, "identifiers_with_either_problem": 3,
        })

    def test_gp_new_and_lost_uniqueness_count_identifiers_before_rank_or_group(self):
        old, now = self.root / "old", self.root / "new"
        header = "\t".join(usage.HEADER) + "\n"
        old.write_text(header + "11111111\tUnused\t50\t1\t1\n22222222\tSecond\t40\t1\t1\n")
        now.write_text(header + "22222222\tExtra (other)\t20\t1\t1\n33333333\tDelta (finding)\t90\t1\t1\n"
                       "44444444\tFirst (finding)\t80\t1\t1\n55555555\tDELTA (other)\t*\t1\t0\n"
                       "66666666\tOther (finding)\t10\t1\t1\n")
        first, second = src.Names({"1": "First"}), src.Names({"1": "Another"})
        first.rows["1"].extend(["extra", "EXTRA", "DELTA", "Other"])
        second.rows["1"].extend(["FIRST", "Other"])
        index = alt.Index(alt.pooled({"A": first, "B": second}, ["A", "B"]))
        result = alt.gp(old, now, {"two": index}, cut=2)["two"]
        self.assertEqual(result["all"]["additional"]["estimated_additions"], 122.5)
        self.assertEqual(result["all"]["additional_from_A"]["identifiers"], 4)
        self.assertEqual(result["all"]["additional_from_B"]["identifiers"], 1)
        self.assertEqual(result["all"]["additional_verbatim"]["estimated_additions"], 12.5)
        self.assertEqual(result["all"]["additional_first_character"]["estimated_additions"], 32.5)
        self.assertEqual(result["top_2"]["lost_unique"]["estimated_additions"], 80)
        self.assertEqual(result["finding"]["preferred_unique_both"]["identifiers"], 1)
        self.assertEqual(result["finding"]["expanded_unique_both"]["identifiers"], 0)
        self.assertEqual(result["previous_top_2_seen_again"]["gained_unique"]["estimated_additions"], 20)
        self.assertEqual(result["previous_top_2_seen_again"]["identifiers"], 1)
        self.assertEqual(result["all"]["expanded"]["identifiers"], 5)
        self.assertNotIn("Extra", json.dumps(result))
        self.assertNotIn("22222222", json.dumps(result))
        with self.assertRaisesRegex(ValueError, "rank"):
            alt.gp(old, now, {"two": index}, cut=3)

    def test_emergency_counts_one_referent_across_fields_and_keeps_missing(self):
        fields = {"a": emergency.Field({"a": 20, "b": 80, "c": 100}, 200, 0, None),
                  "b": emergency.Field({"d": 5, "b": 15}, 20, 0, None)}
        displays = {"a": {"a": "First (x)", "b": "Second (z)", "c": None},
                    "b": {"d": "first (z)", "b": "Second (z)"}}
        index = alt.Index({"A:1": ["Unused", "First", "second", "SECOND"]})
        result = alt.acute(fields, displays, {"one": index})["one"]
        self.assertEqual(result["a"]["missing_display"]["count"], 100)
        self.assertEqual(result["a"]["additional"]["percent_of_coded"], 50)
        self.assertEqual(result["a"]["expanded_unique_both"]["count"], 80)
        self.assertEqual(result["b"]["gained_unique"]["count"], 15)
        self.assertNotIn("Second", json.dumps(result))

    def test_no_new_fields_or_inputs_for_the_human_samples(self):
        assets = releases.GROUPS["alternatives"]
        self.assertEqual(len(assets), len(set(assets)))
        self.assertEqual(set(assets) - set(releases.ALTERNATIVE_SOURCES),
                         {releases.GP_2024, releases.GP_2025, releases.ECDS_2025, *releases.LABORATORIES.values()})
        self.assertEqual(len(assets), 47)
        extra = {*releases.OBO_EDIT.values(), *releases.LANGUAGES.values(), releases.UNITS,
                 *(records[2026] for records in releases.MEASUREMENT_SERIES.values())}
        self.assertTrue(extra <= set(releases.ALTERNATIVE_SOURCES))
        self.assertTrue(extra.isdisjoint(releases.CANDIDATES + releases.INVESTIGATIONS))
        self.assertEqual(src.Names({"key": "First"}).counts(),
                         {"preferred": 1, "alternatives": 0, "with_alternatives": 0, "excluded": {}})
