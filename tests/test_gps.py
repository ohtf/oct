# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0

import json
import tempfile
import unittest
from pathlib import Path

from tools.pilot import gps, usage


class GpsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "example.txt"

    def read(self, *rows):
        self.path.write_text("\t".join(gps.HEADER) + "\n" + "\n".join(rows), encoding="utf-8")
        return gps.read_index(self.path)

    def test_presence_includes_inactive_and_extension_origin(self):
        index = self.read("123000\t0\tFictional description\tFirst", "12345678100\t1\tFake\tSecond")
        rows = [
            usage.Addition("45678910100", 30, "other", True),
            usage.Addition("12345678100", 20, "finding", False),
            usage.Addition("123000", None, "finding", True),
        ]
        data = gps.compare(rows, index, 2)
        total = data["all"]
        self.assertEqual(total["present"]["identifiers"], 2)
        self.assertEqual(total["inactive"]["estimated_additions"], 2.5)
        self.assertEqual(total["absent"]["estimated_additions"], 30)
        self.assertAlmostEqual(total["present"]["percent"], 100 * 22.5 / 52.5)
        self.assertEqual(data["top_2"]["present"]["percent"], 40)
        self.assertEqual(data["by_partition"]["10"]["active"]["identifiers"], 1)
        self.assertEqual(data["by_gp_suffix"]["finding"]["present"]["percent"], 100)
        for private in ("First", "Fictional", "12345678100", "45678910100", "123000"):
            self.assertNotIn(private, json.dumps(data))
        with self.assertRaisesRegex(ValueError, "unchanged"):
            gps.analyse(self.path.parent, self.path)

    def test_reject_incomplete_release_or_unexpected_partition(self):
        row = "123000\t1\tA\tB"
        for bad in (row, "123001\t1\tA\t", "123002\t*\tA\tB", "000003\t0\tA\tB",
                    "123014\t0\tA\tB", "x\t1\tA\tB", "123005\t1\tA"):
            with self.subTest(row=bad), self.assertRaises(ValueError):
                self.read(row, bad)
        with self.assertRaisesRegex(ValueError, "empty"):
            self.read()
        self.path.write_text("Name\tStatus\n")
        with self.assertRaisesRegex(ValueError, "header"):
            gps.read_index(self.path)
        with self.assertRaisesRegex(ValueError, "partition"):
            gps.compare([usage.Addition("123222", 10, "other", True)], {}, 1)
