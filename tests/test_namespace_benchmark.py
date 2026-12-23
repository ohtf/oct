# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import oct_terminology
from tools.check_interchange import compare, examples, exposure
from tools.namespace_benchmark import LANGUAGES, check_snapshot, populate, redraws


class NamespaceBenchmarkTests(unittest.TestCase):
    def test_identifier_exposure_and_conversion(self):
        # Two marked strings out of four, choose two without replacement.
        self.assertAlmostEqual(exposure(2, 2, 4)["probability_at_least_one"], 5 / 6)
        self.assertEqual(exposure(2, 2, 4)["expected"], 1)
        self.assertEqual(exposure(3, 2, 4)["probability_at_least_one"], 1)
        self.assertEqual(exposure(0, 4, 4)["probability_at_least_one"], 0)
        self.assertEqual(next(examples()), "000000")
        changes = compare(["000001", "1234e2", "123400"], [
            ["1", "1", "oct:000001"], ["123400", "1.23E+05", "oct:1234e2"],
            ["123400", "123400", "oct:123400"],
        ])
        self.assertEqual(changes, {"rows": 3, "bare_changed": 2, "quoted_changed": 2,
                                   "qualified_changed": 0, "bare_became_other_valid_identifier": 1})
        with self.assertRaises(ValueError):
            compare(["1234e2"], [])

    def test_known_small_space(self):
        # There are 4*3*2 successful sequences without repetition out of 4**3 draws.
        model = redraws(4, 3)
        self.assertAlmostEqual(model["probability_any_redraw"], 1 - 24/64)
        self.assertAlmostEqual(model["expected_redraws"], 1/3 + 2/2)
        self.assertEqual(model["next_draw_taken"], 3/4)
        self.assertEqual(redraws(4, 0)["expected_redraws"], 0)
        self.assertEqual(redraws(4, 4)["next_draw_taken"], 1)
        with self.assertRaises(ValueError):
            redraws(4, 5)

    def test_fixtures_are_disposable_and_validate(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture"
            size = populate(path, 20, LANGUAGES)
            with self.assertRaises(FileExistsError):
                populate(path, 1, LANGUAGES)
            files = [p for p in path.rglob("*") if p.is_file()]
            self.assertEqual(len(files), 201)
            self.assertEqual(size, sum(p.stat().st_size for p in files))
            out = json.dumps(oct_terminology.build(path)).encode()
            check_snapshot(out, 20, LANGUAGES)
            with self.assertRaises(ValueError):
                check_snapshot(out, 21, LANGUAGES)
