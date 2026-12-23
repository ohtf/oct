# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Synthetic dated field tests. No actual specifications, identifiers or descriptions."""

import json
import unittest
from collections import Counter
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tools.pilot import emergency, etos, medicines, providers, releases, settings, usage


class EtosTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.book = self.folder / "synthetic.xlsx"
        self.a, self.b, self.c, self.d = (f"123456789012310{i}" for i in range(4))

    def fixture(self, entries, *, calendar="0", change=None):
        strings = ET.Element("sst")
        book = ET.Element("workbook")
        ET.SubElement(book, "workbookPr", date1904=calendar)
        sheets = ET.SubElement(book, "sheets")
        names = {22: "13.4 CHIEF COMPLAINT", 44: "22.1 INVESTIGATION", 46: "23.1 TREATMENT"}
        with ZipFile(self.book, "w") as z:
            for n in range(1, 47):
                ET.SubElement(sheets, "sheet", name=names.get(n, "Other"))
                if n not in names:
                    continue
                sheet = ET.Element("worksheet")
                data = ET.SubElement(sheet, "sheetData")
                rows = [("SNOMED_Code", "Valid_From", "Valid_To")]
                rows.extend(entries if n == 22 else [(self.c, 42979, None)])
                for i, row in enumerate(rows, 1):
                    node = ET.SubElement(data, "row", r=str(i))
                    for col, value in zip("IQR" if n == 22 else "IPQ", row, strict=True):
                        cell = ET.SubElement(node, "c", r=f"{col}{i}")
                        if value is None:
                            continue
                        if isinstance(value, str):
                            cell.set("t", "s")
                            ET.SubElement(cell, "v").text = str(len(strings))
                            ET.SubElement(ET.SubElement(strings, "si"), "t").text = value
                        else:
                            ET.SubElement(cell, "v").text = str(value)
                if n == 22 and change:
                    change(data)
                ET.SubElement(data, "row", r=str(len(rows) + 1))
                z.writestr(f"xl/worksheets/sheet{n}.xml", ET.tostring(sheet))
            z.writestr("xl/sharedStrings.xml", ET.tostring(strings))
            z.writestr("xl/workbook.xml", ET.tostring(book))

    def load(self, version="4.0.7"):
        edition = etos.Edition(version, 2024, releases.digest(self.book))
        with patch.object(etos, "EDITIONS", (edition,)):
            return etos.checked(self.book)[1]

    def test_unchanged_workbook_exact_text_and_whole_reporting_year(self):
        self.fixture([(self.a, 45383, 45747), (self.b, 45748, 46112), (self.d, None, 42979)])
        with self.assertRaisesRegex(ValueError, "unchanged"):
            etos.checked(self.book)
        a, b, d = self.load()["Chief Complaint"]
        self.assertEqual((a.identifier, a.start, a.end), (self.a, date(2024, 4, 1), date(2025, 3, 31)))
        self.assertEqual((b.identifier, b.start, b.end), (self.b, date(2025, 4, 1), date(2026, 3, 31)))
        self.assertEqual([x.covers(2024) for x in (a, b, d)], [True, False, False])
        self.assertEqual([x.covers(2025) for x in (a, b, d)], [False, True, False])
        for start, end in ((45749, None), (45748, 46111), (None, 46112)):
            self.fixture([(self.a, start, end)])
            with self.assertRaisesRegex(ValueError, "partial year"):
                self.load()["Chief Complaint"][0].covers(2025)

    def test_refuse_numeric_or_calculated_keys_duplicate_rows_and_unknown_dates(self):
        row = (self.a, 45748, None)
        for rows in ([], [row, row], [(int(self.a), 45748, None)], [(self.a + " ", 45748, None)],
                     [(self.a, None, None)], [(self.a, 45748, 45747)], [(self.a, "45748", None)],
                     [(self.a, 45748.5, None)], [(self.a, 60, None)]):
            self.fixture(rows)
            with self.subTest(rows=rows), self.assertRaises(ValueError) as error:
                self.load()
            self.assertNotIn(self.a, str(error.exception))
        for change in (lambda data: ET.SubElement(data[1][0], "f"),
                       lambda data: ET.SubElement(data[1][1], "f"),
                       lambda data: data[1][1].set("t", "str"),
                       lambda data: setattr(data[0][0][0], "text", "2"),
                       lambda data: data[1].remove(data[1][2]),
                       lambda data: data[1][0].set("r", "I99")):
            self.fixture([row], change=change)
            with self.assertRaises(ValueError):
                self.load()
        self.fixture([row], calendar="1")
        with self.assertRaisesRegex(ValueError, "calendar"):
            self.load()

    def test_discard_malformed_text_and_count_only_exclusions_in_the_reporting_year(self):
        valid = (self.b, 42979, None)
        bad = (self.a + " ", 45748, None)
        for rows in ([valid, bad], [bad, valid]):
            self.fixture(rows)
            tables = self.load("4.0.8")
            self.assertNotIn(self.a, repr(tables))
            self.assertIn(etos.Entry(None, date(2025, 4, 1), None), tables["Chief Complaint"])
            for year, n in ((2024, 0), (2025, 1)):
                self.assertEqual(etos.dated_identifiers(year, tables)["Chief Complaint"], ({self.b}, n))
            with self.assertRaises(ValueError):
                self.load("4.0.7")
        self.fixture([valid, (self.a + " ", 45749, None)])
        with self.assertRaisesRegex(ValueError, "partial year"):
            etos.dated_identifiers(2025, self.load("4.0.8"))

    def test_require_the_pinned_exception_shape_count_and_field(self):
        valid = (self.b, 42979, None)
        bad = (self.a + " ", 45748, None)
        for extra in ([], [bad, bad], [bad, (self.d + " ", 45748, None)]):
            self.fixture([valid, *extra])
            with self.assertRaisesRegex(ValueError, "quarantine"):
                self.load("4.0.8")
        for value in (self.a + "  ", " " + self.a, self.a + "\t", self.a[1:] + " ", "0" + self.a[1:] + " "):
            self.fixture([valid, (value, 45748, None)])
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.load("4.0.8")
        self.c += " "  # Malformed text on a different sheet must also stop the read.
        self.fixture([valid, bad])
        with self.assertRaises(ValueError):
            self.load("4.0.8")

    def test_individual_fields_and_shared_budget_are_separate(self):
        a, b, c, d = self.a, self.b, self.c, self.d

        def row(key):
            return etos.Entry(key, date(2025, 4, 1), None)

        tables = {"Chief Complaint": [row(a), row(None), etos.Entry(d, None, date(2025, 3, 31))],
                  "Investigation": [row(a), row(c)], "Treatment Code": [row(c)]}
        fields = {k: emergency.Field({a: 8000, b: 1000, c: 1000}, 10000, 0, 0) for k in emergency.FIELDS}
        data = {"Z99": {n: {k: providers.Band(v, v) for k, v in f.counts.items()} for n, f in fields.items()}}
        stock = medicines.Stock({}, Counter({a: 2}), Counter({a: 2}))
        previous = [d, a, b]
        target = settings.Period([usage.Addition(d, 10, "other", True)], fields, Counter({b: 2}), 2, stock)
        result = etos.compare(2025, tables, previous, target, data, places=2)
        complaint = result["fields_separately"]["Chief Complaint"]
        self.assertEqual((complaint["rows"], complaint["dated_rows"], complaint["quarantined_in_year"]), (3, 2, 1))
        self.assertEqual(set(complaint), {"rows", "dated_rows", "quarantined_in_year", "exact_identifiers",
                                          "field", "national", "local"})
        self.assertEqual(complaint["national"]["count"], 8000)
        self.assertEqual(complaint["local"]["minimum_percent_lower"], 80)
        self.assertEqual(result["priority_identifiers"], 2)
        self.assertEqual(result["priority_absent_from_earlier_data"], 1)
        self.assertEqual(result["places_changed_from_balanced"], 1)
        national = result["priority_then_balanced"]["national"]
        self.assertEqual(national["places"], 2)
        self.assertEqual(national["emergency"]["Chief Complaint"]["count"], 9000)
        self.assertEqual(national["gp"]["percent"], 0)
        self.assertEqual(national["scmd"]["matched"], 2)
        self.assertEqual(national["pca"]["matched"], 0)
        self.assertEqual(result["national_thresholds"]["95"]["rank"], 4)
        three = etos.compare(2025, tables, previous, target, data, 3)
        self.assertEqual(three["priority_then_balanced"]["national"]["gp"]["percent"], 100)
        for key in (a, b, c, d, "Z99"):
            self.assertNotIn(key, json.dumps(result))
        for places in (1, 4):
            with self.assertRaisesRegex(ValueError, "budget"):
                etos.compare(2025, tables, previous, target, data, places)

    def test_version_dates_restrict_holdouts(self):
        old, new = etos.EDITIONS
        paths = [Path(v.version) for v in (old, new)]

        def read(path):
            return (old if path == paths[0] else new), path.name

        def compare(year, version, order, target, data):
            self.assertEqual((order, data), (year - 2, year))
            self.assertEqual(year, target.fields)
            return version

        with patch.object(etos, "checked", side_effect=read), \
                patch.object(releases.Asset, "checked", return_value=self.book), \
                patch.object(settings, "holdouts") as held, \
                patch.object(providers, "read", side_effect=lambda path, year, fields: year), \
                patch.object(settings, "full_order", side_effect=lambda groups: groups), \
                patch.object(etos, "compare", side_effect=compare):
            held.return_value = []
            for year in range(2022, 2026):
                earlier = Mock()
                earlier.groups.return_value = year - 2
                held.return_value.append((year, earlier, Mock(fields=year), None, None))
            for subset in (paths, paths[:1], paths[1:]):
                result = etos.analyse(self.folder, subset)
                self.assertEqual(set(result["holdouts"]), {"2024", "2025"} if paths[0] in subset else {"2025"})
                self.assertEqual(result["holdouts"]["2025"], {p.name: p.name for p in subset})
                if paths[0] in subset:
                    self.assertEqual(result["holdouts"]["2024"], {"4.0.7": "4.0.7"})
            with self.assertRaisesRegex(ValueError, "repeated"):
                etos.analyse(self.folder, [paths[0], paths[0]])
            with self.assertRaisesRegex(ValueError, "workbooks"):
                etos.analyse(self.folder, [])
