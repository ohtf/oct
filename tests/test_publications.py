# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Synthetic article and pack excerpts. A publication cannot supply a review decision."""

import hashlib
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from tools.pilot import history, publications as pub, releases, review, sources, triage

DELPHI, RD = "PMC12239321.1", "PMC10822150.1"


def article(version, body):
    _, doi, day, _ = pub.PAPERS[version]
    y, m, d = day.split("-")
    return (f'<article xml:lang="en"><front><article-meta><article-id pub-id-type="doi">{doi}</article-id>'
            f'<article-id pub-id-type="pmcid-ver">{version}</article-id><pub-date pub-type="epub">'
            f'<day>{d}</day><month>{m}</month><year>{y}</year></pub-date><permissions><license>'
            '<license_ref xmlns="http://www.niso.org/schemas/ali/1.0/">https://creativecommons.org/licenses/by/4.0/'
            f'</license_ref></license></permissions></article-meta></front><body>{body}</body><back>'
            '<notes notes-type="author-contribution"><p>Example <italic>statement</italic>.</p></notes>'
            '</back></article>')


def tables():
    result = []
    for i, prefix, size in [(2, "S", 16), (3, "B", 7), (4, "SC", 33)]:
        rows = "".join(f"<tr><td>{prefix}.{n}: Marker {i}-{n}</td><td>Other</td></tr>" for n in range(1, size + 1))
        result.append(f'<table-wrap id="Tab{i}"><table><thead><tr><th>Finding</th><th>Definition</th></tr></thead>'
                      f"<tbody>{rows}</tbody></table></table-wrap>")
    for i, sizes in [(5, (5, 4, 1)), (6, (6, 14, 5))]:
        rows = []
        for j, (label, size) in enumerate(zip(["Group of disorders", "Disorder", "Disorder subtype"], sizes), 1):
            entries = [f"Marker {i}-{j}-{n} (ORPHA:{i}{j}{n})" for n in range(1, size + 1)]
            cell = entries[0] if size == 1 else "".join(f"<p>{text}</p>" for text in entries)
            rows.append(f"<tr><td>{label} (<italic>n</italic> = {size})</td><td>{cell}</td></tr>")
        result.append(f'<table-wrap id="Tab{i}"><table><tbody>{"".join(rows)}</tbody></table></table-wrap>')
    return "".join(result)


RD_BODY = "".join(f'<p id="Par{i}">ORPHA:012 “A <i>test</i>”</p>' for i in (22, 31, 32))


def node(name="A test", level="36547", synonyms=(), flag="1", year=2026):
    tag = "GroupOfType" if year == 2019 else "ClassificationLevel"
    lines = "".join(f'<Synonym lang="en">{x}</Synonym>' for x in synonyms)
    return ET.fromstring(f'<Disorder><Name lang="en">{name}</Name><FlagValue>{flag}</FlagValue>'
                         f'<{tag} id="{level}"><Name lang="en">{history.LEVELS[level]}</Name></{tag}>'
                         f'<DisorderType id="7"/><Totalstatus>Active</Totalstatus>'
                         f'<SynonymList count="{len(synonyms)}">{lines}</SynonymList></Disorder>')


class PublicationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def asset(self, version, text):
        file = self.root / releases.ORPHA_PAPERS[version].filename
        file.write_text(text, "utf-8")
        return releases.Asset(file.name, "https://example.org/article", releases.digest(file), file.stat().st_size)

    def read(self, version, text):
        with patch.dict(releases.ORPHA_PAPERS, {version: self.asset(version, text)}):
            return pub.read(self.root, version)

    def test_pinned_articles_kept_outside_review_inputs(self):
        self.assertEqual(releases.ORPHA_PAPERS.keys(), pub.PAPERS.keys())
        files = tuple(releases.ORPHA_PAPERS.values())
        self.assertEqual(releases.GROUPS["orpha-publications"], (*releases.GROUPS["orpha-history"], *files))
        self.assertTrue(set(files).isdisjoint(releases.HISTORY_SOURCES + releases.ALTERNATIVE_SOURCES))
        for version, file in releases.ORPHA_PAPERS.items():
            self.assertTrue(file.url.endswith(f"/{version}/{version}.xml"))
            with self.assertRaises(ValueError):
                self.asset(version, article(version, RD_BODY))
                pub.read(self.root, version)

    def test_article_version_licence_language_and_statement(self):
        raw = article(RD, RD_BODY)
        items, separate, details = self.read(RD, raw)
        self.assertEqual(items, [pub.Mention("012", "A test", "36547", "Par22")])
        self.assertEqual(separate, [])
        self.assertEqual(details["contribution_text_sha256"], hashlib.sha256(b"Example statement.").hexdigest())
        self.assertEqual((details["published"], details["pack_year"]), ("2024-01-27", 2022))
        for old, new in [(RD, DELPHI), ("by/4.0", "by-nd/4.0"), ("03030", "00000"), ('"en"', '"EN"'),
                         ("<day>27", "<day>26"), ("Example <italic>statement</italic>.", " "),
                         ("Par31", "Par33"), ("ORPHA:012", "ORPHA:12"), ("<i>test</i>", "Test"),
                         ("ORPHA:012", "ORPHA:0 ORPHA:012"), ("“", '"')]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                self.read(RD, raw.replace(old, new, 1))

    def test_all_entries_including_unwrapped_final_cell_and_separate_local_references(self):
        raw = article(DELPHI, tables())
        items, other, details = self.read(DELPHI, raw)
        self.assertEqual(len(items), 35)
        self.assertEqual(items[9], pub.Mention("531", "Marker 5-3-1", "36554", "Tab5:3:1"))
        self.assertEqual(items[29], pub.Mention("6214", "Marker 6-2-14", "36547", "Tab6:2:14"))
        self.assertEqual(details["separate_findings_without_orphacodes"], 56)
        self.assertEqual(len(other), 56)
        self.assertEqual(other[-1], {"location": "Tab4:33:1", "article_reference": "SC.33",
                                     "reported_sha256": hashlib.sha256(b"Marker 4-33").hexdigest(),
                                     "state": "needs_human_review"})
        self.assertNotIn("Marker", json.dumps(other))
        for old, new in [("S.2:", "S.1:"), ("SC.1:", "S.1:"), ("B.1: ", "B.1:"), ("Finding", "Name"),
                         ("Marker 3-1", " "), ("ORPHA:531", "ORPHA:611"), ("ORPHA:531", "ORPHA:５31"),
                         (" = 14", " = 13"), ("Group of disorders", "Other"), ("<p>Marker", "x<p>Marker"),
                         ("</p><p>", "</p>ignored<p>"), ("<p>Marker", "<p><i/>Marker"),
                         ("(ORPHA:511)", "(ORPHA:511)<i/>"), ("<p>Marker 6-1-1 (ORPHA:611)</p>", ""),
                         ("S.1: Marker", "S.1: <b/>Marker")]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                self.read(DELPHI, raw.replace(old, new, 1))

    def test_exact_wording_level_and_eligibility_are_independent(self):
        entry = pub.Mention("012", "A test", "36547", "Par22")
        different = pub.match(entry, node("A Test", synonyms=["a test", "A test", "A test"]), 2026)
        self.assertFalse(different["exact_preferred"])
        self.assertEqual(different["exact_synonym_positions"], [2, 3])
        rows = [{"years": {2026: x}} for x in [
            None, different, pub.match(entry, node("A test", synonyms=["A test"]), 2026),
            pub.match(entry, node(level="36540"), 2026), pub.match(entry, node(flag="0"), 2026),
            pub.match(entry, node("A  test"), 2026),
        ]]
        self.assertEqual(pub.counts(rows, 2026), {"identifiers": 5, "preferred": 3, "different_level": 1,
                                                 "selected": 3, "selected_preferred": 1, "selected_synonym_only": 1})
        for old, new in [('count="1"', 'count="2"'), ('Synonym lang="en"', 'Synonym lang="fr"'),
                         ('Synonym lang="en"', 'Synonym lang="en" extra="a"')]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                raw = ET.tostring(node(synonyms=["test"]), encoding="unicode")
                pub.match(entry, ET.fromstring(raw.replace(old, new)), 2026)

    def test_history_requires_every_year_and_separates_entry_from_renaming(self):
        good = {"included": True, "level_agrees": True, "exact_preferred": True, "exact_synonym_positions": []}
        rows = [{"years": {y: good if y >= 2023 else None for y in releases.ORPHA_SERIES}} for _ in range(6)]
        rows[1]["years"][2019] = dict(good, exact_preferred=False)
        rows[2]["years"][2024] = None
        rows[3]["years"][2025] = dict(good, level_agrees=False)
        rows[4]["years"][2023] = dict(good, included=False)
        rows[5]["years"][2024] = dict(good, exact_preferred=False, exact_synonym_positions=[1])
        report = pub.summary(rows, 2023)
        self.assertEqual(report["selected_preferred_level_since_pack"], 2)
        self.assertEqual(report["also_absent_before_pack"], 1)
        self.assertEqual(report["years"][2026]["selected_preferred"], 6)

    def test_private_trace_does_not_change_the_sample_or_identify_it_in_aggregate(self):
        papers = {RD: self.asset(RD, article(RD, RD_BODY)), DELPHI: self.asset(DELPHI, article(DELPHI, tables()))}
        rows = [sources.Candidate("ORPHA", "012", "A test", True), sources.Candidate("ORPHA", "621", "Other", False)]
        ordered = triage.sample(rows, 2)
        source = replace(sources.SOURCES["ORPHA"], release="2025-09-09")
        self.enterContext(patch.dict(sources.SOURCES, {"ORPHA": source}, clear=True))
        folder = triage.write_queue(self.root, "sample", date(2025, 9, 9), ordered, triage.Index(rows))
        review.prepare(folder, ordered)
        original = {p: releases.digest(p) for p in folder.iterdir()}

        def pack(_, y):
            records = {"012": node(year=y)}
            if y >= 2023:
                records["621"] = node("Other", synonyms=["Marker 6-2-1"])
            return records, {"extracted": "2025-09-09"}

        today = releases.today()
        with (patch.object(sources, "harvest", return_value=rows), patch.dict(releases.ORPHA_PAPERS, papers),
              patch.object(history, "pack", side_effect=pack)):
            self.assertNotIn("review", pub.analyse(self.root, None, None, None))
            result = pub.analyse(self.root, "sample", "leads", today)
            self.assertEqual(result["review"], {"orpha_rows": 2, "reported_identifiers": 2, "trace_rows": 1,
                                                "reported_in_trace": 1})
            groups = result["papers"][DELPHI]["by_location"]
            self.assertEqual(groups["Tab5"]["reported"], 10)
            self.assertEqual(groups["Tab6"]["years"][2026]["selected_synonym_only"], 1)
            self.assertNotIn("ORPHA:012", json.dumps(result))
            self.assertEqual(original, {p: releases.digest(p) for p in original})
            dest = folder / "leads"
            meta = json.loads((dest / "manifest.json").read_text())
            self.assertEqual(meta["review_manifest_sha256"], original[folder / "manifest.json"])
            self.assertEqual(meta["selection_sha256"], original[folder / "trace-first.txt"])
            self.assertEqual(meta["packs_retrieved"]["2019"], "2025-09-09")
            self.assertEqual(meta["packs_retrieved"]["2026"], "2025-09-09")
            self.assertEqual(meta["packs_retrieved"]["2022"], today.isoformat())
            self.assertEqual(meta["articles_retrieved"], today.isoformat())
            for key in ("locations", "findings"):
                self.assertEqual(meta[key + "_sha256"], releases.digest(dest / f"{key}.jsonl"))
            text = (dest / "locations.jsonl").read_text()
            self.assertNotIn("A test", text)
            self.assertNotIn("Marker", text)
            records = {row["key"]: row for row in map(json.loads, text.splitlines())}
            self.assertEqual(len(records), 36)
            self.assertTrue(all(row["state"] == "needs_human_review" for row in records.values()))
            self.assertEqual({k for k, v in records.items() if v["in_first_trace"]}, {"ORPHA:012"})
            self.assertEqual({k for k, v in records.items() if v["in_sample"]}, {"ORPHA:012", "ORPHA:621"})
            self.assertIsNone(records["ORPHA:621"]["years"]["2022"])
            self.assertEqual(records["ORPHA:621"]["years"]["2023"]["exact_synonym_positions"], [1])
            self.assertEqual(records["ORPHA:012"]["reported_sha256"], hashlib.sha256(b"A test").hexdigest())
            self.assertEqual(review.summarise(self.root, "sample", rows)["states"], {"pending": 2})
            with self.assertRaises(FileExistsError):
                pub.analyse(self.root, "sample", "leads", today)
            for queue, route, when in [("sample", "x", None), ("sample", None, today), (None, "x", today),
                                       ("sample", "x", today + timedelta(days=1)), ("sample", "x", date(2025, 9, 8))]:
                with self.assertRaises(ValueError):
                    pub.analyse(self.root, queue, route, when)
            def different(_, year):
                records, info = pack(_, year)
                records["012"] = node("Changed", year=year)
                return records, info

            with patch.object(history, "pack", side_effect=different):
                with self.assertRaisesRegex(ValueError, "disagrees"):
                    pub.analyse(self.root, "sample", "x", today)
            (folder / "trace-first.txt").write_bytes(b"ORPHA:012\r\n")
            with self.assertRaisesRegex(ValueError, "stale"):
                pub.analyse(self.root, "sample", "x", today)
            self.assertFalse((folder / "x").exists())
