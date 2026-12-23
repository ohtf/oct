# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Synthetic evidence for the second review sample, including OCT-H1 split and merge hazards."""

import hashlib
import json
import unittest
from dataclasses import replace
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from tools.pilot import investigations as inv, investigations_history as h, releases, review, sources, triage


def rdf(body):
    return (f'<rdf:RDF xmlns:rdf="{inv.RDF[1:-1]}" xmlns:owl="{inv.OWL[1:-1]}" '
            f'xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#" xmlns:obo="{inv.OBO}" '
            f'xmlns:dc="http://purl.org/dc/terms/" xmlns="{inv.NCIT}">{body}</rdf:RDF>').encode()


def obi(edited):
    uri = inv.OBO + ("obi/dev/obi-edit.owl" if edited else "obi/obi-base.owl")
    version = "" if edited else (f'<owl:versionIRI rdf:resource="{inv.OBO}obi/2025-12-18/obi-base.owl"/>'
                                 '<owl:versionInfo>2025-12-18</owl:versionInfo>')
    marks = ('<obo:IAO_0000117>Other</obo:IAO_0000117><obo:IAO_0000117>Person</obo:IAO_0000117>'
             '<obo:IAO_0000119 rdf:resource="https://example.org/ref"/><obo:IAO_0000119/>') if edited else ""
    return rdf(f'<owl:Ontology rdf:about="{uri}">{version}'
               '<dc:license>http://creativecommons.org/licenses/by/4.0/</dc:license></owl:Ontology>'
               + ("<owl:AnnotationProperty/>" if edited else "") +
               f'<owl:Class rdf:about="{inv.OBO}OBI_01"><rdfs:label>One</rdfs:label>{marks}</owl:Class>')


def event(action, subject="C01", reference="null", stamp="01-Jan-26"):
    return f"{subject}||{action}|{stamp}|{reference}|\r\n".encode()


class InvestigationHistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_obi_release_and_editor_positions_and_header_checks(self):
        first, second = self.root / "base", self.root / "edited"
        first.write_bytes(obi(False))
        second.write_bytes(obi(True))
        h.check_obi(first, "2025-12-18")
        h.check_obi(second, None)
        self.assertEqual(inv.obi_records(first, second), {
            "01": inv.Record("One", "editor-file", 2, 3, ("Other", "Person"), True)
        })
        for day in ("2019-11-12", None, "2025-12-17"):
            with self.assertRaises(ValueError):
                h.check_obi(first, day)
        for bad in (obi(True).replace(b"/4.0/", b"/3.0/"), obi(True).replace(b"obi-edit", b"other"),
                    obi(True).replace(b"</owl:Ontology>", b"</owl:Ontology><owl:Ontology/>")):
            second.write_bytes(bad)
            with self.assertRaises(ValueError):
                h.check_obi(second, None)

    def test_nci_version_and_ordinal_of_earlier_annotation(self):
        doc = rdf(f'<owl:Ontology><owl:versionInfo>19.12e</owl:versionInfo></owl:Ontology>'
                  f'<owl:Axiom><owl:annotatedSource rdf:resource="{inv.NCIT}C01"/>'
                  f'<owl:annotatedProperty rdf:resource="{inv.NCIT}P90"/><owl:annotatedTarget>One</owl:annotatedTarget>'
                  f'<P384>NCI</P384><P383>PT</P383></owl:Axiom><rdf:Description/>'
                  f'<owl:Class rdf:about="{inv.NCIT}C01"><NHC0>C01</NHC0>'
                  f'<P106>Finding</P106><P108>One</P108><P90>One</P90></owl:Class>')
        self.assertEqual(inv.ncit_screen(BytesIO(doc), "19.12e", {}),
                         ({"C01": inv.Record("One", "finding", 4, 2)}, {}))
        with self.assertRaisesRegex(ValueError, "version"):
            inv.ncit_names(BytesIO(doc))

    def test_intervening_selection_changes_remain_visible(self):
        new = {k: inv.Record(k, "finding", 1, 2) for k in "abcd"}
        old = {**new, "d": replace(new["d"], name="D")}
        mid = {"a": replace(new["a"], name="A"), "b": replace(new["b"], kind="result"),
               "d": new["d"], "other": new["a"]}
        series = {"a": old, "b": mid, "c": new}
        rows = [sources.Candidate("NCIT", k, k, k != "a", kind="finding") for k in new]
        self.assertEqual(h.changes(mid, new), {
            "entered": 1, "left": 1, "renamed": 1, "type_changed_same_name": 1,
            "editor_text_changed_same_name_and_type": 0,
        })
        history = {k: [] for k in new}
        counts = h.agreement(series, rows, history, {})
        self.assertEqual(counts["original_only"], 1)
        self.assertEqual(counts["screened_only"], 1)
        self.assertEqual(counts["same_name_in_selection"], {"a": 3, "b": 2, "c": 4})
        self.assertEqual(counts["same_name_all"], 1)
        self.assertEqual(counts["same_name_and_type_all"], 0)
        self.assertEqual(counts["events"]["without_create"], 4)
        self.assertEqual(counts["events"]["after"], "b")
        for key in ("a", "b", "d"):
            history[key].append({"action": "modify", "date": "c", "role": "subject", "line": 1})
        activity = h.agreement(series, rows, history, {})["events"]
        self.assertEqual(activity["with_later_modify"], 3)
        self.assertEqual(activity["unchanged_name_and_type_with_later_modify"], 1)
        seen = h.trace(series, rows[0], history, {})["snapshots"]["b"]
        self.assertEqual(seen["name_sha256"], hashlib.sha256(b"A").hexdigest())
        self.assertFalse(seen["matches_current_name"])
        self.assertIsNone(h.trace(series, rows[2], history, {})["snapshots"]["b"])
        with self.assertRaisesRegex(ValueError, "review differs"):
            h.agreement(series, [replace(rows[0], kind="result")], history, {})

    def test_overlapping_flags_do_not_inflate_affected_rows_or_leak_other_keys(self):
        flag = inv.Exclusion(5, True, ("A8", "P384"), (10, 12))
        earlier = {"a": {"1": flag, "2": replace(flag, matches_current_name=False), "3": flag},
                   "b": {"1": flag, "2": replace(flag, same_text_elements=())}}
        result = h.prior_flags({"1", "2"}, earlier)
        self.assertEqual(result["same_text_other_source_any_date"], 2)
        self.assertEqual(result["by_date"]["a"], {
            "excluded": 2, "same_preferred_name": 1, "flags_with_same_preferred_name": {"A8": 1, "P384": 1},
            "same_text_other_source": 2, "same_preferred_name_and_same_text_other_source": 1,
        })
        self.assertEqual(result["by_date"]["b"]["same_text_other_source"], 1)
        row = sources.Candidate("NCIT", "1", "Name", True, kind="finding")
        data = {"a": {}, "b": {}, "c": {"1": inv.Record("Name", "finding", 2, 3)}}
        trace = h.trace(data, row, {"1": []}, earlier)
        self.assertIsNone(trace["snapshots"]["a"])
        self.assertEqual(trace["exclusions"]["a"]["same_text_elements"], (10, 12))
        self.assertNotIn("Name", json.dumps(trace))

    def test_editor_annotations_are_not_public_or_evidence_of_person_count(self):
        item = inv.Record("One", "editor-file", 2, 3, ("First, Second", "Third"), True)
        old = {"01": replace(item, editors=("Third",))}
        now = {"01": item}
        row = sources.Candidate("OBI", "01", "One", True, kind="editor-file")
        series = {"2019": old, "2026": now}
        counts = h.agreement(series, [row], None, {})
        self.assertEqual(counts["same_name_all"], 1)
        self.assertEqual(counts["current_definition_source"], 1)
        self.assertEqual(counts["same_name_and_editor_text_all"], 0)
        self.assertEqual(h.changes(old, now)["editor_text_changed_same_name_and_type"], 1)
        output = h.trace(series, row, None, {})
        self.assertNotIn("events", output)
        self.assertEqual(output["snapshots"]["2026"]["editor_literals"], 2)
        self.assertFalse(output["snapshots"]["2019"]["same_editor_text"])
        for name in ("One", "First", "Second", "Third"):
            self.assertNotIn(name, json.dumps((counts, output)))

    def test_physical_history_references_and_dates(self):
        # NCI ReadMe_history.txt: a split names both results and a merge names the survivor.
        data = (event("create", stamp="29-Feb-24") + event("create", stamp="12-Aug-03")
                + event("split", reference="C01") + event("split", reference="C02")
                + event("merge", "C05", "C02") + event("retire", "C01", "C03")
                + event("modify", "C02", stamp="29-Dec-25") + event("modify", "C01", stamp="30-Dec-25")
                + event("split", "C05", " C03") + event("modify", "K1") + event("retire", "C05", "K1"))
        histories, summary = h.event_rows(BytesIO(data), {"C01", "C02", "C03"})
        self.assertEqual(summary, {
            "lines": 11, "actions": {"create": 2, "split": 3, "merge": 1, "modify": 3, "retire": 2},
            "first_date": "2003-08-12", "last_date": "2026-01-01", "other_subject_format": 1,
            "unmatched_space_prefixed_references": 1, "other_retirement_reference_format": 1,
        })
        self.assertEqual(histories["C03"], [])
        self.assertEqual(histories["C01"][2], {"line": 3, "action": "split", "date": "2026-01-01", "role": "both"})
        self.assertEqual(histories["C02"][1], {
            "line": 5, "action": "merge", "date": "2026-01-01", "role": "reference"})
        self.assertEqual([e["line"] for e in histories["C01"]], [1, 2, 3, 4, 6, 8])
        self.assertNotIn("C05", json.dumps(histories))
        self.assertEqual(h.event_summary(set(histories), histories, "2025-12-29", {"C01"}), {
            "without_create": 2, "multiple_create": 1, "multiple_create_dates": 1, "split_merge_or_retirement": 2,
            "by_action": {"create": 1, "modify": 2, "split": 2, "merge": 1, "retire": 1},
            "by_role": {"merge": {"subject": 0, "both": 0, "reference": 1},
                        "split": {"subject": 1, "both": 1, "reference": 1}},
            "after": "2025-12-29", "with_later_event": 2, "with_later_modify": 1,
            "unchanged_name_and_type_with_later_event": 1, "unchanged_name_and_type_with_later_modify": 1,
        })
        repeat = event("create") * 2 + event("merge", reference="C01")
        entries, _ = h.event_rows(BytesIO(repeat), {"C01"})
        counts = h.event_summary({"C01"}, entries, "2025-12-29", set())
        self.assertEqual(counts["multiple_create"], 1)
        self.assertEqual(counts["multiple_create_dates"], 0)
        self.assertEqual(counts["by_role"]["merge"], {"subject": 0, "both": 1, "reference": 0})

    def test_reject_unexpected_history_shapes_and_dates(self):
        for bad in (b"", b"C01|create|12-Aug-03|null\n", event("create").replace(b"||", b"|x|"),
                    event("create").replace(b"|\r", b"|x\r"), event("other"), event("modify", " C01"),
                    event("modify", reference="C02"), event("merge"), event("split", reference="C02 "),
                    *(event("modify", stamp=d) for d in ("2024-08-12", "31-Jun-25", "01-Dec-26", "12-Aug-99",
                                                         "01-Xxx-24", "1-Jan-24"))):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                h.event_rows(BytesIO(bad), {"C01"})
        file = self.root / "events.zip"
        with ZipFile(file, "w") as z:
            z.writestr("cumulative_history_19.12e.txt", event("modify"))
        with self.assertRaisesRegex(ValueError, "dated"):
            h.events(file, {"C01"})

    def test_pins_and_original_review_remain_separate(self):
        assets = releases.GROUPS["investigations-history"]
        self.assertEqual(len(set(assets)), 14)
        self.assertEqual(len(assets), 14)
        self.assertTrue(set(releases.GROUPS["investigations"]) < set(assets))
        self.assertNotIn(releases.NCIT_EVENTS, releases.GROUPS["investigations"])
        self.assertEqual(releases.OBI_SERIES[max(releases.OBI_SERIES)], (releases.OBI, releases.OBI_EDIT))
        self.assertEqual(releases.NCIT_SERIES[max(releases.NCIT_SERIES)], ("26.11e", releases.NCIT))
        self.assertEqual({d[:4] for d in releases.OBI_SERIES}, {"2019", "2022", "2025", "2026"})
        self.assertEqual({d[:4] for d in releases.NCIT_SERIES}, {"2019", "2022", "2025", "2026"})
        base = date(2025, 12, 29)
        files = {"OBI": {"01": inv.Record("First", "editor-file", 3, 4, ("Editor",))},
                 "NCIT": {"C01": inv.Record("Other", "finding", 1, 2)}}
        rows = [sources.Candidate(prefix, key, item.name, True, kind=item.kind)
                for prefix, items in files.items() for key, item in items.items()]
        series = {k: {"2019": items, "2025": items} for k, items in files.items()}
        self.enterContext(patch.dict(sources.INVESTIGATIONS, {
            "NCIT": replace(sources.INVESTIGATIONS["NCIT"], release="25.12e"),
            "OBI": replace(sources.INVESTIGATIONS["OBI"], release="2025-12-18"),
        }))
        self.enterContext(patch.dict(releases.NCIT_SERIES, {"2025-12-29": ("25.12e", releases.NCIT)}, clear=True))
        folder = triage.write_queue(self.root, "sample", base, rows, triage.Index(rows))
        review.prepare(folder, rows)
        originals = {p: releases.digest(p) for p in folder.iterdir()}
        with (patch.object(releases.Asset, "checked", return_value=self.root / "stub"),
              patch.object(sources, "harvest", return_value=rows),
              patch.object(h, "read_series", return_value=(series, {})),
              patch.object(h, "events", return_value=({"C01": []}, {}))):
            self.assertNotIn("review_subset", h.analyse(self.root, None, None, None)["sources"]["OBI"])
            for when in (None, base - timedelta(days=1), releases.today() + timedelta(days=1)):
                with self.assertRaises(ValueError):
                    h.analyse(self.root, "sample", "failed", when)
            result = h.analyse(self.root, "sample", "history", base + timedelta(days=1))
            self.assertEqual(result["sources"]["NCIT"]["review_subset"]["same_name_all"], 1)
            self.assertNotIn("C01", json.dumps(result))
            self.assertEqual(originals, {p: releases.digest(p) for p in originals})
            path = folder / "history/history.jsonl"
            self.assertEqual([json.loads(line)["key"] for line in path.read_text().splitlines()], [c.key for c in rows])
            metadata = json.loads((path.parent / "manifest.json").read_text())
            self.assertEqual(metadata["history_sha256"], releases.digest(path))
            self.assertEqual(metadata["review_manifest_sha256"], originals[folder / "manifest.json"])
            self.assertEqual(metadata["retrieved"][releases.NCIT.filename], "2025-12-29")
            self.assertEqual(metadata["retrieved"][releases.NCIT_EVENTS.filename], "2025-12-30")
            with self.assertRaises(FileExistsError):
                h.analyse(self.root, "sample", "history", base)
            (folder / "candidates.jsonl").write_bytes(b"")
            with self.assertRaises(ValueError):
                h.analyse(self.root, "sample", "failed", base)
            self.assertFalse((folder / "failed").exists())
