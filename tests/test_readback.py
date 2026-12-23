# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H8: rehearse synthetic transcription, detection and correction without human results."""

import csv
import json
import unittest
from collections import Counter
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import readback as rb


def replace(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


class ReadBackTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "exercise"
        self.seed = "e" * 64
        self.copies, self.probes, self.known = rb.schedule(self.seed)

    def run_step(self, step):
        with patch.object(rb.secrets, "token_hex", return_value=self.seed):
            return rb.run(self.root, self.folder.name, step)

    def test_balanced_disjoint_schedule_and_resolvable_errors(self):
        cases = self.copies + self.probes
        self.assertEqual((len(self.copies), len(self.probes)), (48, 96))
        self.assertEqual(len({t.reference.split(":")[1] for t in cases}), 144)
        self.assertEqual(len({t.token for t in cases}), 144)
        self.assertEqual(len(self.known), 144 * 4 * 2)
        self.assertNotEqual(self.copies, rb.schedule("f" * 64)[0])
        for method, check, length in product(("copy", "spoken", "screen-reader"), (True, False), (6, 7)):
            group = [t for t in cases if t.method == method and t.check == check
                     and len(t.reference.split(":")[1]) == length]
            self.assertEqual(Counter(t.kind for t in group), {
                "digits": 1, "mixed": 1, "leading-zero": 1, "repeat": 1, "unchanged": 4,
                "substitution": 1, "swap": 1, "length": 1, "namespace": 1,
            })
            for trial in group:
                self.assertIn(trial.reference, self.known)
                x, a = trial.reference.split(":")
                if trial.returned is None:
                    self.assertEqual(a.isdigit(), trial.kind == "digits")
                    self.assertEqual(a.startswith("0"), trial.kind == "leading-zero")
                    if trial.kind == "repeat":
                        self.assertTrue(any(u == v for u, v in zip(a, a[1:])))
                    continue
                self.assertIn(trial.returned, self.known)
                y, b = trial.returned.split(":")
                self.assertEqual(x != y, trial.kind == "namespace")
                if trial.kind == "substitution":
                    self.assertEqual(sum(u != v for u, v in zip(a, b, strict=True)), 1)
                elif trial.kind == "swap":
                    self.assertNotEqual(a, b)
                    self.assertIn(b, {a[:i] + a[i:i + 2][::-1] + a[i + 2:] for i in range(length - 1)})
                elif trial.kind == "length":
                    self.assertTrue("0" + a == b or "0" + b == a)
                else:
                    self.assertEqual(a, b)
                actual = rb.feedback(trial, trial.returned, self.known)
                self.assertEqual(actual["lookup"], "found")
                changed = trial.kind in {"substitution", "swap"}
                self.assertEqual(actual["check"], ("differs" if changed else "agrees") if check else "off")

    def test_exact_strings_and_separate_check_values(self):
        # Numerals in the 32-symbol alphabet, interpreted as positional values.
        for text, value in (("000000", 0), ("000010", 32), ("000014", 36), ("000015", 0),
                            ("zzz000", (32**3 - 1) * 32**3 % 37), ("1234e2", 2), ("123400", 33)):
            self.assertEqual(rb.remainder(text), value)
        trial = rb.Trial("t0001", "copy", True, "test-a:001234", "mixed", None)
        known = {trial.reference, "test-b:001234", "test-a:0001234"}
        for inp, state, result in (
                ("test-a:001234", "exact", "agrees"),
                ("test-a:0001234", "wrong_identifier", "agrees"),
                ("test-b:001234", "wrong_namespace", "agrees"),
                ("test-a:001243", "unresolved", "differs"),
                ("test-a:001234 ", "unresolved", "unavailable"),
                ("TEST-A:001234", "unresolved", "agrees"),
                ("001234", "unresolved", "unavailable"),
                ("test-a001234", "unresolved", "unavailable"),
                ("test-a::001234", "unresolved", "unavailable"),
                ("test-a:OO1234", "unresolved", "unavailable"),
                ("abstain", "abstain", "unavailable"), ("timeout", "timeout", "unavailable")):
            self.assertEqual(rb.outcome(trial, rb.entry(inp), known), state)
            self.assertEqual(rb.feedback(trial, inp, known)["check"], result)

    def prepare(self):
        self.assertEqual(self.run_step("prepare")["copies"], 48)
        self.first = self.folder / "first.tsv"
        self.answers = rb.forms.read(self.first, rb.FIRST)
        for i, (row, t) in enumerate(zip(self.answers, self.copies, strict=True)):
            self.assertEqual(row, {"trial": t.token, "entry": "", "entry_ms": ""})
            row.update(entry=t.reference, entry_ms=str(1000 + i))
        replace(self.first, self.answers)

    def decide(self):
        self.assertEqual(self.run_step("feedback")["compare"], 96)
        self.feedback = self.folder / "feedback"
        for name, trials in (("review.tsv", self.copies), ("compare.tsv", self.probes)):
            path = self.feedback / name
            rows = rb.forms.read(path, rb.DECISION)
            for row, t in zip(rows, trials, strict=True):
                row.update(decision="keep", decision_ms="500")
                if row["check"] == "differs":
                    row.update(decision="correct", decision_ms="450", correction=t.reference, correction_ms="655")
            replace(path, rows)

    def test_report_keeps_unaided_entries_separate_from_inserted_errors(self):
        self.prepare()
        # Simulate one transcription error. Deliberate errors are in the later comparisons.
        first = self.copies[0]
        self.answers[0]["entry"] = first.reference.upper()
        replace(self.first, self.answers)
        self.decide()
        result = self.run_step("score")
        self.assertEqual(result, self.run_step("score"))
        encoded = json.dumps(result)
        for text in (self.seed, first.token, "test-a:", "test-b:", str(self.folder)):
            self.assertNotIn(text, encoded)
        for method, check in product(rb.METHODS, ("check", "no_check")):
            observed = result["transcription"][method][check]
            invalid = method == first.method and (check == "check") == first.check
            self.assertEqual(observed["all"]["trials"], 8)
            self.assertEqual(observed["all"]["returned"]["exact"], 8 - invalid)
            self.assertEqual(observed["all"]["final"]["unresolved"], int(invalid))
            self.assertEqual(observed["all"]["check_warnings"], 0)
            for length in (6, 7):
                self.assertEqual(observed[f"length_{length}"]["trials"], 4)
            artificial = result["comparison"][method][check]
            n = 4 if check == "check" else 0
            self.assertEqual(artificial["all"]["trials"], 16)
            self.assertEqual(artificial["all"]["final"], {
                "exact": 8 + n, "wrong_identifier": 6 - n, "wrong_namespace": 2,
            })
            self.assertEqual(artificial["all"]["flagged"], n)
            self.assertEqual(artificial["all"]["recovered"], n)
            self.assertEqual(artificial["all"]["errors"], 8)
            self.assertEqual(artificial["all"]["detected_errors"], n)
            self.assertEqual(artificial["all"]["corrected_errors"], n)
            self.assertEqual(artificial["all"]["false_flags"], 0)
            self.assertEqual(artificial["unchanged"]["flagged"], 0)
            self.assertEqual(artificial["length"]["flagged"], 0)
            self.assertIsNone(artificial["all"]["median_entry_ms"])
            self.assertEqual(artificial["all"]["median_detection_ms"], 450 if n else None)
            self.assertEqual(artificial["all"]["median_correction_ms"], 655 if n else None)
            self.assertEqual(artificial["all"]["median_time_to_fix_ms"], 1105 if n else None)
        scores = self.feedback / "compare.tsv"
        scores.write_bytes(scores.read_bytes().replace(b"\t500\t", b"\t501\t", 1))
        with self.assertRaisesRegex(ValueError, "after scoring"):
            self.run_step("score")

    def test_wrong_valid_references_refusals_and_unsuccessful_corrections(self):
        trial = self.copies[0]
        other = self.copies[1].reference
        wrong = "test-a:??????"
        responses = []
        for inp, decision, correction in ((trial.reference, "reject", ""), ("timeout", "abstain", ""),
                                          ("abstain", "correct", trial.reference), (wrong, "correct", other),
                                          (wrong, "timeout", ""), (wrong, "reject", "")):
            responses.append(dict(rb.feedback(trial, inp, self.known), decision=decision, decision_ms="249",
                                  correction=correction, correction_ms="675" if correction else ""))
        report = rb.score([trial] * 6, responses, self.known, {trial.token: 105})
        group = report[trial.method]["check" if trial.check else "no_check"]["all"]
        self.assertEqual((group["flagged"], group["lost_exact"], group["recovered"]), (4, 1, 1))
        self.assertEqual((group["errors"], group["detected_errors"], group["corrected_errors"]), (3, 2, 0))
        self.assertEqual(group["false_flags"], 1)
        self.assertIsNone(group["median_time_to_fix_ms"])
        self.assertEqual(group["median_entry_ms"], 105)
        self.assertEqual(group["final"]["wrong_identifier"] + group["final"]["wrong_namespace"], 1)
        self.assertEqual(group["final"]["reject"], 2)

    def test_changed_schedule_or_source_stops_before_feedback(self):
        self.prepare()
        with patch.object(rb, "schedule", return_value=(self.copies, self.probes[::-1], self.known)):
            with self.assertRaisesRegex(ValueError, "schedule changed"):
                self.run_step("feedback")
        source = self.folder / "sources.tsv"
        source.write_bytes(source.read_bytes().replace(b"test-", b"testx", 1))
        with self.assertRaisesRegex(ValueError, "sources"):
            self.run_step("feedback")
        self.assertFalse((self.folder / "feedback").exists())

    def test_incomplete_edited_or_reused_sessions_stop(self):
        self.prepare()
        with self.assertRaises(FileExistsError):
            self.run_step("prepare")
        with self.assertRaises(ValueError):
            rb.run(self.root, "../exercise", "prepare")
        for fields in ({"entry": ""}, {"entry": "=123400"}, {"entry": "test-a:" + "1" * 14},
                       {"trial": self.copies[1].token}, {"entry_ms": "0"}, {"entry_ms": "-1"}):
            replace(self.first, [self.answers[0] | fields, *self.answers[1:]])
            with self.assertRaises(ValueError):
                self.run_step("feedback")
            self.assertFalse((self.folder / "feedback").exists())
        replace(self.first, self.answers)
        self.decide()
        with self.assertRaises(FileExistsError):
            self.run_step("feedback")
        replace(self.first, [self.answers[0] | {"entry_ms": "30"}, *self.answers[1:]])
        with self.assertRaisesRegex(ValueError, "frozen"):
            self.run_step("score")
        replace(self.first, self.answers)
        path = self.feedback / "review.tsv"
        rows = rb.forms.read(path, rb.DECISION)
        for fields in ({"decision": ""}, {"decision": "correct"}, {"decision_ms": "8.5"},
                       {"correction_ms": "1"}, {"correction": "123456"}, {"lookup": "unresolved"},
                       {"check": "unchecked"}, {"returned": "000000"}, {"decision": "correct",
                        "correction": rows[0]["returned"], "correction_ms": "1"}):
            replace(path, [rows[0] | fields, *rows[1:]])
            with self.assertRaises(ValueError):
                self.run_step("score")
            self.assertFalse((self.feedback / "scored.tsv").exists())
        replace(path, rows)
        self.run_step("score")
