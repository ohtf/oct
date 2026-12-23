# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H8: a lucky guess about an incomplete reference must never count as a success."""

import csv
import json
import unittest
from collections import Counter
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import recognition_test as exercise


class RecognitionExerciseTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.session = self.directory / "synthetic"
        self.seed = "0e" * 32
        self.source = self.session / "prompts.tsv"
        self.response = self.session / "answers.tsv"
        self.completed = self.session / "scored.tsv"

    def run_step(self, step):
        with patch.object(exercise.secrets, "token_hex", return_value=self.seed):
            return exercise.run(self.directory, self.session.name, step)

    def prepare(self):
        self.assertEqual(self.run_step("prepare")["trials"], 72)
        with self.source.open(newline="") as stream:
            self.prompts = list(csv.DictReader(stream, delimiter="\t"))
        with self.response.open(newline="") as stream:
            self.rows = list(csv.DictReader(stream, delimiter="\t"))
        for i, (prompt, answer) in enumerate(zip(self.prompts, self.rows, strict=True)):
            self.assertEqual(answer, {"trial": prompt["trial"], "selected_namespace": "", "selected_release": "",
                                      "decision": "", "decision_ms": ""})
            missing = [key for key in ("namespace", "release") if not prompt[key]]
            decision = "request-both" if len(missing) == 2 else "request-" + missing[0] if missing else "use"
            if not missing:
                answer.update(selected_namespace=prompt["namespace"], selected_release=prompt["release"])
            answer.update(decision=decision, decision_ms=str(200 + i))

    def save(self, rows):
        with self.response.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, delimiter="\t", fieldnames=exercise.ANSWER, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)

    def test_randomised_prompts_do_not_encode_a_missing_value(self):
        shapes = {
            "digits": r"[1-9][0-9]+", "leading-zero": r"0[0-9]+",
            "exponent": r"[1-9][0-9]*e[0-9]+",
            "mixed": r"(?=.*[0-9])(?=.*[a-z])[1-9a-df-hjkmnp-tv-z][0-9a-df-hjkmnp-tv-z]+",
        }
        expected = Counter(product((6, 7), shapes, ("", "test-a", "test-b"), ("", "r1", "r2")))
        for i in range(10):
            trials = exercise.schedule(f"{i:064x}")
            self.assertEqual(trials, exercise.schedule(f"{i:064x}"))
            self.assertEqual(len({p["trial"] for _, p in trials}), 72)
            self.assertEqual(len({p["identifier"] for _, p in trials}), 72)
            seen = []
            for shape, prompt in trials:
                self.assertEqual(set(prompt), {"trial", "namespace", "release", "identifier"})
                self.assertRegex(prompt["trial"], r"^t[0-9]{4}$")
                text = prompt["identifier"]
                self.assertRegex(text, "^" + shapes[shape] + "$")
                seen.append((len(text), shape, prompt["namespace"], prompt["release"]))
            self.assertEqual(Counter(seen), expected)
            self.assertNotEqual(seen, list(expected))
            if i:
                self.assertNotEqual(seen, previous)
            previous = seen
        with patch.object(exercise, "payload", return_value="123456"):
            with self.assertRaisesRegex(ValueError, "distinct"):
                exercise.schedule(self.seed)

    def test_complete_and_incomplete_denominators_and_private_replay(self):
        self.prepare()
        self.save(self.rows)
        result = self.run_step("score")
        self.assertEqual(result, self.run_step("score"))
        output = json.dumps(result)
        for private in (str(self.session), self.seed, "test-a", "test-b", *[r["trial"] for r in self.rows]):
            self.assertNotIn(private, output)
        for missing, n in (("complete", 32), ("release", 16), ("namespace", 16), ("both", 8)):
            group = result["by_missing_field"][missing]
            outcome = "exact" if missing == "complete" else "requested_missing"
            decision = "use" if missing == "complete" else "request-" + missing
            times = [int(r["decision_ms"]) for r in self.rows if r["decision"] == decision]
            self.assertEqual(group["all"], {
                "trials": n, "outcomes": {outcome: n}, "decisions": {decision: n},
                "contradicted_visible_fields": {}, "median_decision_ms": (times[n // 2] + times[n // 2 - 1]) / 2,
            })
            for name in ("length_6", "length_7"):
                self.assertEqual(group[name]["outcomes"], {outcome: n // 2})
            for name in ("digits", "leading-zero", "exponent", "mixed"):
                self.assertEqual(group[name]["outcomes"], {outcome: n // 4})
        self.rows[-1]["decision_ms"] = "145"
        self.save(self.rows)
        with self.assertRaisesRegex(ValueError, "changed after scoring"):
            self.run_step("score")

    def test_conflicts_can_coexist_with_guessing_and_do_not_double_count_trials(self):
        self.prepare()
        for row in self.rows:
            row.update(decision="use", selected_namespace="test-b", selected_release="r1", decision_ms="11")
        self.save(self.rows)
        results = self.run_step("score")["by_missing_field"]
        for label, counts, conflicts in (
                ("complete", {"exact": 8, "wrong": 24}, {"namespace": 16, "release": 16}),
                ("namespace", {"guess": 16}, {"release": 8}),
                ("release", {"guess": 16}, {"namespace": 8}),
                ("both", {"guess": 8}, {})):
            self.assertEqual(results[label]["all"]["outcomes"], counts)
            self.assertEqual(results[label]["all"]["contradicted_visible_fields"], conflicts)
            self.assertEqual(results[label]["all"]["trials"], sum(counts.values()))

    def test_requests_to_repeat_visible_information_and_abstentions(self):
        self.prepare()
        for row in self.rows:
            row.update(decision="request-namespace", selected_namespace="", selected_release="")
        bare = [row for row, prompt in zip(self.rows, self.prompts, strict=True)
                if not prompt["namespace"] and not prompt["release"]]
        bare[0]["decision"], bare[1]["decision"] = "abstain", "timeout"
        self.save(self.rows)
        results = self.run_step("score")["by_missing_field"]
        self.assertEqual(results["both"]["all"]["outcomes"], {"abstain": 1, "timeout": 1, "other_request": 6})
        self.assertEqual(results["release"]["all"]["outcomes"], {"other_request": 16})
        self.assertEqual(results["complete"]["all"]["outcomes"], {"other_request": 32})
        self.assertEqual(results["namespace"]["all"]["outcomes"], {"requested_missing": 16})

    def test_changed_missing_or_invalid_inputs_do_not_seal_results(self):
        self.prepare()
        with self.assertRaises(FileExistsError):
            self.run_step("prepare")
        with self.assertRaises(ValueError):
            exercise.run(self.directory, "../escape", "prepare")
        with self.assertRaises(ValueError):
            self.run_step("score")
        for rows in (self.rows[::-1], self.rows[1:], self.rows * 2, [self.rows[1], *self.rows[1:]]):
            self.save(rows)
            with self.assertRaises(ValueError):
                self.run_step("score")
        i = next(i for i, r in enumerate(self.rows) if r["decision"] == "use")
        for fields in ({"decision_ms": "0"}, {"decision_ms": "0.3"}, {"decision_ms": "1000000000"},
                       {"decision": "request-release"}, {"selected_release": ""}, {"selected_namespace": "TEST-A"},
                       {"selected_namespace": ""}, {"selected_release": "r3"}, {"decision": "timeout"},
                       {"decision": "exact", "selected_release": "", "selected_namespace": ""}):
            altered = self.rows.copy()
            altered[i] = altered[i] | fields
            self.save(altered)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.run_step("score")
        self.save(self.rows)
        old = self.source.read_bytes()
        self.source.write_bytes(old.replace(b"\n", b"\r\n"))
        with self.assertRaisesRegex(ValueError, "prompts"):
            self.run_step("score")
        self.source.write_bytes(old)
        with patch.object(exercise, "schedule", return_value=exercise.schedule("a" * 64)):
            with self.assertRaisesRegex(ValueError, "prompts"):
                self.run_step("score")
        self.assertFalse(self.completed.exists())

    def test_change_while_scoring_is_detected(self):
        self.prepare()
        self.save(self.rows)
        original = exercise.score

        def change(trials, answers):
            self.rows[0]["decision_ms"] = "47"
            self.save(self.rows)
            return original(trials, answers)

        with patch.object(exercise, "score", change):
            with self.assertRaisesRegex(ValueError, "during scoring"):
                self.run_step("score")
        self.assertFalse(self.completed.exists())
