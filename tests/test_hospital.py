# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Synthetic HES-shaped input. No clinical descriptions, patient data or downloads."""

import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tools.pilot import hospital


class HospitalTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def table(self, rows, header=0):
        path = self.root / "counts.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(hospital.HEADERS[header])
            for i, row in enumerate(rows):
                writer.writerow([i, *row])
        return path

    def workbook(self, rows, kind="diagnosis", *, changed=False):
        name, every, main = hospital.SHEETS[kind]
        book = ET.Element("workbook", xmlns="urn:fixture")
        sheets = ET.SubElement(book, "sheets")
        for title in ["unused"] * 5 + [name]:
            ET.SubElement(sheets, "sheet", name=title)
        strings = ET.Element("sst", xmlns="urn:fixture")
        sheet = ET.Element("worksheet", xmlns="urn:fixture")
        data = ET.SubElement(sheet, "sheetData")
        for i, values in enumerate([("Columns", "changed" if changed else every, main), *rows], 1):
            row = ET.SubElement(data, "row", r=str(i))
            for column, value in zip(("A", "H", "I"), values, strict=True):
                cell = ET.SubElement(row, "c", r=f"{column}{i}")
                if value is None:
                    continue
                if isinstance(value, str):
                    cell.set("t", "s")
                    ET.SubElement(cell, "v").text = str(len(strings))
                    ET.SubElement(ET.SubElement(strings, "si"), "t").text = value
                else:
                    ET.SubElement(cell, "v").text = str(value)
        path = self.root / "positions.xlsx"
        with ZipFile(path, "w") as z:
            z.writestr("xl/workbook.xml", ET.tostring(book))
            z.writestr("xl/sharedStrings.xml", ET.tostring(strings))
            z.writestr("xl/worksheets/sheet6.xml", ET.tostring(sheet))
        return path

    def test_primary_layouts_and_separate_suppression(self):
        for index in range(4):
            key = "X12Z" if index == 0 else "X12.Z"
            suffix = "_Sum" if index == 2 else ""
            rows = [
                [key, "OPERTN_4_01", "FCE_Sum", 7], [key, "OPERTN_4_01", "FCE_DAY_CASES" + suffix, "*"],
                [key, "OPERTN_4_01", "FCE_BED_DAYS" + suffix, 0], [key, "OPERTN_4_01", "FCE_Male_Sum", 3],
                ["-", "OPERTN_4_01", "FCE_SUM", 800], ["&", "OPERTN_4_01", "FCE_SUM", 400],
                ["X12", "OPERTN_3_01", "FCE_SUM", 700],
            ]
            values, skipped = hospital.primary(self.table(rows, index), "procedure")
            self.assertEqual(values, {
                "primary": {"X12.Z": 7}, "day_cases": {"X12.Z": None}, "bed_days": {"X12.Z": 0},
            })
            self.assertEqual(skipped, 2)

    def test_invalid_primary_data(self):
        rows = [["Y01R", "DIAG_4_01", key, 1] for key in ("FCE_SUM", "FCE_DAY_CASES", "FCE_BED_DAYS")]
        for bad in (rows[:2], rows + rows[:1], [*rows, ["short"]], [*rows[1:], ["X01", *rows[0][1:]]],
                    [*rows[1:], [*rows[0][:3], -1]], [*rows[1:], [*rows[0][:3], ""]]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                hospital.primary(self.table(bad), "diagnosis")
        with self.assertRaisesRegex(ValueError, "category"):
            hospital.primary(self.table(rows, 3), "diagnosis")
        empty = self.root / "empty.csv"
        empty.touch()
        with self.assertRaisesRegex(ValueError, "header"):
            hospital.primary(empty, "diagnosis")
        with self.assertRaisesRegex(ValueError, "day cases"):
            hospital.primary(self.table([rows[0], [*rows[1][:3], 2], rows[2]]), "diagnosis")

    def test_workbook_cross_check_preserves_each_source(self):
        keys = ("X12.Z", "X21.Y", "X44.Q")
        rows = [[key, "DIAG_4_01", name, v] for key, values in zip(keys, ((5, 1, 2), (4, "*", 0), ("*", 1, 3)))
                for name, v in zip(("FCE_SUM", "FCE_DAY_CASES", "FCE_BED_DAYS"), values)]
        book = self.workbook([
            (keys[0], 8, 5), (keys[1], "*", 9), (keys[2], 4, None), ("X52.X", 10, "*"),
            ("other", 12, None), ("footer", None, None),
        ])
        data = hospital.read(self.table(rows, 3), book, "diagnosis", (1, 2))
        self.assertEqual(data.measures["primary"], {keys[0]: 5, keys[1]: 4})
        self.assertEqual(data.measures["all_positions"], {keys[0]: 8, keys[2]: 4, "X52.X": 10})
        result = data.summary
        self.assertEqual(result["excluded_workbook_rows"], 1)
        self.assertEqual(result["blank_main"], 1)
        self.assertEqual(result["all_positions_with_blank_main"], 4)
        self.assertEqual(result["primary_cross_check"], {
            "shared": 2, "disagreements": 1, "csv_only": 1, "workbook_only": 1,
            "places_changed_using_workbook": {"1": 1, "2": 0},
        })
        self.assertEqual(result["measures"]["bed_days"], {"count": 5, "numeric": 3, "zero": 1, "suppressed": 0})
        self.assertEqual(result["measures"]["day_cases"], {"count": 2, "numeric": 2, "zero": 0, "suppressed": 1})
        self.assertEqual(result["workbook_main"], {"count": 14, "numeric": 2, "zero": 0, "suppressed": 1})
        for key in keys:
            self.assertNotIn(key, json.dumps(result))

    def test_inconsistent_workbook(self):
        sample = ("X01.Y", 3, 1)
        for bad in ([], [sample, sample], [(sample[0], 2, 3)], [(sample[0], None, 1)],
                    [(sample[0], "?", 1)], [("X01", 4, 2)], [(sample[0], 3, None)]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                hospital.positions(self.workbook(bad), "diagnosis")
        with self.assertRaisesRegex(ValueError, "sheet"):
            hospital.positions(self.workbook([sample], "procedure"), "diagnosis")
        with self.assertRaisesRegex(ValueError, "headings"):
            hospital.positions(self.workbook([sample], changed=True), "diagnosis")
        with self.assertRaisesRegex(ValueError, "invalid hospital workbook"):
            hospital.positions(self.table([]), "diagnosis")

    def test_frozen_selections_and_separate_target_denominators(self):
        # At one place balancing favours all_positions alphabetically. At
        # two, the position rule chooses A while the four-measure rule takes B.
        old = hospital.Annual({
            "primary": {"B": 5, "A": 5}, "all_positions": {"B": 10, "C": 80, "A": 10},
            "day_cases": {"B": 4, "A": 1}, "bed_days": {"B": 10, "A": 2},
        }, {})
        new = hospital.Annual({
            "primary": {"A": 2, "B": 6, "D": 12}, "all_positions": {"A": 3, "B": 8, "C": 7, "D": 32},
            "day_cases": {"A": 1, "B": 3}, "bed_days": {"B": 1, "C": 3},
        }, {})
        result = hospital.compare(old, new, (1, 2))
        cut = result["cuts"]["1"]
        self.assertEqual(cut["primary"]["measures"]["primary"], {"count": 2, "numeric_matches": 1, "percent": 10})
        self.assertEqual(cut["primary"]["measures"]["day_cases"]["percent"], 25)
        self.assertEqual(cut["primary"]["measures"]["all_positions"]["percent"], 6)
        self.assertEqual(cut["all_positions"]["measures"]["all_positions"]["percent"], 14)
        self.assertEqual(cut["all_positions"]["measures"]["primary"]["numeric_matches"], 0)
        self.assertEqual(cut["all_positions"]["measures"]["bed_days"]["percent"], 75)
        cut = result["cuts"]["2"]
        self.assertEqual(cut["balanced_positions"]["measures"]["all_positions"]["count"], 10)
        self.assertEqual(cut["balanced_measures"]["measures"]["all_positions"]["count"], 15)
        self.assertEqual(cut["balanced_measures"]["different_from_primary"], 1)
        self.assertEqual(result["all_numeric_primary_categories"]["all_positions"]["count"], 11)
        for cuts in ((), (0,), (3,)):
            with self.assertRaisesRegex(ValueError, "rank cuts"):
                hospital.compare(old, new, cuts)
