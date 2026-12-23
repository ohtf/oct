# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Check R10 arithmetic against complete small populations. No speech engine required."""

import unittest
from itertools import combinations, product
from math import comb
from types import SimpleNamespace
from unittest.mock import patch

from tools import check_transcription as trial


class TranscriptionTests(unittest.TestCase):
    def test_all_three_element_samples_of_three_binary_symbols(self):
        population = list(product("01", repeat=3))
        samples = list(combinations(population, 3))
        substitutions = swaps = 0
        for sample in samples:
            for a, b in combinations(sample, 2):
                substitutions += sum(x != y for x, y in zip(a, b, strict=True)) == 1
                swaps += b in ((a[1], a[0], a[2]), (a[0], a[2], a[1]))
        expected = trial.neighbours(3, 3, 2)
        self.assertAlmostEqual(expected["one_substitution"], substitutions / len(samples))
        self.assertAlmostEqual(expected["adjacent_transposition"], swaps / len(samples))
        self.assertEqual(trial.neighbours(1, 32)["one_substitution"], comb(32, 2))
        self.assertEqual(trial.neighbours(1, 32)["adjacent_transposition"], 0)
        self.assertEqual(trial.neighbours(6, 1)["one_substitution"], 0)
        with self.assertRaises(ValueError):
            trial.neighbours(1, 33)

    def test_insertion_counts_each_distinct_longer_word_once(self):
        # Delete in every position instead of inserting. Repeated symbols
        # produce fewer distinct short strings.
        for base in (2, 3, 4):
            for length in range(1, 5):
                larger = product(range(base), repeat=length + 1)
                pairs = sum(len({s[:i] + s[i + 1:] for i in range(len(s))}) for s in larger)
                full = trial.mixed(length, base**length, base**(length + 1), base)
                self.assertEqual(full["one_insertion"], pairs)
                self.assertEqual(full["distinct_insertions_per_string"], pairs // base**length)
                self.assertAlmostEqual(trial.mixed(length, 1, 2, base)["one_insertion"],
                                       2 * pairs / base**(2 * length + 1))
        self.assertEqual(trial.mixed(6, 0, 1)["one_insertion"], 0)
        with self.assertRaises(ValueError):
            trial.mixed(1, 32, 1025)

    def test_separate_check_counts(self):
        # Compare the numeric remainders directly for all two-symbol words.
        check = trial.check_symbol(2)
        missed = sum((b * 32 + a) % 37 == (d * 32 + c) % 37
                     for a, b, c, d in product(range(32), repeat=4) if a != c and b != d)
        self.assertEqual(check["two_substitutions"], {"patterns": (32 * 31)**2, "unchanged_check": missed})
        self.assertEqual(check["outside_identifier_alphabet"], sum(i % 37 >= 32 for i in range(1024)))
        for length in (6, 7):
            result = trial.check_symbol(length)
            self.assertEqual(result["substitution"], {"patterns": length * 992, "unchanged_check": 0})
            self.assertEqual(result["transposition"], {"patterns": comb(length, 2) * 992, "unchanged_check": 0})
        self.assertEqual(trial.check_symbol(6)["two_substitutions"]["unchanged_check"], 409952)

    def test_a_leading_zero_and_other_length_errors_escape_the_check(self):
        pairs = missed = 0
        for a, b, c in product(range(32), repeat=3):
            longer = 1024 * a + 32 * b + c
            for shorter in {32 * a + b, 32 * a + c, 32 * b + c}:
                pairs += 1
                missed += shorter % 37 == longer % 37
        self.assertEqual(trial.insertion_checks(2), {
            "pairs": pairs, "unchanged_check": missed, "leading_zero_pairs": 1024,
        })
        self.assertGreater(missed, 1024)
        self.assertEqual(trial.insertion_checks(6)["unchanged_check"], 6_444_344_633)

    def test_count_exact_readings_and_require_complete_output(self):
        self.assertEqual(trial.shared_readings(["a", "a", "a", "b", "b", "a b", "ab"], 7), {
            "strings": 7, "distinct_readings": 4, "strings_sharing_a_reading": 5,
            "pairs_sharing_a_reading": 4, "largest_group": 3,
        })
        for inputs in ([], ["a"], ["a", " "], ["a", "b", "c"]):
            with self.assertRaises(ValueError):
                trial.shared_readings(inputs, 2)
        self.assertEqual(len(set(trial.WORDS.values())), 32)
        self.assertEqual([trial.WORDS[c] for c in "0123456789"], "zero one two three four five six seven eight nine".split())
        for c in trial.ALPHABET[10:]:
            self.assertEqual(trial.WORDS[c][0].lower(), c)

    def test_phonetic_comparison_uses_synthetic_inputs_and_keeps_voices_separate(self):
        calls = []

        def stand_in(command, **options):
            self.assertEqual(command[:3], ["offline", "-q", "-v"])
            self.assertEqual(command[4:], ["--ipa"])
            examples = options["input"].splitlines()
            self.assertEqual(len(examples), 8)
            calls.append((command[3], examples[0], examples[-1]))
            # Make one voice collapse bare strings only.
            same = command[3] == "en-us" and " " not in examples[0]
            return SimpleNamespace(stderr="", stdout="x\n" * 8 if same else options["input"])

        with (patch.object(trial, "ALPHABET", "0z"),
              patch.object(trial.subprocess, "check_output", return_value="Test  Data at: /private\n"),
              patch.object(trial.subprocess, "run", side_effect=stand_in)):
            output = trial.speech("offline")
        self.assertEqual(output["engine"], "Test")
        self.assertEqual(len(calls), 18)
        self.assertEqual(calls[:3], [
            ("en-gb", "000000", "000zzz"),
            ("en-gb", "0 0 0 0 0 0", "0 0 0 z z z"),
            ("en-gb", "zero zero zero zero zero zero", "zero zero zero Zulu Zulu Zulu"),
        ])
        groups = output["by_voice_and_prefix"]
        self.assertEqual(set(groups), {"en-gb", "en-us"})
        for voice, prefixes in groups.items():
            self.assertEqual(set(prefixes), {"000", "xyz", "a1b"})
            for results in prefixes.values():
                for name, values in results.items():
                    same = voice == "en-us" and name == "bare"
                    self.assertEqual(values["strings_sharing_a_reading"], 8 if same else 0)
