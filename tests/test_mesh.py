# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H2 and OCT-H3: synthetic English MeSH records. No source content or network."""

import gzip
import json
import unittest
from collections import Counter
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import alternative_sources, alternatives, emergency, mesh, mesh_wording, releases, sources


def yes(value):
    return "Y" if value else "N"


def line(number, text, *, preferred=False, heading=False, permuted=False, tag="NON", thesauri=("NLM (2018)",)):
    origins = "".join(f"<ThesaurusID>{v}</ThesaurusID>" for v in thesauri)
    refs = "" if permuted else f"<ThesaurusIDlist>{origins}</ThesaurusIDlist>"
    return (f'<Term ConceptPreferredTermYN="{yes(preferred)}" IsPermutedTermYN="{yes(permuted)}" '
            f'LexicalTag="{tag}" RecordPreferredTermYN="{yes(heading)}"><TermUI>T{number:06}</TermUI>'
            f'<String>{text}</String>{refs}</Term>')


def concept(number, text, extra="", *, main=True, **options):
    item = line(number, text, preferred=True, heading=main, **options)
    return (f'<Concept PreferredConceptYN="{yes(main)}"><ConceptUI>M{number:07}</ConceptUI>'
            f'<ConceptName><String>{text}</String></ConceptName><TermList>{extra}{item}</TermList></Concept>')


def record(number, text, extra="", *, related="", category="E", **options):
    element = concept(number, text, extra, **options)
    return (f'<DescriptorRecord DescriptorClass="1"><DescriptorUI>D{number:06}</DescriptorUI>'
            f'<DescriptorName><String>{text}</String></DescriptorName><TreeNumberList><TreeNumber>B03.100.2</TreeNumber>'
            f'<TreeNumber>{category}01</TreeNumber></TreeNumberList><ConceptList>{related}{element}</ConceptList>'
            '</DescriptorRecord>')


def xml(body, year=2027):
    return (f'<?xml version="1.0"?>\n<!DOCTYPE DescriptorRecordSet SYSTEM '
            f'"https://www.nlm.nih.gov/databases/dtd/nlmdescriptorrecordset_{year}0101.dtd">\n'
            f'<DescriptorRecordSet LanguageCode="eng">{body}</DescriptorRecordSet>').encode()


def read(body):
    return mesh.read(BytesIO(xml(body)), 2027)


