# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H3: fictional reporting years, aggregate counts and unassigned test keys."""

import json
import unittest
from collections import Counter
from datetime import date
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tools.pilot import emergency, etos, medicines, mental, providers, releases, settings, usage
from tools.pilot.providers import Band


class MentalTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "fiction.xlsx"
        self.long = "123456789012345100"
        self.numeric = 123456789012100
        self.names = ["Title sheet", "Table 1", "Table 2", "Table 3a", "Table 3b", "Table 4", "Table 5"]

    def fixture(self, *, keys=None, change=None):
        strings = ET.Element("sst")
        workbook = ET.Element("workbook")
        sheets = ET.SubElement(workbook, "sheets")
        for name in self.names:
            ET.SubElement(sheets, "sheet", name=name)
        cells = {}

        def row(n, values):
            element = ET.SubElement(rows, "row", r=str(n))
            for col, value in zip("ABCDEFGHIJKLMNOPQRSTUV", values):
                if value is None:
                    continue
                address = f"{col}{n}"
                cell = ET.SubElement(element, "c", r=address)
                cells[sheet, address] = cell
                if isinstance(value, str):
                    cell.set("t", "s")
                    ET.SubElement(ET.SubElement(strings, "si"), "t").text = value
                    value = len(strings) - 1
                ET.SubElement(cell, "v").text = str(value)

        with ZipFile(self.path, "w") as archive:
            fields = {}
            for sheet in range(2, 7):
                xml = ET.Element("worksheet")
                rows = ET.SubElement(xml, "sheetData")
                if sheet == 2:
                    row(10, [None, *mental.headings(mental.YEARS)])
                    row(31, ["People in contact with services in each year with a diagnosis recorded in the year"])
                    row(33, ["Total People in contact with services", *([1000] * 9), 2000])
                    row(35, ["with all diagnosis records included:"])
                    row(36, ["with any diagnosis recorded", *([200] * 10), *([None] * 10), 75])
                    row(42, ["with unknown diagnosis records excluded:"])
                    row(43, ["with any diagnosis recorded", *([180] * 10)])
                    for name, (index, title) in mental.PEOPLE.items():
                        row(index, [title, *(80 if y in mental.FIELDS[name][2] else "-" for y in mental.YEARS)])
                else:
                    name, (_, title, years, _, _) = next((k, v) for k, v in mental.FIELDS.items() if v[0] == sheet)
                    fields[name] = sheet, title, years, 16, 18
                    row(13, [title, None, *mental.headings(years)])
                    row(15, ["ignored-marker", None, *([500] * len(years))])
                    row(16, ["SNOMED", None, *([0] * len(years))])
                    a, b = keys or (self.long, self.numeric)
                    row(17, [a, "ignored-display", *([0] * (len(years) - 1)), 5])
                    row(18, [b, None, *([0] * (len(years) - 2)), 15, "*"])
                if change:
                    change(sheet, cells, rows)
                archive.writestr(f"xl/worksheets/sheet{sheet}.xml", ET.tostring(xml))
            archive.writestr("xl/workbook.xml", ET.tostring(workbook))
            archive.writestr("xl/sharedStrings.xml", ET.tostring(strings))
        return fields

    def load(self, **options):
        fields = self.fixture(**options)
        with patch.object(mental, "SHA256", releases.digest(self.path)), patch.object(mental, "FIELDS", fields):
            return mental.checked(self.path)

    def test_people_and_code_counts_are_separate_and_percentages_are_recomputed(self):
        people, series = self.load()
        self.assertEqual(people["2025"], {
            "people_in_contact": 2000, "diagnosis_in_year": 200, "excluding_unknown": 180,
            "percent": 10, "percent_excluding_unknown": 9,
            "by_field_excluding_unknown": {"primary": 80, "secondary": 80, "presenting": 80},
        })
        self.assertEqual(people["2024"]["percent"], 20)
        self.assertEqual(set(series["presenting"]), {2024, 2025})
        self.assertEqual(set(series["provisional"]), set(range(2016, 2024)))
        field = series["primary"]
        self.assertEqual(field[2025], {self.long: Band(5, 7), str(self.numeric): Band(1, 4)})
        self.assertEqual(field[2024], {str(self.numeric): Band(13, 17)})
        self.assertEqual(field[2016], {})
        with self.assertRaisesRegex(ValueError, "unchanged"):
            mental.checked(self.path)

    def test_reject_loss_of_exact_keys_and_malformed_cells_without_displaying_them(self):
        for keys in ((int(self.long), self.numeric), (str(self.numeric), self.numeric),
                     (self.long + " ", self.numeric), ("1234000.0", self.numeric),
                     ("123456789012345990", self.numeric), ("0123100", self.numeric)):
            with self.subTest(keys=keys), self.assertRaises(ValueError) as error:
                self.load(keys=keys)
            self.assertNotIn(self.long, str(error.exception))
        for sheet, address, value in [(2, "A31", "0"), (2, "K43", "201"), (2, "K33", "0"), (2, "K44", "2"),
                                      (2, "K45", "0"), (2, "K10", "0"), (3, "C13", "1"), (3, "C16", "5"),
                                      (3, "A17", "-1"), (3, "A18", "1E+6"), (3, "C17", "5.0"), (3, "D17", "4")]:
            def replace(n, cells, _):
                if n == sheet:
                    cells[n, address][0].text = value

            with self.subTest(address=address), self.assertRaises(ValueError):
                self.load(change=replace)
        for fn in (lambda c, r: ET.SubElement(c[3, "A18"], "f"), lambda c, r: ET.SubElement(c[3, "C17"], "f"),
                   lambda c, r: c[3, "C17"].set("r", "D17"), lambda c, r: c[3, "C17"].set("t", "str"),
                   lambda c, r: r[-1].set("r", "17"), lambda c, r: r[-1].set("r", "19"),
                   lambda c, r: r.remove(r[-1])):
            with self.assertRaises(ValueError):
                self.load(change=lambda n, c, r: fn(c, r) if n == 3 else None)

    def test_different_suppression_and_rounding_from_emergency_provider_files(self):
        for raw, expected in [(0, (0, 0)), ("*", (1, 4)), (5, (5, 7)), (10, (8, 12)), (500, (498, 502))]:
            self.assertEqual(mental.count(raw), Band(*expected))
        for raw in (True, False, 5.0, "0", "5", "-1", " *", 4, -5):
            with self.assertRaises(ValueError):
                mental.count(raw)
        self.assertEqual(providers.published("*"), Band(1, 7))

    def test_pair_and_people_bounds_cover_all_overlaps(self):
        counts = {"a": Band(5, 7), "b": Band(1, 4)}
        out = mental.profile(counts, {"b": Band(10, 10)}, 9)
        self.assertEqual((out["positive_identifiers"], out["suppressed"]), (2, 1))
        self.assertEqual((out["pairs_lower"], out["pairs_upper"]), (6, 11))
        self.assertEqual((out["field_people_percent_lower"], out["field_people_percent_upper"]), (500 / 9, 100))
        self.assertEqual((out["largest_percent_lower"], out["largest_percent_upper"]), (500 / 9, 700 / 8))
        self.assertEqual(out["prior_year_same_field"]["percent_lower"], 100 / 8)
        self.assertEqual(out["prior_year_same_field"]["percent_upper"], 400 / 9)
        self.assertIsNone(mental.profile({}, None, 5)["largest_percent_lower"])
        self.assertIsNone(mental.share({}, {"a"})["percent_upper"])
        with self.assertRaisesRegex(ValueError, "denominator"):
            mental.profile(counts, None, 4)

    def test_first_possible_and_sufficient_rank_against_every_small_count(self):
        for lengths in product((1, 2, 3), repeat=3):
            counts = {k: Band(1, n) for k, n in zip("abc", lengths)}
            total = sum(counts.values(), providers.ZERO)
            steps = [(2, counts["a"]), (4, counts["b"])]
            for goal in (25, 50, 75, 95):
                possible, sufficient = [], []
                for index, selected in ((2, {"a"}), (4, {"a", "b"})):
                    shares = [100 * sum(n for k, n in zip("abc", ns) if k in selected) / sum(ns)
                              for ns in product(*(range(1, x + 1) for x in lengths))]
                    report = mental.share(counts, selected)
                    self.assertEqual((report["percent_lower"], report["percent_upper"]), (min(shares), max(shares)))
                    if max(shares) >= goal:
                        possible.append(index)
                    if min(shares) >= goal:
                        sufficient.append(index)
                self.assertEqual(providers.prefix_bounds(steps, total, goal),
                                 (min(possible, default=None), min(sufficient, default=None)))

    def period(self, counts):
        key = next(iter(counts))
        gp = [usage.Addition(k, n, "other", True) for k, n in counts.items()]
        fields = {n: emergency.Field({key: 10000}, 10000, 0, 0) for n in emergency.FIELDS}
        stock = medicines.Stock({}, Counter({key: 2}), Counter({key: 2}))
        return settings.Period(gp, fields, Counter({key: 1}), 1, stock)

    def test_suppressed_gp_rows_and_unranked_pairs_limit_all_group_thresholds(self):
        target = self.period({"x": 70, "y": None})
        counts = {"primary": {"x": Band(10, 11)}}
        result = mental.thresholds(["x", "other", "y"], counts, target)
        self.assertEqual((result["all_first_not_ruled_out"], result["all_sufficient"]), (1, 3))
        self.assertEqual(result["gp_groups"]["other"], {"first_not_ruled_out": 1, "sufficient": 3})
        self.assertIsNone(mental.thresholds(["x"], counts, target)["all_sufficient"])
        counts["primary"]["unseen"] = Band(1, 4)
        self.assertIsNone(mental.thresholds(["x", "y"], counts, target)["all_first_not_ruled_out"])
        with self.assertRaisesRegex(ValueError, "repeated"):
            mental.thresholds(["x", "x"], counts, target)

    def test_replacement_field_starts_without_history_and_priority_is_charged_once(self):
        a, b, c, d, e = (f"fake-{n}" for n in range(5))
        period = self.period({a: 200, b: 30, c: 10})
        n = Band(8, 12)
        series = {
            "primary": {2023: {d: n, a: mental.SUPPRESSED}, 2024: {a: n, d: mental.SUPPRESSED}},
            "provisional": {2023: {e: n}}, "presenting": {2024: {e: n}},
            "secondary": {2023: {d: n}, 2024: {d: n}},
        }
        self.assertEqual(mental.priorities(series, 2024, include_suppressed=True), {a, d})
        result = mental.compare(2024, series, period, period, places=2)
        self.assertEqual(result["balanced"]["secondary"]["matched_identifiers"], 0)
        self.assertEqual(result["balanced_without_largest"]["primary"]["percent_upper"], 0)
        self.assertEqual(result["prior_rounded_only"]["priority"], 1)
        self.assertEqual(result["prior_all_positive"]["priority"], 2)
        for name in ("prior_rounded_only", "prior_all_positive"):
            row = result[name]
            self.assertEqual((row["changed_places"], row["absent_from_earlier_keys"]), (1, 1))
            self.assertEqual(row["mental_health"]["presenting"]["percent_upper"], 0)
            self.assertEqual(row["mental_health"]["secondary"]["percent_lower"], 100)
            self.assertEqual(row["other_settings"]["national"]["places"], 2)
            self.assertNotIn("provisional", row["mental_health"])
        self.assertNotIn("fake-", json.dumps(result))
        for places in (0, 1, 4):
            with self.assertRaises(ValueError):
                mental.compare(2024, series, period, period, places)

    def test_combined_priority_preserves_dates_quarantine_and_provider_eligibility(self):
        a, b, c, d, e = (str(i) * 6 for i in range(1, 6))
        period = self.period({a: 200, b: 30, c: 10})
        n = Band(8, 12)
        series = {"primary": {2023: {c: n, d: n}, 2024: {c: n, d: n, e: n}}}
        tables = {k: [etos.Entry(c, date(2024, 4, 1), None, False),
                      etos.Entry(e, None, date(2024, 3, 31), False),
                      etos.Entry(e + " ", date(2024, 4, 1), None, True)] for k in providers.PRIORITY}
        data = {"Z99": {k: {a: Band(10000, 10000)} for k in emergency.FIELDS}}
        books = dict.fromkeys(etos.EDITIONS, tables)
        out = mental.compare(2024, series, period, period, places=3, books=books, data=data)
        self.assertEqual(list(out["etos"]), ["4.0.7"])
        et = out["etos"]["4.0.7"]
        self.assertEqual(et["etos_only"]["priority"], 1)
        joint = et["etos_and_prior_rounded"]
        self.assertEqual((joint["priority"], joint["changed_places"]), (2, 1))
        self.assertEqual(joint["mental_health"]["primary"]["matched_identifiers"], 2)
        self.assertEqual(joint["other_settings"]["providers_by_coded_field"]["Chief Complaint"]["providers"], 1)
        for key in (a, b, c, d, e, "Z99"):
            self.assertNotIn(key, json.dumps(out))
        with self.assertRaisesRegex(ValueError, "provider"):
            mental.compare(2024, series, period, period, places=3, books=books)

    def test_gps_activity_is_separate_and_provider_files_are_optional(self):
        people, series = self.load()
        index = {self.long: "inactive", str(self.numeric): "active"}
        with (patch.object(mental, "checked", return_value=(people, series)),
              patch.object(releases.Asset, "checked", return_value=self.path),
              patch.object(settings, "holdouts", return_value=[]),
              patch.object(mental.gps, "checked_index", return_value=index) as check):
            simple = mental.analyse(self.path.parent, self.path)
            self.assertNotIn("gps", simple)
            self.assertEqual(set(simple["sha256"]), {a.filename for a in releases.SETTINGS})
            self.assertEqual(simple["etos_sha256"], {})
            check.assert_not_called()
            result = mental.analyse(self.path.parent, self.path, self.path)
            check.assert_called_once_with(self.path)
        self.assertEqual(result["gps"]["present_2025_26"]["primary"]["matched_identifiers"], 2)
        active = result["gps"]["active_2025_26"]["primary"]
        self.assertEqual((active["matched_identifiers"], active["matched_lower"], active["matched_upper"]), (1, 1, 4))
        self.assertNotIn("provisional", result["gps"]["active_2025_26"])
        self.assertIsNone(result["reported_snomed"]["presenting"]["2024"]["prior_year_same_field"])
        for text in (*index, "ignored-display", "ignored-marker"):
            self.assertNotIn(text, json.dumps(result))
