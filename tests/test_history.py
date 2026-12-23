# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Check interrupted histories and the separation of evidence from review."""

import json
import tempfile
import unittest
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from tools.pilot import history, releases, review, sources, triage


ITEM = history.Record("Test", "Active", "1", "36547", "4")


class HistoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_unobserved_returns_and_changes_between_equal_endpoints(self):
        latest = dict.fromkeys("abcdef", ITEM)
        middle = {
            "a": ITEM, "b": replace(ITEM, name="TEST"), "c": replace(ITEM, kind="3"),
            "d": replace(ITEM, flag="513"), "e": replace(ITEM, level="36540"),
            "g": replace(ITEM, status="Inactive: Obsolete"),
        }
        series = {2019: latest, 2020: middle, 2026: latest}
        self.assertEqual(history.agreement(series, set(latest)), {
            "current": 6, "same_name_2019": 6, "same_name_every_year": 4,
            "same_name_and_included_every_year": 2, "same_fields_every_year": 1,
            "same_fields_omitting_2020": 6,
        })
        self.assertEqual(history.changes(middle, latest), {
            "all_new_keys": 1, "all_missing_keys": 1, "all_renamed": 1, "entered_selection": 3,
            "left_selection": 0, "retained_renamed": 1, "retained_type_only": 1,
        })
        self.assertIsNone(history.trace(series, "ORPHA:f")["years"][2020])

    def parse(self, year, **changes):
        key, level = ("OrphaNumber", "GroupOfType") if year == 2019 else ("OrphaCode", "ClassificationLevel")
        lic = "" if year == 2019 else (
            "<Availability><Licence><ShortIdentifier>CC-BY-4.0</ShortIdentifier></Licence></Availability>"
        )
        xml = (f"<JDBOR date='{year}-01-01'>{lic}<DisorderList count='1'><Disorder>"
               f"<{key}>01</{key}><Name lang='en'>Test</Name><Totalstatus>Active</Totalstatus>"
               f"<FlagValue>1</FlagValue><DisorderType id='4'/>"
               f"<{level} id='36547'><Name lang='en'>Disorder</Name></{level}>"
               "<Nested><Disorder><OrphaCode>01</OrphaCode></Disorder></Nested>"
               "</Disorder></DisorderList></JDBOR>")
        for old, new in changes.items():
            xml = xml.replace(old, new)
        path = self.root / "input.zip"
        with ZipFile(path, "w") as archive:
            archive.writestr(history.member(year), xml)
        asset = releases.Asset(path.name, "https://example.org", releases.digest(path), path.stat().st_size)
        with patch.dict(releases.ORPHA_SERIES, {year: asset}):
            return history.snapshot(self.root, year)

    def test_year_specific_fields_and_pinned_inputs(self):
        self.assertEqual(list(releases.ORPHA_SERIES), list(range(2019, 2027)))
        self.assertEqual(releases.GROUPS["orpha-history"], tuple(releases.ORPHA_SERIES.values()))
        self.assertIs(releases.ORPHA_SERIES[2019], releases.ORPHANET_2019)
        self.assertIs(releases.ORPHA_SERIES[2026], releases.ORPHANET)
        for year in releases.ORPHA_SERIES:
            rows, info = self.parse(year)
            self.assertEqual(rows, {"01": ITEM})
            self.assertEqual(info["observed"], 1)
            self.assertEqual(info["xml_licence"], None if year == 2019 else "CC-BY-4.0")
        for old, new in [
            ("count='1'", "count='2'"), ("Active", "Unknown"), ("36547", "36540"),
            ("CC-BY-4.0", "Other"), ("2020-01", "2021-01"), ("lang='en'", "lang='de'"),
            ("<FlagValue>", "<FlagValue>1</FlagValue><FlagValue>"),
            ("<OrphaCode>", "<OrphaCode>01</OrphaCode><OrphaCode>"),
        ]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                self.parse(2020, **{old: new})

    def test_evidence_files_cannot_replace_or_change_decisions(self):
        rows = [sources.Candidate("ORPHA", "01", ITEM.name, True)]
        source = replace(sources.SOURCES["ORPHA"], release="2025-01-01")
        self.enterContext(patch.dict(sources.SOURCES, {"ORPHA": source}, clear=True))
        folder = triage.write_queue(self.root, "sample", date(2025, 1, 1), rows, triage.Index(rows))
        review.prepare(folder, rows)
        original = {p: releases.digest(p) for p in folder.iterdir()}
        today = releases.today()
        with (patch.object(sources, "harvest", return_value=rows),
              patch.object(history, "snapshot", return_value=({"01": ITEM}, {"extracted": "2025-01-01"}))):
            result = history.analyse(self.root, "sample", "evidence", today)
            self.assertEqual(result["review_subset"]["same_fields_every_year"], 1)
            self.assertNotIn("ORPHA:01", json.dumps(result))
            self.assertEqual(original, {p: releases.digest(p) for p in original})
            data = folder / "evidence/history.jsonl"
            self.assertNotIn(ITEM.name, data.read_text())
            self.assertEqual(json.loads(data.read_text())["state"], "needs_human_review")
            manifest = json.loads((data.parent / "manifest.json").read_text())
            self.assertEqual(manifest["history_sha256"], releases.digest(data))
            self.assertEqual(manifest["retrieved"]["2019"], "2025-01-01")
            self.assertEqual(manifest["retrieved"]["2023"], today.isoformat())
            self.assertEqual(review.summarise(self.root, "sample", rows)["states"], {"pending": 1})
            with self.assertRaises(FileExistsError):
                history.analyse(self.root, "sample", "evidence", today)
            for when in (None, date(2024, 1, 2), date(2025, 7, 1), today + timedelta(days=1)):
                with self.assertRaises(ValueError):
                    history.analyse(self.root, "sample", "rejected", when)
            try:
                history.analyse(self.root, "sample", "oldest", date(2025, 7, 2))
            except ValueError as exc:
                self.fail(f"the last pack date should be accepted: {exc}")
            for trace in (b"ORPHA:02\n", b"ORPHA:01", b"ORPHA:01\r\n"):
                (folder / "trace-first.txt").write_bytes(trace)
                with self.assertRaisesRegex(ValueError, "stale"):
                    history.analyse(self.root, "sample", "rejected", today)
            self.assertFalse((folder / "rejected").exists())

    def test_missing_or_ambiguous_pack_member_stops_before_extraction(self):
        path = self.root / "input.zip"
        for copies in (0, 2):
            with ZipFile(path, "w") as archive:
                if copies:
                    archive.writestr(history.member(2026), b"ignored")
                    with self.assertWarns(UserWarning):
                        archive.writestr(history.member(2026), b"also ignored")
            asset = releases.Asset(path.name, "https://example.org", releases.digest(path), path.stat().st_size)
            with patch.dict(releases.ORPHA_SERIES, {2026: asset}), self.assertRaisesRegex(ValueError, "single"):
                history.pack(self.root, 2026)
            with self.assertRaisesRegex(ValueError, "single"):
                sources.orpha_names(path, historical=False)
        xml = '<DisorderList count="1"><Disorder><OrphaCode>1</OrphaCode></Disorder></DisorderList>'
        with ZipFile(path, "w") as archive:
            archive.writestr(history.member(2026), f"<JDBOR>{xml}{xml}</JDBOR>")
        with self.assertRaisesRegex(ValueError, "count"):
            sources.orpha_names(path, historical=False)