class MeshTests(unittest.TestCase):
    def test_pins_stay_outside_the_pools_and_original_comparison(self):
        files = tuple(releases.MESH.values())
        self.assertEqual(set(releases.MESH), {str(y) for y in range(2019, 2028)} | {"2022V2"})
        self.assertEqual(releases.GROUPS["mesh"], (*files, *releases.GROUPS["alternatives"]))
        self.assertEqual(len(set(releases.GROUPS["mesh"])), 57)
        self.assertEqual(sum(f.size for f in releases.GROUPS["mesh"]), 918939183)
        for name, group in releases.GROUPS.items():
            if name != "mesh":
                self.assertTrue(set(group).isdisjoint(files))
        for version, asset in releases.MESH.items():
            suffix = "MESH_FILES/xmlmesh/desc2027.xml" if version == "2027" else f"{version[:4]}/xmlmesh/desc{version}.gz"
            self.assertEqual(asset.url, "https://nlmpubs.nlm.nih.gov/projects/mesh/" + suffix)
        self.assertNotIn("MESH", sources.ALL_SOURCES)

    def test_keep_concepts_separate_even_within_one_record_and_drop_all_permutations(self):
        related = concept(2, "Other", line(3, "Third") + line(2, "Generated", permuted=True), main=False)
        body = record(1, "Main", line(4, "Fourth") + line(4, "Fourth auto", permuted=True), related=related)
        for i in range(2, 5):
            body += record(i + 10, "Outside").replace('Class="1"', f'Class="{i}"')
        data = read(body)
        keys, info = data.screen()
        self.assertEqual(mesh_wording.rows(data, keys), {
            "MESH:M0000001": ["Main", "Fourth"], "MESH:M0000002": ["Other", "Third"],
        })
        self.assertEqual(info["topical_permutations"], 2)
        self.assertEqual(info["descriptors_by_class"], dict.fromkeys("1234", 1))
        self.assertEqual(info["topical"], {"headings": 1, "preferred": 2, "alternatives": 2, "with_alternatives": 2})
        self.assertEqual(data.category_e, {"D000001"})
        self.assertEqual(data.lines["T000003"].concept, "M0000002")
        self.assertFalse(data.lines["T000003"].main)
        self.assertEqual(read(record(1, "Test", category="A")).category_e, set())

    def test_check_root_language_version_and_structure(self):
        body = record(1, "Main")
        for value in (xml(body, 2026), xml(body).replace(b'eng"', b'fre"'), xml(body).replace(b'LanguageCode', b'lang'),
                      xml(body).replace(b"DescriptorRecordSet Language", b"Other Language"), xml(body)[:-10],
                      xml(""), xml("<Extra/>" + body), xml("<Other>" + body + "</Other>"),
                      xml(body.replace('Class="1"', 'Class="2"')), xml(body + body)):
            with self.subTest(value=value[:170]), self.assertRaises(ValueError):
                mesh.read(BytesIO(value), 2027)
        with self.assertRaisesRegex(ValueError, "repeated MeSH record"):
            read(body + record(4, "Fourth").replace("D000004", "D000001"))

    def test_reject_contradictory_or_incomplete_records(self):
        body = record(1, "Main", line(2, "Extra"))
        for old, new in [
            ('Class="1"', 'Class="0"'), ("D000001", "000001"), ("M0000001", "M000001"), ("T000001", "T00001"),
            ("T000001", "T000002"), ("M0000001", "M００００００１"),
            ("</ConceptUI>", "</ConceptUI><ConceptUI>M0000002</ConceptUI>"),
            ("<String>Extra</String>", "<String><nested>Extra</nested></String>"),
            ("<String>Extra", '<String lang="fr">Extra'), ("Extra", " Extra"), ("Extra", "A&#9;B"),
            ("<DescriptorName><String>Main", "<DescriptorName><String>MAIN"),
            ("<ConceptName><String>Main", "<ConceptName><String>main"),
            ('PreferredConceptYN="Y"', 'PreferredConceptYN="N"'), ('PreferredConceptYN="Y"', ''),
            ('RecordPreferredTermYN="Y"', 'RecordPreferredTermYN="N"'),
            ('ConceptPreferredTermYN="N"', 'ConceptPreferredTermYN="Y"'),
            ('LexicalTag="NON"', 'LexicalTag="XYZ"'), ('IsPermutedTermYN="N"', 'IsPermutedTermYN="?"'),
            ("B03.100.2", "B03..1"), ("E01", "E010"), ("TreeNumberList", "UnexpectedList"),
            ("ThesaurusIDlist", "Other"), ("</ThesaurusID>", "</ThesaurusID><ThesaurusID>NLM (2018)</ThesaurusID>"),
            ("<ThesaurusID>", "<ThesaurusID/><ThesaurusID>"), ("<ThesaurusID>", "<Extra/><ThesaurusID>"),
        ]:
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                read(body.replace(old, new))
        for invalid in (record(1, "Test", related=concept(2, "Test")),
                        record(1, "Test", related=concept(1, "Test", main=False).replace("T000001", "T000002")),
                        record(2, "Two") + record(1, "One", related=concept(2, "Two", main=False).replace(
                            "T000002", "T000003").replace('ConceptPreferredTermYN="Y"', 'ConceptPreferredTermYN="N"')),
                        record(1, "Test", related=concept(2, "Test", main=False).replace(
                            'ConceptPreferredTermYN="Y"', 'ConceptPreferredTermYN="N"')),
                        record(1, "Test", line(2, "Test", preferred=True, heading=True)),
                        record(1, "Test", line(2, "Other", permuted=True)),
                        record(1, "Test", line(1, "Other", permuted=True, tag="ABB")),
                        record(1, "Test", permuted=True),
                        record(1, "Test", line(1, "Other").replace('IsPermutedTermYN="N"', 'IsPermutedTermYN="Y"')),
                        record(1, "Test", line(2, "Other", permuted=True), related=concept(2, "Same", main=False))):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                read(invalid)

    def test_exclusions_require_dated_nlm_occurrences_and_preferred_wording(self):
        extra = (line(2, "Many", thesauri=("NLM (2017)", "NLM (2027)"))
                 + line(3, "Mixed", thesauri=("NLM (2018)", "Another (2000)"))
                 + line(4, "Later", thesauri=("NLM (2001)", "NLM (2028)"))
                 + line(5, "Unknown", thesauri=("NLM (19XX)",)) + line(6, "Third scale")
                 + line(7, "Grade X") + line(8, "UK", tag="ACR") + line(9, "Trade", tag="TRD")
                 + line(10, "History", tag="HIST") + line(11, "Number", tag="LAB"))
        related = concept(12, "External", line(13, "Also excluded"), main=False, thesauri=("Other (2000)",))
        data = read(record(1, "Main", extra, related=related))
        keys, info = data.screen()
        self.assertEqual(mesh_wording.rows(data, keys), {"MESH:M0000001": ["Main", "Many", "UK"]})
        self.assertEqual(info["excluded_lines"], {
            "later_year": 1, "other_or_undated_thesaurus": 3, "hold": 2, "lexical_tag": 3,
        })
        self.assertEqual(info["also_lacking_preferred"], 1)
        for bad in (set(), {"T000002"}, {"T000001", "T999999"}):
            with self.assertRaises(Exception) as failure:
                mesh_wording.rows(data, bad)
            self.assertIsInstance(failure.exception, ValueError)
            self.assertNotIn("T000", str(failure.exception))
            self.assertNotIn("M000", str(failure.exception))

    def test_check_both_2022_files_and_pair_history_by_exact_identifiers_and_roles(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        paths = {}
        for version, asset in releases.MESH.items():
            first = version == "2022"
            second = version == "2022V2"
            text = "NAME" if second else "Name"
            related = concept(6, "Other", line(7, "Local"), main=False)
            if version == "2025":
                related = related.replace("M0000006", "M0000009")
            body = (record(1, text, line(2, "Alias"), related=related)
                    + record(3, "Fixed", line(4, "Changed", tag="ABB" if first else "NON")
                             + line(5, "Flag", thesauri=("Other (2000)",) if second else ("NLM (2018)",)))
                    + record(8, "Also", line(10, "Old") if first else line(11, "New")))
            if first:
                body += record(12, "Removed")
            if second:
                body += record(13, "Addition", line(14, "Newer"))
            if version == "2021":
                body = body.replace("D000008", "D000009")
            paths[asset] = directory / asset.filename
            data = xml(body, int(version[:4]))
            paths[asset].write_bytes(data if version == "2027" else gzip.compress(data))
        _, selections, summary = mesh.history(paths)
        self.assertEqual(summary["topical_2022_variants"], {
            "concepts_only_in_2022": 1, "concepts_only_in_2022V2": 1,
            "lines_only_in_2022": 2, "lines_only_in_2022V2": 3, "different_fields_on_common_lines": 3,
        })
        self.assertEqual(summary["matching_words_with_earlier_other_or_undated_thesaurus"], 1)
        self.assertEqual(summary["editions"]["2019"]["matching_2027_fields"]["preferred"], 4)
        self.assertEqual(summary["editions"]["2022V2"]["matching_2027_wording"]["alternatives"], 4)
        self.assertEqual(selections["stable_wording"], {"T000003", "T000004", "T000005"})
        self.assertEqual(selections["stable_fields"], {"T000003"})
        self.assertEqual(selections["category_e"], selections["screened"])
        self.assertEqual(len(selections["screened"]), 9)
        self.assertNotIn("Alias", json.dumps(summary))
        self.assertNotIn("T000003", json.dumps(summary))

    def test_history_does_not_follow_an_alternative_to_a_new_role_or_descriptor(self):
        body = record(1, "Main", line(2, "Extra"), related=concept(3, "Third", main=False))
        data = read(body)
        other = read(record(3, "Third", related=concept(1, "Main", line(2, "Extra"), main=False))
                     .replace("D000003", "D000001"))
        swapped = read(record(2, "Extra", line(1, "Main")).replace("M0000002", "M0000001")
                       .replace("D000002", "D000001"))
        for alternate in (other, swapped):
            self.assertNotEqual(data.lines["T000001"].wording(), alternate.lines["T000001"].wording())
            self.assertNotEqual(data.lines["T000002"].wording(), alternate.lines["T000002"].wording())

    def test_uniqueness_uses_all_topical_concepts_full_fields_and_expanded_baselines(self):
        data = read(record(1, "Main", line(2, "Other") + line(3, "OTHER"),
                           related=concept(4, "Second", main=False))
                    + record(5, "External", line(6, "second"), thesauri=("Other (2017)",))
                    + record(7, "Last", line(8, "AB"), category="A"))
        selected = data.screen()[0]
        screens = {"screened": selected, "stable_fields": {"T000001", "T000002"},
                   "stable_wording": {"T000001", "T000002", "T000004"},
                   "category_e": selected - {"T000007", "T000008"}}
        names = {s: alternative_sources.Names({"1": s}) for s in [*sources.ALL_SOURCES, *releases.MEASUREMENT_SERIES]}
        names["DOID"].add("1", "Main")
        names["NCIT"].add("1", "External")
        names["MMO"].add("1", "Last")
        indices, profiles = mesh_wording.compare(data, screens, names)
        self.assertEqual(profiles["all_topical"]["comparison"]["expanded_shared"], 1)
        self.assertEqual(profiles["alone"]["comparison"]["expanded_shared"], 0)
        self.assertEqual(profiles["nine"]["profile_1"]["expanded_shared"], 2)
        bodies = dict(enumerate(["Main", "other", "Second", "External", "Last", "Ab", "New", "NEW", "A"]))
        counts = Counter(v.lower() for v in bodies.values())
        counts["last"] += 1
        six = indices["six"].matches(bodies, counts)
        self.assertEqual(six, {
            "baseline": {0, 3}, "expanded": {0, 1, 2, 3, 4, 5}, "additional": {1, 2, 4, 5},
            "baseline_unique_both": {0, 3}, "expanded_unique_both": {1, 5},
            "lost_unique": {0, 3}, "gained_unique": {1, 5}, "lost_only_to_excluded": {3},
            "additional_verbatim": {2, 4}, "additional_first_character": {1, 2, 4},
            "additional_preferred": {2, 4}, "additional_heading": {4}, "additional_heading_unique": set(),
            "additional_category_e": {1, 2}, "additional_category_e_unique": {1},
            "additional_stable_wording": {1, 2}, "additional_stable_wording_unique": {1},
            "additional_stable_fields": {1}, "additional_stable_fields_unique": {1},
        })
        self.assertEqual(indices["alone"].matches(bodies, counts)["additional"], {0, 1, 2, 4, 5})
        nine = indices["nine"].matches(bodies, counts)
        self.assertEqual(nine["additional"], {1, 2, 5})
        self.assertEqual(nine["baseline_unique_both"], {0, 3})
        keep = indices["six"].matches({"a": "SYMP", "b": "AB"}, {"symp": 1, "ab": 1})
        self.assertEqual(keep["expanded_unique_both"], {"a", "b"})
        self.assertEqual(keep["gained_unique"], {"b"})
        fields = {"A": emergency.Field({"a": 10, "b": 40}, 50, 0, None),
                  "B": emergency.Field({"c": 10, "d": 20}, 30, 0, None)}
        displays = {"A": {"a": "Other (first)", "b": None}, "B": {"c": "Other", "d": "AB"}}
        check = alternatives.acute(fields, displays, indices)["nine"]
        self.assertEqual(check["A"]["additional"]["percent_of_coded"], 20)
        self.assertEqual(check["A"]["additional_stable_fields_unique"]["count"], 0)
        self.assertEqual(check["B"]["additional_verbatim"]["identifiers"], 2)
        self.assertEqual(check["B"]["gained_unique"]["count"], 20)
        self.assertNotIn("Other", json.dumps(check))
        for keys in ({"T000005"}, {"T000002"}):
            with self.assertRaisesRegex(ValueError, "screen"):
                mesh_wording.compare(data, dict(screens, stable_fields=keys), names)

    def test_changed_input_stops_before_comparison(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        (directory / releases.MESH["2019"].filename).write_bytes(b"changed")
        with patch.object(mesh, "history") as history, self.assertRaisesRegex(ValueError, "unexpected input"):
            mesh_wording.analyse(directory)
        history.assert_not_called()
