# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Test isolated report sections and aggregate comparisons with non-clinical markers."""

import hashlib
import json
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import laboratories as labs, releases, sources, triage


class LaboratoryTests(unittest.TestCase):
    def test_download_pins_only_the_dated_section(self):
        part = b"<table>Sample</table>"
        page = (b'name="dc.date.modified" content="2021" '
                b'/doc/open-government-licence/version/3/">Open Government Licence v3.0</a>'
                + part + b"After")
        section = releases.ReportSection(
            "section.html", "https://example.org/", hashlib.sha256(part).hexdigest(), len(part),
            "2021", "<table>", "After",
        )
        with TemporaryDirectory() as tmp, patch("urllib.request.urlopen") as fetch:
            for invalid in (page + part, page[:-1], page.replace(b"Sample", b"Change"),
                            page.replace(b"2021", b"2022"), page.replace(b"v3.0", b"v2.0"),
                            page + b"." * 524288):
                fetch.return_value = BytesIO(invalid)
                fetch.return_value.geturl = lambda: section.url
                with self.assertRaises(ValueError):
                    section.fetch(Path(tmp))
                self.assertFalse(list(Path(tmp).iterdir()))
            fetch.return_value = BytesIO(b"Navigation" + page + b"Footer")
            fetch.return_value.geturl = lambda: section.url
            self.assertEqual(section.fetch(Path(tmp)).read_bytes(), part)
        for name in ("candidates", "investigations"):
            self.assertTrue(set(releases.GROUPS["laboratories"]).isdisjoint(releases.GROUPS[name]))

    def test_phase_two_retains_duplicates_and_omits_empty_cells(self):
        cells = []
        for n in range(30):
            row = ["<td> Example </td>" if n < count else "<td>&nbsp;</td>" for count in (21, 15, 30, 4)]
            cells.append("<tr>" + "".join(row) + "</tr>")
        table = ("<table><tbody><tr>" + "<th/>" * 4 + "</tr>" + "".join(cells) + "</tbody></table>").encode()
        entries = labs.read_section("phase_2", table)
        self.assertEqual(entries, [labs.Entry("Example", False)] * 70)
        with self.assertRaises(ValueError):
            labs.read_section("phase_2", table.replace(b"&nbsp;", b"extra", 1))

    def test_visible_text_only_and_no_repeated_list(self):
        paragraph = b'<p>A <abbr title="Hidden">B</abbr> &amp; C </p>'
        section = b"<h3/>" + paragraph * 70
        self.assertEqual(labs.read_section("phase_3", section), [labs.Entry("A B & C", True)] * 70)
        level = b"<h3/>" + b"".join(b"<h4/>" + paragraph * n for n in (13, 8, 1, 3))
        self.assertEqual(labs.read_section("phase_4", level * 2), [labs.Entry("A B & C", True)] * 25)
        for bad in (level, level + level.replace(b" C ", b" D ", 1), level * 2 + paragraph):
            with self.assertRaises(ValueError):
                labs.read_section("phase_4", bad)
        for bad in (section.replace(b"abbr", b"em"), section.replace(paragraph, b"<p/>", 1), section + b"<"):
            with self.assertRaises(ValueError):
                labs.read_section("phase_3", bad)

    def test_no_inference_from_shared_or_ingredient_spellings(self):
        a, b, c = (labs.Entry(value, False) for value in ("Alpha", "Beta", "Gamma"))
        index = triage.Index([sources.Candidate(s, str(i), value, None) for i, (s, value) in enumerate((
            ("RXNORM", "ALPHA"), ("RXNORM", "Alpha"), ("RXNORM", "beta"), ("OBI", "Beta"),
        ))])
        result = labs.compare({"early": [a, b, a], "later": [b, c]}, index)
        self.assertEqual(result["reports"]["early"]["matched_rows"], 3)
        self.assertEqual(result["shared_spellings"], {"early_and_later": 1})
        self.assertEqual(result["distinct_spellings_by_number_of_reports"], {1: 2, 2: 1})
        self.assertEqual(result["one_row_per_distinct_spelling"], {
            "rows": 3, "matched_rows": 2, "matched_rows_by_source": {"RXNORM": 2, "OBI": 1},
            "matched_without_rxnorm": 1,
        })
        for text in ("Alpha", "Beta", "Gamma", "RXNORM:0", "OBI:3"):
            self.assertNotIn(text, json.dumps(result))
