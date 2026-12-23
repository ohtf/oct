# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Synthetic source records only. No patient data, clinical names or external requests."""

import hashlib
import json
import unittest
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from tools.pilot import releases, review, rxnorm_history as history, sources, triage


def rrf(code="01", atom="002", name="Example", kind="IN", flag="4096"):
    row = [""] * 19
    row[0], row[1], row[7] = code, "ENG", atom
    row[11:15] = ["RXNORM", kind, code, name]
    row[16], row[17] = "N", flag
    return "|".join(row)


class RxNormTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def fixture(self, day, lines, notice=None):
        when = date.fromisoformat(day)
        path = self.root / (day + ".zip")
        with ZipFile(path, "w") as z:
            z.writestr(f"Readme_Full_Prescribe_{when:%m%d%Y}.txt",
                       notice or f"{when:%m/%d/%Y} Current Prescribable Content")
            z.writestr("rrf/RXNCONSO.RRF", "\r\n".join(lines))
        return releases.Asset(path.name, "https://example.org/", releases.digest(path), path.stat().st_size)

    def test_pins_cover_all_decembers_and_each_month_of_the_last_year(self):
        series = releases.RX_SERIES
        self.assertEqual([s[:7] for s in series], [
            *(f"{y}-12" for y in range(2019, 2026)), *(f"2026-{m:02}" for m in range(1, 13))
        ])
        self.assertEqual(tuple(series.values()), releases.GROUPS["rxnorm-history"])
        self.assertEqual(series[max(series)], sources.SOURCES["RXNORM"].asset)
        self.assertEqual(series.keys(), releases.RX_COUNTS.keys())
        for day, asset in series.items():
            self.assertEqual(asset.url, "https://download.nlm.nih.gov/rxnorm/"
                             f"RxNorm_full_prescribe_{date.fromisoformat(day):%m%d%Y}.zip")
            self.assertEqual(set(releases.RX_COUNTS[day]), {"IN", "MIN", "PIN", "DF", "SCD"})
        # NLM, 2 December 2019 Current Prescribable Content release notes, Data Counts.
        self.assertEqual(releases.RX_COUNTS["2019-12-02"],
                         {"IN": 5577, "MIN": 1082, "PIN": 1575, "DF": 115, "SCD": 12320})

    def test_count_source_lines_and_reject_changed_subset_or_ambiguous_identifiers(self):
        day = "2019-12-02"
        asset = self.fixture(day, [rrf(kind="BN"), rrf()])
        path = asset.checked(self.root)
        result = history.snapshot(path, day, {"IN": 1})
        self.assertEqual(result, {"01": history.Entry("Example", "IN", "002", 2)})
        self.assertEqual(result["01"].line, 2)
        with self.assertRaisesRegex(ValueError, "type counts"):
            history.snapshot(path, day, {"SCD": 1})
        with self.assertRaisesRegex(ValueError, "readme"):
            history.snapshot(path, "2019-12-03", {"IN": 1})
        for notice in ("12/02/2019 Full", "12/01/2019 Current Prescribable Content"):
            asset = self.fixture(day, [rrf()], notice)
            with self.assertRaisesRegex(ValueError, "subset"):
                history.snapshot(asset.checked(self.root), day, {"IN": 1})
        for extra in [
            rrf(atom="003"), rrf(code="1"), rrf(code="01a", atom="3"), rrf(code="1", atom="a"),
            rrf("1", "3", flag=""), rrf("1", "3").replace("|IN|1|", "|IN|01|"),
            rrf("1", "3").rstrip("|"), rrf("1", "3", name=" Bad"),
        ]:
            asset = self.fixture(day, [rrf(), extra])
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                list(sources.rxnorm(asset.checked(self.root)))

    def test_annual_snapshots_hide_transient_changes_and_returns(self):
        first = {k: history.Entry(k, "IN", str(i), i) for i, k in enumerate("abcdefg", 1)}
        middle = {
            **first, "b": replace(first["b"], name="B", atom="12"),
            "c": replace(first["c"], kind="MIN", atom="13"), "d": replace(first["d"], atom="14"),
            "e": replace(first["e"], name="E"), "x": history.Entry("X", "IN", "20", 8),
        }
        del middle["f"]
        final = {**middle, "a": replace(first["a"], line=12), "e": first["e"], "f": first["f"],
                 "y": history.Entry("Y", "PIN", "21", 9)}
        del final["x"], final["g"]
        series = {"2021-12-01": final, "2020-12-01": first, "2021-01-01": middle}
        result = history.turnover(series)
        self.assertEqual(result["december_to_december"]["2021-12-01"], {
            "entered": 1, "left": 1, "renamed": 1, "of_renamed_equal_after_casefold": 1,
            "type_changed_same_name": 1, "atom_only": 1, "checks": 5,
        })
        self.assertEqual(result["monthly_checks"], 11)
        self.assertEqual(result["distinct_keys_changed_monthly"], 8)
        self.assertEqual(result["changed_between_equal_or_absent_endpoints"], 3)
        evidence = history.agreement(series, set(final))
        self.assertEqual(evidence["current"], 7)
        self.assertEqual(evidence["same_key_at_endpoints"], 6)
        self.assertEqual(evidence["same_name_after_casefold_at_endpoints"], 6)
        self.assertEqual(evidence["same_name_at_endpoints"], 5)
        self.assertEqual(evidence["same_name_all_snapshots"], 3)
        self.assertEqual(evidence["same_name_type_and_atom_all_snapshots"], 1)
        self.assertEqual(evidence["by_current_type"]["MIN"]["same_name_at_endpoints"], 1)
        self.assertEqual(evidence["by_current_type"]["PIN"]["same_key_at_endpoints"], 0)
        candidate = sources.Candidate("RXNORM", "f", "f", None, "6", "IN")
        self.assertIsNone(history.trace(series, candidate)["snapshots"]["2021-01-01"])

    def test_private_evidence_preserves_original_projection(self):
        first, last = "2019-12-02", "2020-12-07"
        series = {first: self.fixture(first, [rrf(name="Earlier")]),
                  last: self.fixture(last, [rrf(kind="BN"), rrf()])}
        source = replace(sources.SOURCES["RXNORM"], asset=series[last], release=last)
        rows = list(sources.rxnorm(series[last].checked(self.root)))
        with (patch.object(releases, "RX_SERIES", series),
              patch.object(releases, "RX_COUNTS", dict.fromkeys(series, {"IN": 1})),
              patch.dict(sources.SOURCES, {"RXNORM": source}, clear=True),
              patch.object(sources, "harvest", return_value=rows)):
            self.assertNotIn("review_subset", history.analyse(self.root, None, None, None))
            folder = triage.write_queue(self.root, "sample", date(2021, 1, 1), rows, triage.Index(rows))
            review.prepare(folder, rows)
            original = {p: releases.digest(p) for p in folder.iterdir()}
            result = history.analyse(self.root, "sample", "evidence", date(2022, 1, 1))
            self.assertEqual(result["review_subset"]["same_name_at_endpoints"], 0)
            self.assertEqual(result["review_subset"]["same_name_after_casefold_at_endpoints"], 0)
            self.assertEqual(result["turnover"]["monthly"][last]["of_renamed_equal_after_casefold"], 0)
            self.assertEqual(original, {p: releases.digest(p) for p in original})
            path = folder / "evidence/history.jsonl"
            trace = json.loads(path.read_text())
            self.assertEqual(trace["key"], "RXNORM:01")
            self.assertEqual(trace["state"], "needs_human_review")
            self.assertEqual(trace["snapshots"][first], {
                "name_sha256": hashlib.sha256(b"Earlier").hexdigest(), "kind": "IN", "atom": "002",
                "line": 1, "matches_current_name": False,
            })
            self.assertEqual(trace["snapshots"][last]["line"], 2)
            self.assertTrue(trace["snapshots"][last]["matches_current_name"])
            manifest = json.loads((path.parent / "manifest.json").read_text())
            self.assertEqual(manifest["review_manifest_sha256"], original[folder / "manifest.json"])
            self.assertEqual(manifest["history_sha256"], releases.digest(path))
            self.assertEqual(manifest["retrieved"], {first: "2022-01-01", last: "2021-01-01"})
            self.assertNotIn("RXNORM:01", json.dumps(result))
            for text in ("Example", "Earlier"):
                self.assertNotIn(text, path.read_text() + json.dumps(manifest) + json.dumps(result))
            with self.assertRaises(FileExistsError):
                history.analyse(self.root, "sample", "evidence", releases.today())
            for when in (None, date(2019, 12, 1), releases.today() + timedelta(days=1)):
                with self.assertRaises(ValueError):
                    history.analyse(self.root, "sample", "rejected", when)
            snapshots = history.read_series

            def change(directory):
                (folder / "trace-first.txt").write_bytes(b"unexpected")
                return snapshots(directory)

            with patch.object(history, "read_series", side_effect=change), self.assertRaisesRegex(ValueError, "changed"):
                history.analyse(self.root, "sample", "rejected", releases.today())
            (folder / "trace-first.txt").write_bytes(b"")
            (folder / "candidates.jsonl").write_text("")
            with self.assertRaisesRegex(ValueError, "stale"):
                history.analyse(self.root, "sample", "rejected", releases.today())
            self.assertFalse((folder / "rejected").exists())
