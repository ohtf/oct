# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Source filters cannot manufacture uniqueness or clinical coverage (OCT-H2 and OCT-H3)."""

import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import (
    emergency, emergency_wording, history, history_supply as hs, investigations, measurements, releases,
    rxnorm_history, sources, usage, wording,
)


class HistorySupplyTests(unittest.TestCase):
    def setUp(self):
        self.latest = {
            "SYMP": {"1": sources.OboRecord("One", 4, None, None, False)},
            "DOID": {"1": sources.OboRecord("One", 6, 7, 8, True)},
            "ORPHA": {"1": history.Record("Two", "Active", "1", "36547", "3")},
            "OBI": {"1": investigations.Record("Three", "editor-file", 1, 2, ("A",), True)},
            "NCIT": {"C1": investigations.Record("Four", "finding", 2, 3)},
            "RXNORM": {"1": rxnorm_history.Entry("Five", "SCD", "7", 1),
                       "2": rxnorm_history.Entry("Six", "MIN", "8", 2),
                       "3": rxnorm_history.Entry("Seven", "IN", "9", 3)},
        }
        self.series = {s: {year: records.copy() for year in (2019, 2022, 2026)}
                       for s, records in self.latest.items()}
        self.rows = [
            sources.Candidate(s, k, v.name, None if s == "RXNORM" else True, getattr(v, "atom", None),
                              None if s == "ORPHA" else getattr(v, "kind", None))
            for s, items in self.latest.items() for k, v in items.items()
        ]

    def test_separate_name_and_field_checks_ignore_locations(self):
        for source, code, changes in [
            ("OBI", "1", {"editors": ("B",)}), ("NCIT", "C1", {"kind": "result"}),
            ("ORPHA", "1", {"kind": "2"}), ("RXNORM", "1", {"atom": "123"}),
            ("RXNORM", "2", {"kind": "PIN"}), ("RXNORM", "3", {"line": 500}),
            ("DOID", "1", {"name_line": 3, "creator_line": None}),
        ]:
            self.series[source][2022][code] = replace(self.latest[source][code], **changes)
        checks = hs.populations(self.rows, self.series)
        self.assertEqual(len(checks["current"]), 8)
        self.assertEqual(checks["original_2019_with_rxnorm"], checks["current"])
        self.assertEqual(checks["selected_same_name"], checks["current"])
        self.assertEqual(checks["selected_same_fields"], {"SYMP:1", "DOID:1", "RXNORM:3"})
        self.assertEqual(checks["same_fields_without_rxnorm"], {"SYMP:1", "DOID:1"})
        self.assertEqual(checks["without_rxnorm"], {"SYMP:1", "DOID:1", "NCIT:C1", "OBI:1", "ORPHA:1"})

    def test_exact_name_case_and_missing_intermediate_release(self):
        self.series["RXNORM"][2019]["1"] = replace(self.latest["RXNORM"]["1"], name="five")
        self.series["NCIT"][2022]["C1"] = replace(self.latest["NCIT"]["C1"], name="FOUR")
        before_removal = hs.populations(self.rows, self.series)
        self.assertEqual(before_removal["current"] - before_removal["selected_same_name"], {"RXNORM:1", "NCIT:C1"})
        self.series["RXNORM"][2022].pop("2")
        checks = hs.populations(self.rows, self.series)
        self.assertEqual(checks["current"] - checks["original_2019_with_rxnorm"], {"RXNORM:1"})
        self.assertEqual(checks["current"] - checks["selected_same_name"], {"RXNORM:1", "RXNORM:2", "NCIT:C1"})
        self.assertEqual(checks["selected_same_fields"], checks["selected_same_name"])
        self.assertEqual(checks["same_fields_without_scd_min"], checks["selected_same_fields"])
        checks = hs.populations(self.rows, {s: {2019: v, 2026: v} for s, v in self.latest.items()})
        self.assertEqual(checks["current"] - checks["same_fields_without_scd_min"], {"RXNORM:1", "RXNORM:2"})

    def test_require_consistent_current_membership_and_metadata(self):
        for bad in (self.rows + [self.rows[0]], self.rows[:-1], self.rows[1:],
                    [replace(self.rows[0], description="one"), *self.rows[1:]],
                    [replace(self.rows[0], same_in_2019=None), *self.rows[1:]],
                    [*self.rows[:4], replace(self.rows[4], kind="result"), *self.rows[5:]],
                    [*self.rows[:-1], replace(self.rows[-1], atom="wrong")]):
            with self.assertRaises(ValueError):
                hs.populations(bad, self.series)
        for editions in ({}, {2026: self.latest["OBI"]}, {2022: {}, 2026: self.latest["OBI"]}):
            with self.assertRaisesRegex(ValueError, "edition"):
                hs.populations(self.rows, {**self.series, "OBI": editions})
        with self.assertRaises(ValueError):
            hs.populations(self.rows[1:], {s: v for s, v in self.series.items() if s != "SYMP"})

    def test_historical_selection_and_original_endpoint_remain_independent(self):
        # The original comparison can agree with a spelling that failed an earlier release screen.
        self.series["NCIT"][2019] = {"C2": self.latest["NCIT"]["C1"]}
        self.rows[0] = replace(self.rows[0], same_in_2019=False)
        checks = hs.populations(self.rows, self.series)
        self.assertEqual(checks["current"] - checks["original_2019_with_rxnorm"], {"SYMP:1"})
        self.assertEqual(checks["current"] - checks["selected_same_fields"], {"NCIT:C1"})

    def test_input_row_shortfall_and_original_work_are_different(self):
        with patch.object(hs, "TARGET", 7):
            info = hs.capacity(self.rows, {row.key for row in self.rows})
            self.assertEqual(info["rows"], 8)
            self.assertEqual(info["distinct_normalised_spellings"], 7)
            self.assertEqual(info["targets"]["7"]["additional_rows_at_assumed_yield"]["central"], 2)
            self.assertEqual(info["minimum_original_at_assumed_yield"]["central"], 1)
            self.assertEqual(info["minimum_original_at_assumed_yield"]["clear_evidence"], 0)
            limited = hs.capacity(self.rows, {row.key for row in self.rows[:5]})
            self.assertEqual(limited["minimum_original_at_assumed_yield"]["central"], 4)
            empty = hs.capacity(self.rows, set())
            self.assertIsNone(empty["targets"]["7"]["required_percent_of_rows"])
            self.assertEqual(empty["minimum_original_at_assumed_yield"]["central"], 7)

    def test_earlier_rank_and_historical_filter_do_not_hide_gp_ambiguity(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "private.tsv"
            path.write_text("\t".join(usage.HEADER) + "\n"
                            "901\tOne (finding)\t20\t1\t1\n"
                            "902\tTwo (other)\t30\t1\t1\n"
                            "903\tTWO (finding)\t*\t1\t0\n"
                            "904\tThree (procedure)\t40\t1\t1\n")
            options = {"detailed": True, "cut": 2}
            checks = {"six": {"same": {"SYMP:1", "ORPHA:1", "OBI:1"}}}
            result = measurements.gp(path, {"six": self.rows}, checks, previous_top={"901", "905"}, **options)
            previous = result["six"]["previous_top_2_seen_again"]
            self.assertEqual(previous["identifiers"], 1)
            self.assertEqual(previous["same"]["normalised"]["estimated_additions"], 20)
            self.assertEqual(previous["same"]["unique_both"]["identifiers"], 0)
            self.assertEqual(result["six"]["top_2"]["same"]["unique_both"]["estimated_additions"], 40)
            self.assertEqual(result["six"]["all"]["same"]["normalised"]["estimated_additions"], 92.5)
            self.assertNotIn("901", json.dumps(result))
            for earlier in ({"901"}, {"905", "906"}):
                with self.assertRaisesRegex(ValueError, "earlier ranking"):
                    measurements.gp(path, {"six": self.rows}, checks, previous_top=earlier, **options)

    def test_emergency_ambiguity_across_fields_and_both_source_pools(self):
        fields = {"a": emergency.Field({"a": 10, "b": 20, "c": 30, "d": 40}, 100, 0, None),
                  "b": emergency.Field({"c": 2, "e": 5}, 7, 0, None)}
        names = {"a": {"a": "One (j)", "b": "Two (k)", "c": "Three (l)", "d": None},
                 "b": {"c": "Three (l)", "e": "two (j)"}}
        checks = {"some": {"SYMP:1", "ORPHA:1", "OBI:1"}, "none": set()}
        result = emergency_wording.compare(fields, names, self.rows, checks=checks)
        entry = result["fields"]["a"]["screens"]
        self.assertEqual(entry["some"]["normalised"]["percent_of_coded"], 60)
        self.assertEqual(entry["some"]["unique_both"]["percent_of_coded"], 30)
        self.assertEqual(entry["none"]["normalised"]["identifiers"], 0)
        self.assertNotIn("Three", json.dumps(result))
        for wrong in ({"test": {"unknown"}}, {"test": {"ORPHA:999"}}):
            with self.assertRaisesRegex(ValueError, "known keys"):
                wording.eligible_spellings(self.rows, wrong)

    def test_analysis_uses_prior_cut_and_releases_only_aggregate_counts(self):
        assets = releases.GROUPS["history-supply"]
        self.assertEqual(len(assets), len(set(assets)))
        self.assertEqual(set(assets) - set(releases.HISTORY_SOURCES),
                         {releases.GP_2024, releases.GP_2025, releases.ECDS_2025})
        self.assertEqual(set(releases.HISTORY_SOURCES),
                         set().union(*(releases.GROUPS[group] for group in (
                             "candidates", "investigations-history", "obo-history", "orpha-history", "rxnorm-history"
                         ))) - set(releases.OBO_EDIT.values()) - {releases.NCIT_EVENTS})
        self.assertEqual(len(assets), 51)
        names = {"a": {"test-key": "Seven (k)"}}
        data = {"a": emergency.Field({"test-key": 10}, 15, 5, None)}
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            for asset, n in ((releases.GP_2024, 20), (releases.GP_2025, 40)):
                (path / asset.filename).write_text("\t".join(usage.HEADER) + "\n"
                                                   f"88888881\tOne (finding)\t{n}\t1\t1\n"
                                                   "88888882\tSeven (other)\t30\t1\t1\n")
            with (patch.object(hs, "TARGET", 1),
                  patch.object(releases.Asset, "checked", lambda a, folder: folder / a.filename),
                  patch.object(hs, "read_editions", return_value=self.series),
                  patch.object(sources, "harvest", side_effect=lambda _, pool: [
                      row for row in self.rows if row.source in sources.POOLS[pool]]),
                  patch.object(emergency_wording, "read", return_value=({2025: data}, {2025: names}))):
                result = hs.analyse(path)
        self.assertEqual(result["sha256"], {a.filename: a.sha256 for a in assets})
        self.assertEqual(result["supply"]["without_rxnorm"]["by_source"]["RXNORM"], 0)
        earlier = result["gp"]["previous_top_1_seen_again"]["screens"]
        self.assertEqual(earlier["current"]["normalised"]["estimated_additions"], 30)
        self.assertEqual(earlier["without_rxnorm"]["normalised"]["estimated_additions"], 0)
        self.assertEqual(result["gp"]["top_1"]["screens"]["current"]["normalised"]["estimated_additions"], 40)
        self.assertEqual(result["emergency"]["a"]["screens"]["without_rxnorm"]["normalised"]["count"], 0)
        self.assertEqual(result["emergency"]["a"]["screens"]["selected_same_fields"]["unique_both"]["count"], 10)
        for sensitive in ("88888881", "88888882", "test-key", "Seven", "RXNORM:3", "NCIT:C1"):
            self.assertNotIn(sensitive, json.dumps(result))
