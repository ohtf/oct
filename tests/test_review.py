# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Exercise private reviews with synthetic non-clinical data only."""

import csv
import hashlib
import json
import unittest
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from tools.pilot import gaps, releases, review, sources, translations, triage


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.rows = [
            sources.Candidate("DOID", "1", "Sample", False),
            sources.Candidate("ORPHA", "2", "SAMPLE", True),
            sources.Candidate("SYMP", "3", "Other", True),
        ]
        self.folder = triage.write_queue(self.directory, "review", date.today(), self.rows, triage.Index(self.rows))
        review.prepare(self.folder, self.rows)

    def record(self, role, pos, /, **overrides):
        path = self.folder / f"{role}.tsv"
        with path.open("r", encoding="utf-8", newline="") as stream:
            data = list(csv.DictReader(stream, delimiter="\t"))
        data[pos].update(
            person=f"test-{role}", decision="propose", reason="distinct",
            active_seconds="100", rework_seconds="20", wait_seconds="86400",
            authorship_url="https://example.org/authors", rights_url="https://example.org/rights",
            meaning_url="https://example.org/evidence",
        )
        data[pos].update(overrides)
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=review.FIELDS, delimiter="\t")
            writer.writeheader()
            writer.writerows(data)

    def report(self):
        return review.summarise(self.directory, "review", self.rows)

    def test_partial_and_complete_reviews_include_non_adopted_work(self):
        self.assertEqual(self.report()["states"], {"pending": 3})
        self.assertIsNone(self.report()["source_weighted_projection"])
        self.assertEqual((self.folder / "trace-first.txt").read_text(), "ORPHA:2\n")
        self.record("author", 0)
        self.assertEqual(self.report()["states"], {"pending": 3})
        self.record("reviewer", 0)
        for role in review.ROLES[:2]:
            self.record(role, 1, decision="duplicate", reason="same_meaning", related_key="DOID:1")
            self.record(role, 2, decision="exclude", reason="obsolete")
        result = self.report()
        self.assertEqual(result["states"], {"propose": 1, "duplicate": 1, "exclude": 1})
        self.assertEqual(result["paired"], 3)
        self.assertEqual(result["disagreements"], 0)
        self.assertAlmostEqual(result["person_hours"], 720 / 3600)
        self.assertEqual(result["source_weighted_projection"]["person_minutes_per_recommendation"], 12)
        self.assertEqual(result["source_weighted_projection"]["person_hours_by_role"],
                         {"author": 0.1, "reviewer": 0.1, "adjudicator": 0})
        self.assertEqual(result["effort_by_role"]["author"]["wait_seconds"], 3 * 86400)
        for private in ("DOID:1", "test-author", "example.org", "Sample"):
            self.assertNotIn(private, json.dumps(result))
        self.assertFalse((self.directory / "terms").exists())

    def test_projection_weights_by_source_and_waits_for_resolution(self):
        population = Counter(big=90, small=10)
        sample = Counter(big=2, small=2)
        results = {"big": Counter(propose=2, author_seconds=80, reviewer_seconds=40),
                   "small": Counter(hold=1, exclude=1, author_seconds=60, reviewer_seconds=120,
                                    adjudicator_seconds=180)}
        estimate = review.projection(population, sample, results)
        self.assertEqual(estimate["recommended_percent"], 90)
        self.assertEqual(estimate["recommended_rows"], 90)
        self.assertEqual(estimate["person_hours"], 2)
        self.assertEqual(estimate["person_hours_by_role"]["adjudicator"], 0.25)
        self.assertIsNone(review.projection(population, Counter(big=2), results))
        for state in ["pending", "needs_adjudication", "reconcile_chain", "reconcile_spelling"]:
            results["big"] = Counter({state: 1, "propose": 1})
            self.assertIsNone(review.projection(population, sample, results))
        results["big"] = Counter(duplicate=2, author_seconds=80, reviewer_seconds=40)
        self.assertIsNone(review.projection(population, sample, results)["person_minutes_per_recommendation"])

    def test_sampling_the_whole_pool_gives_a_verifiable_queue(self):
        sample = triage.sample(self.rows, len(self.rows))
        folder = triage.write_queue(self.directory, "all", date.today(), sample, triage.Index(self.rows))
        self.assertEqual(review.verified(folder, self.rows), self.rows)

    def test_whole_catalogue_must_exist_before_creating_or_verifying_a_queue(self):
        # The last release in the manifest is absent even from this small synthetic pool.
        latest = max(date.fromisoformat(sources.release_date(name)) for name in sources.SOURCES)
        early = latest - timedelta(days=1)
        with self.assertRaisesRegex(ValueError, "predates"):
            triage.write_queue(self.directory, "bad", early, self.rows, triage.Index(self.rows))
        self.assertFalse((self.directory / "bad").exists())
        valid = triage.write_queue(self.directory, "ok", latest, self.rows, triage.Index(self.rows))
        self.assertEqual(review.verified(valid, self.rows), self.rows)
        path = valid / "manifest.json"
        metadata = json.loads(path.read_bytes())
        metadata["retrieved"] = early.isoformat()
        path.write_bytes(triage.manifest_bytes(metadata))
        with self.assertRaisesRegex(ValueError, "predates"):
            review.verified(valid, self.rows)

    def test_trace_is_part_of_every_selection_even_before_preparing_the_forms(self):
        rows = [self.rows[0], sources.Candidate("ORPHA", "0", "Other", False),
                *(sources.Candidate("ORPHA", str(i), f"Sample {i}", True) for i in range(1, 52))]
        folder = triage.write_queue(self.directory, "all", date.today(), rows, triage.Index(rows))
        trace = folder / "trace-first.txt"
        expected = b"".join(f"ORPHA:{i}\n".encode() for i in range(1, 51))
        self.assertEqual(trace.read_bytes(), expected)
        self.assertEqual(review.verified(folder, rows), rows)
        for data in (expected[:-1], expected.replace(b"\n", b"\r\n"), expected.replace(b"50\n", b"51\n"),
                     b"".join(reversed(expected.splitlines(keepends=True)))):
            trace.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "trace"):
                review.verified(folder, rows)
        trace.unlink()
        with self.assertRaisesRegex(ValueError, "regular file"):
            review.verified(folder, rows)
        trace.symlink_to(self.folder / "trace-first.txt")
        with self.assertRaisesRegex(ValueError, "regular file"):
            review.verified(folder, rows)

    def test_replay_binds_the_whole_round_and_detects_mid_run_changes_before_routing(self):
        paths = ("manifest.json", "candidates.jsonl", "trace-first.txt", "author.tsv", "reviewer.tsv", "adjudicator.tsv")
        sums = {name: hashlib.sha256((self.folder / name).read_bytes()).hexdigest() for name in paths}
        digest = hashlib.sha256("".join(f"{k}:{v}\n" for k, v in sums.items()).encode()).hexdigest()
        result = self.report()
        self.assertEqual(result["inputs_sha256"], digest)
        self.assertEqual(review.summarise(self.directory, "review", self.rows, "round", expect=digest), result)
        route = self.folder / "round/routing.jsonl"
        self.assertEqual(json.loads((route.parent / "checksums.json").read_text()),
                         {**sums, "routing.jsonl": releases.digest(route)})
        self.record("author", 0)
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            review.summarise(self.directory, "review", self.rows, "bad", expect=digest)
        original = review.assessments

        def change(*args):
            votes = original(*args)
            self.record("reviewer", 0)
            return votes

        with patch.object(review, "assessments", side_effect=change), self.assertRaisesRegex(ValueError, "changed"):
            review.summarise(self.directory, "review", self.rows, "bad")
        self.assertFalse((self.folder / "bad").exists())

    def test_disagreements_require_a_different_adjudicator(self):
        self.record("author", 0)
        self.record("reviewer", 0, decision="exclude", reason="out_of_scope")
        result = review.summarise(self.directory, "review", self.rows, route="disputed")
        self.assertEqual(result["states"]["needs_adjudication"], 1)
        route = self.folder / "disputed/routing.jsonl"
        self.assertEqual(json.loads(route.read_text().splitlines()[0])["awaiting"], ["adjudicator"])
        self.record("adjudicator", 0, person="test-author")
        with self.assertRaisesRegex(ValueError, "different people"):
            self.report()
        self.record("adjudicator", 0)
        result = self.report()
        self.assertEqual(result["disagreements"], 1)
        self.assertEqual(result["states"]["propose"], 1)
        self.assertEqual(result["effort_by_role"]["adjudicator"]["assessments"], 1)
        self.record("adjudicator", 0, decision="hold", reason="needs_specialist")
        self.assertEqual(self.report()["states"], {"hold": 1, "pending": 2})

    def test_no_adjudication_when_agreed_or_missing_an_assessment(self):
        self.record("adjudicator", 0, decision="exclude", reason="obsolete")
        for role in review.ROLES[:2]:
            self.record(role, 0)
            with self.subTest(last_vote=role), self.assertRaisesRegex(ValueError, "different initial"):
                self.report()

    def test_holds_cannot_be_overridden(self):
        self.record("author", 0)
        self.record("reviewer", 0, decision="hold", reason="rights", rights_url="")
        self.assertEqual(self.report()["states"]["hold"], 1)
        self.record("adjudicator", 0)
        with self.assertRaisesRegex(ValueError, "hold"):
            self.report()

    def test_one_hold_requires_escalation_but_cannot_complete_the_sample(self):
        for role in review.ROLES[:2]:
            self.record(role, 0)
        self.record("reviewer", 1, decision="hold", reason="unsafe")
        self.record("author", 2, decision="hold", reason="rights")
        result = review.summarise(self.directory, "review", self.rows, route="early")
        self.assertEqual(result["states"], {"propose": 1, "hold": 2})
        self.assertEqual(result["paired"], 1)
        self.assertEqual(result["disagreements"], 0)
        self.assertEqual(result["reasons_across_assessments"], {"distinct": 2, "unsafe": 1, "rights": 1})
        self.assertIsNone(result["source_weighted_projection"])
        path = self.folder / "early/routing.jsonl"
        self.assertEqual(list(map(json.loads, path.read_text().splitlines())), [
            {"key": "DOID:1", "state": "propose", "awaiting": []},
            {"key": "ORPHA:2", "state": "hold", "awaiting": ["author"]},
            {"key": "SYMP:3", "state": "hold", "awaiting": ["reviewer"]},
        ])
        self.record("author", 1)
        self.assertIsNone(self.report()["source_weighted_projection"])
        self.record("reviewer", 2, decision="hold", reason="rights")
        result = self.report()
        self.assertEqual(result["states"], {"propose": 1, "hold": 2})
        self.assertEqual(result["paired"], 3)
        self.assertEqual(result["disagreements"], 1)
        self.assertEqual(result["source_weighted_projection"]["recommended_rows"], 1)
        self.assertAlmostEqual(result["source_weighted_projection"]["person_hours"], 720 / 3600)

    def test_missing_evidence_invalid_times_and_false_duplicates(self):
        self.record("author", 0)
        for changes in [
            {"person": "test-author"}, {"person": "Test-Author"}, {"active_seconds": "0"},
            {"rework_seconds": "-1"}, {"wait_seconds": "NaN"}, {"related_key": "ORPHA:2"},
            {"decision": "duplicate", "reason": "same_meaning", "related_key": "DOID:1"},
            {"decision": "duplicate", "reason": "same_meaning", "related_key": "OTHER:1"},
            {"decision": "accept"}, {"authorship_url": ""}, {"rights_url": "https://"},
            {"meaning_url": "https://u:p@example.org"}, {"meaning_url": "file:///not-allowed"},
            {"role": "author"}, {"manifest_sha256": "x"},
        ]:
            with self.subTest(changes=changes):
                path = self.folder / "reviewer.tsv"
                old = path.read_bytes()
                self.record("reviewer", 0, **changes)
                with self.assertRaises(ValueError):
                    self.report()
                path.write_bytes(old)

    def test_same_evidence_urls_as_the_register(self):
        vectors = json.loads((Path(__file__).parent / "conformance/evidence.json").read_text("utf-8"))
        for url in vectors["valid"]:
            review.evidence(url)
        for source in sources.ALL_SOURCES.values():
            review.evidence(source.asset.url)
            review.evidence(source.licence_url)
        for url in vectors["invalid"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                review.evidence(url)

    def test_equal_spellings_do_not_create_two_distinct_proposals(self):
        for role in review.ROLES[:2]:
            for row in (0, 1):
                self.record(role, row)
        result = review.summarise(self.directory, "review", self.rows, route="round-1")
        self.assertEqual(result["states"], {"reconcile_spelling": 2, "pending": 1})
        output = self.folder / "round-1/routing.jsonl"
        routes = list(map(json.loads, output.read_text().splitlines()))
        self.assertEqual(routes[-1]["awaiting"], ["author", "reviewer"])
        self.assertNotIn("Sample", output.read_text())
        with self.assertRaises(FileExistsError):
            review.summarise(self.directory, "review", self.rows, route="round-1")

    def test_reciprocal_duplicates_need_reconciliation(self):
        for role in review.ROLES[:2]:
            for pos, other in [(0, "ORPHA:2"), (1, "DOID:1")]:
                self.record(role, pos, decision="duplicate", reason="same_meaning", related_key=other)
        self.assertEqual(self.report()["states"], {"reconcile_chain": 2, "pending": 1})

    def test_adjudication_cannot_introduce_a_new_duplicate_target(self):
        self.record("author", 0, decision="duplicate", reason="same_meaning", related_key="SYMP:3")
        self.record("reviewer", 0)
        self.record("adjudicator", 0, decision="duplicate", reason="same_meaning", related_key="ORPHA:2")
        with self.assertRaisesRegex(ValueError, "two matching"):
            self.report()
        self.record("adjudicator", 0, decision="duplicate", reason="same_meaning", related_key="SYMP:3")
        self.assertEqual(self.report()["states"], {"duplicate": 1, "pending": 2})

    def test_reject_missing_repeated_and_modified_rows_and_links(self):
        path = self.folder / "author.tsv"
        original = path.read_bytes()
        for data in [original.splitlines(keepends=True)[0], original + original.splitlines(keepends=True)[1],
                     original.replace(b"role", b"other")]:
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                self.report()
        path.unlink()
        path.symlink_to(self.folder / "reviewer.tsv")
        with self.assertRaisesRegex(ValueError, "regular file"):
            self.report()
        with self.assertRaises(ValueError):
            releases.private_folder(self.directory, "../terms", create=False)
        path.unlink()
        path.write_bytes(original)
        queue = self.folder / "candidates.jsonl"
        queue.write_bytes(queue.read_bytes().replace(b"Sample", b"Changed"))
        with self.assertRaisesRegex(ValueError, "stale"):
            self.report()
        info = self.folder / "manifest.json"
        metadata = json.loads(info.read_text())
        metadata["queue_sha256"] = releases.digest(queue)
        info.write_bytes(triage.manifest_bytes(metadata))
        with self.assertRaisesRegex(ValueError, "verified source projection"):
            self.report()

    def test_recreate_the_original_bytes_even_when_json_values_look_equal(self):
        info = self.folder / "manifest.json"
        original = info.read_bytes()
        for contents in (original.replace(b'"schema": 1', b'"schema": true'),
                         original.replace(b'"rows": 3', b'"rows": 2, "rows": 3'),
                         original.replace(b"\n", b"\r\n"), original + b" " * (128 * 1024)):
            info.write_bytes(contents)
            with self.assertRaisesRegex(ValueError, "stale|oversized"):
                review.verified(self.folder, self.rows)
        metadata = json.loads(original)
        queue = self.folder / "candidates.jsonl"
        previous = queue.read_bytes()
        for contents in (previous.replace(b"\n", b"\r\n"), previous[:-1], previous + b"\n"):
            queue.write_bytes(contents)
            metadata["queue_sha256"] = releases.digest(queue)
            info.write_bytes(triage.manifest_bytes(metadata))
            with self.assertRaisesRegex(ValueError, "verified source projection"):
                review.verified(self.folder, self.rows)

    def test_compare_to_namespace_does_not_merge_inactive_or_other_languages(self):
        snapshot = {"concepts": [
            {"identifier": "aaaaaa", "active": False, "descriptions": {"en-GB": ["sample"]}},
            {"identifier": "bbbbbb", "active": True, "descriptions": {"en": ["Other"]}},
            {"identifier": "cccccc", "active": True, "descriptions": {"en-GB": ["word sample"]}},
        ]}
        rows = gaps.screen(self.rows + [sources.Candidate("DOID", "4", "Sample word", True)], snapshot, "en-GB")
        self.assertEqual(rows[0]["possible_matches"], [{"identifier": "aaaaaa", "active": False, "match": "spelling"}])
        self.assertEqual(rows[2]["state"], "check_gap")
        self.assertEqual(rows[3]["possible_matches"][0]["match"], "reordered")
        self.assertNotIn("Sample", json.dumps(rows))


class TranslationTests(unittest.TestCase):
    def test_declared_language_quality_and_missing_records(self):
        self.assertEqual(set(translations.ACTIVE), set(releases.LANGUAGES))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.zip"
            names = [("cs", "Alpha"), ("en", "Beta"), ("cs", " Bad"), ("cs", "A&#160;B")]
            rows = "".join(
                f"<Disorder><OrphaCode>{i}</OrphaCode><Name lang='{lang}'>{value}</Name>"
                "<Totalstatus>Aktivní</Totalstatus><FlagValue>1</FlagValue>"
                "<ClassificationLevel id='36547'/></Disorder>"
                for i, (lang, value) in enumerate(names, 1)
            )
            xml = f"<JDBOR><DisorderList count='4'>{rows}</DisorderList></JDBOR>"
            original = {"1": "ALPHA", "2": "Beta", "3": "Three", "4": "Four", "5": "Five"}
            for src in [xml, xml.replace("'cs'", "'it'"), xml.replace("36547", "0")]:
                with ZipFile(path, "w") as archive:
                    archive.writestr("Orphanet_Nomenclature_Pack_CS/ORPHAnomenclature_cs_2026.xml", src)
                if src != xml:
                    with self.assertRaises(ValueError):
                        translations.screen(path, "cs", original)
                    continue
                rows = translations.screen(path, "cs", original)
                self.assertEqual(rows["1"]["state"], "needs_bilingual_review")
                self.assertTrue(rows["1"]["same_spelling_as_english"])
                self.assertEqual(rows["2"], {"state": "english_fallback"})
                self.assertEqual(rows["3"], {"state": "quarantined_text"})
                self.assertEqual(rows["4"]["description"], "A\u00a0B")
                self.assertEqual(rows["5"], {"state": "absent"})
            with self.assertRaises(ValueError):
                translations.analyse(Path(tmp), "test", date.today() + timedelta(days=1))
