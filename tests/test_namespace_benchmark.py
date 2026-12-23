# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import oct_terminology
from tools.namespace_benchmark import LANGUAGES, check_snapshot, populate, redraws


class NamespaceBenchmarkTests(unittest.TestCase):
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
