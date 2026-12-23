# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1/R12: private source evidence and clinical recommendations remain separate."""

import hashlib
import json
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import evidence as ev, forms, investigations, releases, review, sources, triage


def save(path, fields, rows):
    path.unlink()
    forms.write(path, fields, rows)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.archive = self.root / "archive"
        self.archive.mkdir()
        self.batch = self.root / "inventory"
        self.checks = self.batch / "checks.tsv"
        self.statements = self.batch / "statements.tsv"
        self.rows = [
            sources.Candidate("DOID", "001", "Café", True),
            sources.Candidate("DOID", "002", "Another", False),
            sources.Candidate("RXNORM", "003", "Example", None, "017", "IN"),
        ]
        for catalogue in (sources.SOURCES, sources.ALL_SOURCES):
            self.enterContext(patch.dict(catalogue, {
                k: replace(catalogue[k], release=day)
                for k, day in (("DOID", "v2024-01-01"), ("RXNORM", "2024-01-15"))
            }, clear=catalogue is sources.SOURCES))
        self.harvest = self.enterContext(patch.object(sources, "harvest", return_value=self.rows))
        self.original = triage.write_queue(self.root, "queue", date(2024, 2, 1), self.rows, triage.Index(self.rows))
        review.prepare(self.original, self.rows)
        self.prepared = ev.run(self.root, "prepare", "queue", "inventory", "initial")
        self.blank = forms.read(self.checks, ev.FIXED + ev.RESPONSE)
        self.record = {
            "purpose": "both", "issuer": "provider", "issued": "2024-01-01",
            "scope_sha256": self.blank[0]["scope_sha256"], "applies_to": "field",
            "url": "https://example.org/source", "statement_sha256": self.store(b"source statement"),
        }
        self.response = {
            "person": "independent", "reviewed": "2024-02-01", "decision": "recorded", "reason": "checked",
            "authorship_sha256": self.record["statement_sha256"], "rights_sha256": self.record["statement_sha256"],
            "active_seconds": "50", "rework_seconds": "10", "wait_seconds": "86400",
        }
        self.response["review_sha256"] = self.review_record(self.blank[0] | self.response, [self.record])

    def store(self, data):
        checksum = hashlib.sha256(data).hexdigest()
        (self.archive / checksum).write_bytes(data)
        return checksum

    def check(self, **args):
        return ev.run(self.root, "check", "queue", "inventory", "initial", archive=self.archive, **args)

    def review_record(self, row, citations, *, batch="inventory", notes=b"Private fixture rationale\n"):
        header = ("source", batch, row["key"], row["description_sha256"], row["scope_sha256"], row["person"],
                  row["reviewed"], row["decision"], row["reason"], row["authorship_sha256"], row["rights_sha256"])
        lines = ["\t".join(header)]
        for s in citations:
            lines.append("\t".join((s["purpose"], s["issuer"], s["issued"], s["scope_sha256"], s["applies_to"],
                                    s["url"], s["statement_sha256"])))
        return self.store(("\n".join(lines) + "\n\n").encode() + notes)

    def fill(self, row=0, **changes):
        rows = self.blank.copy()
        rows[row] = {**rows[row], **self.response, **changes}
        if "review_sha256" not in changes:
            statements = {s["statement_sha256"]: s for s in forms.read(self.statements, ev.STATEMENT)}
            keys = dict.fromkeys((rows[row]["authorship_sha256"], rows[row]["rights_sha256"]))
            refs = [statements[k] for k in keys if k in statements]
            rows[row]["review_sha256"] = self.review_record(rows[row], refs)
        save(self.checks, ev.FIXED + ev.RESPONSE, rows)

    def vote(self, role, row=0, **changes):
        path = self.original / f"{role}.tsv"
        rows = forms.read(path, review.FIELDS)
        rows[row].update(person=role, decision="propose", reason="distinct", active_seconds="100",
                         rework_seconds="0", wait_seconds="0", authorship_url=self.record["url"],
                         rights_url=self.record["url"], meaning_url="https://example.org/definition")
        rows[row].update(changes)
        save(path, review.FIELDS, rows)

    def test_exact_private_scopes_no_new_text_and_no_overwrite(self):
        self.assertEqual(self.prepared["by_source"], {"DOID": 2, "RXNORM": 1})
        self.assertEqual(self.prepared["public_domain_question_open"], 1)
        self.assertEqual(self.prepared["individual_statements_required"], 0)
        result = self.check()
        self.assertEqual(result["states"], {"pending": 3})
        self.assertEqual(result["additional_person_hours"], 0)
        self.assertEqual(result["registered_purposes_by_source"]["DOID"],
                         {"both": 0, "authorship_only": 0, "rights_only": 0, "neither": 2})
        for path in self.batch.iterdir():
            self.assertNotIn("Café", path.read_text("utf-8"))
        data = json.loads((self.batch / "rxnorm.json").read_bytes())
        self.assertEqual(data["release"]["language"], "en-US")
        self.assertEqual(data["release"]["field"], "rrf/RXNCONSO.RRF:STR")
        self.assertEqual(data["review_manifest_sha256"], releases.digest(self.original / "manifest.json"))
        self.assertEqual(data["rows"][0]["atom"], "017")
        self.assertEqual(data["rows"][0]["kind"], "IN")
        self.assertEqual(self.blank[0]["description_sha256"], hashlib.sha256("Café".encode()).hexdigest())
        self.assertEqual(self.blank[0]["scope_sha256"], releases.digest(self.batch / "doid.json"))
        with self.assertRaises(FileExistsError):
            ev.run(self.root, "prepare", "queue", "inventory", "initial")
        with self.assertRaises(ValueError):
            ev.run(self.root, "prepare", "queue", "queue", "initial")
        with self.assertRaises(ValueError):
            ev.run(self.root, "prepare", "queue", "other", "initial", archive=self.archive)
        self.assertFalse((self.root / "terms").exists())

    def test_aggregate_votes_timings_separate_and_freeze_covers_clinical_forms(self):
        save(self.statements, ev.STATEMENT, [self.record])
        self.fill()
        self.vote("author")
        self.vote("reviewer", rights_url="https://example.org/other")
        self.vote("author", 1)
        result = self.check()
        self.assertEqual(result["states"], {"recorded": 1, "pending": 2})
        self.assertEqual(result["states_by_source"], {"DOID": {"recorded": 1, "pending": 1}, "RXNORM": {"pending": 1}})
        self.assertEqual(result["statements"], 1)
        self.assertEqual(result["reasons"], {"checked": 1})
        self.assertEqual(result["individual_propose_votes"],
                         {"same_references": 1, "different_references": 1, "without_record": 1})
        self.assertEqual(result["additional_effort"], {"active_seconds": 50, "rework_seconds": 10, "wait_seconds": 86400})
        self.assertEqual(result["additional_person_hours"], 1 / 60)
        self.assertEqual(self.check(expect=result["inputs_sha256"]), result)
        for private in ("DOID:001", "Café", "independent", "example.org", self.response["review_sha256"]):
            self.assertNotIn(private, json.dumps(result, ensure_ascii=False))
        self.vote("reviewer", authorship_url="https://example.org/other")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            self.check(expect=result["inputs_sha256"])
        self.vote("reviewer", authorship_url="https://example.org/other", rights_url=self.record["url"])
        self.assertEqual(self.check()["individual_propose_votes"], result["individual_propose_votes"])
        self.vote("reviewer", person="author")
        with self.assertRaisesRegex(ValueError, "different people"):
            self.check()

    def test_hold_without_statements_still_needs_a_separate_review(self):
        self.fill(decision="hold", reason="exceptions", authorship_sha256="", rights_sha256="")
        self.vote("reviewer")
        result = self.check()
        self.assertEqual(result["states"], {"pending": 2, "hold": 1})
        self.assertEqual(result["individual_propose_votes"], {"without_record": 1})
        self.assertEqual(result["reasons"], {"exceptions": 1})
        with self.assertRaisesRegex(ValueError, "archive"):
            ev.run(self.root, "check", "queue", "inventory", "initial")
        self.fill(decision="hold", reason="rights", authorship_sha256="", rights_sha256="", review_sha256="")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.check()

    def test_no_statement_means_an_empty_citation_block_and_no_positive_evidence(self):
        save(self.statements, ev.STATEMENT, [self.record])
        self.vote("author")
        self.fill(decision="hold", reason="uncertain")
        result = self.check()
        self.assertEqual(result["individual_propose_votes"], {"without_record": 1})
        self.assertEqual(result["states"], {"hold": 1, "pending": 2})
        self.assertEqual(result["registered_purposes_by_source"]["DOID"]["both"], 2)
        hold = dict(decision="hold", reason="third_party", authorship_sha256="", rights_sha256="")
        row = self.blank[0] | self.response | hold
        with self.assertRaisesRegex(ValueError, "exact cited"):
            self.fill(**hold, review_sha256=self.review_record(row, [self.record]))
            self.check()
        for override in ({"person": ""}, {"reason": "checked"}, {"reason": "other"}):
            self.fill(**(hold | override))
            with self.subTest(override=override), self.assertRaisesRegex(ValueError, "alias|hold reason"):
                self.check()

    def test_one_field_statement_may_cover_two_keys_but_signed_records_must_differ(self):
        save(self.statements, ev.STATEMENT, [self.record])
        self.fill()
        rows = forms.read(self.checks, ev.FIXED + ev.RESPONSE)
        rows[1].update(self.response)
        save(self.checks, ev.FIXED + ev.RESPONSE, rows)
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.check()
        rows[1]["review_sha256"] = self.review_record(rows[1], [self.record])
        save(self.checks, ev.FIXED + ev.RESPONSE, rows)
        self.assertEqual(self.check()["states"], {"pending": 1, "recorded": 2})

    def test_listed_keys_are_exact_sorted_distinct_and_in_the_one_frozen_selection(self):
        for value in ("", "keys:", "keys:DOID:001", "DOID:001,DOID:002", "keys:DOID:002,DOID:001",
                      "keys:DOID:001,DOID:001", "keys:DOID:001,DOID:002,DOID:002", "keys:DOID:001, DOID:002",
                      "keys:DOID:001,DOID:002,", "keys:DOID:001,DOID:02", "keys:DOID:001,DOID:999",
                      "keys:doid:001,doid:002", "keys:DOID:001,RXNORM:003", "keys:DOID:001,field",
                      "keys:DOID:001,DOID:002\n"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "source selection"):
                save(self.statements, ev.STATEMENT, [self.record | {"applies_to": value}])
                self.check()

    def test_the_signed_record_identifies_the_exact_list_even_when_the_row_is_still_covered(self):
        listed = self.record | {"applies_to": "keys:DOID:001,DOID:002"}
        save(self.statements, ev.STATEMENT, [listed])
        self.fill()
        result = self.check()
        self.assertEqual(result["states"], {"recorded": 1, "pending": 2})
        self.assertEqual(self.check(expect=result["inputs_sha256"]), result)
        for private in ("keys:", "DOID:001", "DOID:002", "RXNORM:003", self.record["statement_sha256"]):
            self.assertNotIn(private, json.dumps(result))
        for scope in ("field", "DOID:001"):
            save(self.statements, ev.STATEMENT, [listed | {"applies_to": scope}])
            with self.subTest(scope=scope), self.assertRaisesRegex(ValueError, "exact cited"):
                self.check()
            with self.assertRaisesRegex(ValueError, "fingerprint"):
                self.check(expect=result["inputs_sha256"])

    def test_distinct_registered_purposes_are_separate_from_signed_decisions_and_other_sources(self):
        rows = [sources.Candidate("DOID", code, f"Fixture {code}", True)
                for code in ("10", "100", "11", "2", "20")] + self.rows[-1:]
        self.harvest.return_value = rows
        folder = triage.write_queue(self.root, "sample", date(2024, 2, 1), rows, triage.Index(rows))
        review.prepare(folder, rows)
        ev.run(self.root, "prepare", "sample", "evidence", "initial")
        batch = self.root / "evidence"
        statements, checks = batch / "statements.tsv", batch / "checks.tsv"
        blank = forms.read(checks, ev.FIXED + ev.RESPONSE)
        common = self.record | {"scope_sha256": blank[0]["scope_sha256"]}
        a = common | {"purpose": "authorship", "applies_to": "keys:DOID:10,DOID:100,DOID:20"}
        b = common | {"purpose": "rights", "applies_to": "keys:DOID:10,DOID:100,DOID:11",
                      "statement_sha256": self.store(b"Rights statement")}
        overlap = common | {"purpose": "rights", "applies_to": "DOID:10",
                            "statement_sha256": self.store(b"Another statement")}
        separate = self.record | {"scope_sha256": blank[-1]["scope_sha256"], "issued": "2024-01-15",
                                  "statement_sha256": self.store(b"Other source")}

        def check():
            return ev.run(self.root, "check", "sample", "evidence", "initial", archive=self.archive)

        save(statements, ev.STATEMENT, [a, separate])
        self.assertEqual(check()["registered_purposes_by_source"]["DOID"],
                         {"both": 0, "authorship_only": 3, "rights_only": 0, "neither": 2})
        save(statements, ev.STATEMENT, [b, a, overlap, separate])
        counts = {"DOID": {"both": 2, "authorship_only": 1, "rights_only": 1, "neither": 1},
                  "RXNORM": {"both": 1, "authorship_only": 0, "rights_only": 0, "neither": 0}}
        pending = check()
        self.assertEqual(pending["registered_purposes_by_source"], counts)
        self.assertEqual(pending["states"], {"pending": 6})
        filled = []
        for item in blank[:2]:
            row = item | self.response | {"rights_sha256": b["statement_sha256"]}
            row["review_sha256"] = self.review_record(row, [a, b], batch="evidence")
            filled.append(row)
        save(checks, ev.FIXED + ev.RESPONSE, filled + blank[2:])
        result = check()
        self.assertEqual(result["states"], {"recorded": 2, "pending": 4})
        self.assertEqual(result["registered_purposes_by_source"], counts)
        for pos in (2, 3, 4):
            for decision, reason in (("recorded", "checked"), ("hold", "exceptions")):
                row = blank[pos] | self.response | {"rights_sha256": b["statement_sha256"],
                                                    "decision": decision, "reason": reason}
                row["review_sha256"] = self.review_record(row, [a, b], batch="evidence")
                save(checks, ev.FIXED + ev.RESPONSE, blank[:pos] + [row] + blank[pos + 1:])
                with self.subTest(position=pos, decision=decision), self.assertRaisesRegex(ValueError, "does not cover"):
                    check()
        # DOID:2 is a prefix of the listed DOID:20. A hold can cite just this one disputed statement.
        row = blank[3] | self.response | {"decision": "hold", "reason": "exceptions", "rights_sha256": ""}
        row["review_sha256"] = self.review_record(row, [a], batch="evidence")
        save(checks, ev.FIXED + ev.RESPONSE, blank[:3] + [row] + blank[4:])
        with self.assertRaisesRegex(ValueError, "does not cover"):
            check()

    def test_dated_record_binds_the_batch_and_every_column_through_the_statement_digests(self):
        save(self.statements, ev.STATEMENT, [self.record])
        record = self.blank[0] | self.response
        for field, value in (
            ("key", "DOID:002"), ("description_sha256", "0" * 64), ("scope_sha256", "e" * 64),
            ("person", "other"), ("reviewed", "2024-02-02"), ("decision", "hold"), ("reason", "rights"),
            ("authorship_sha256", ""), ("rights_sha256", ""),
        ):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "exact assignment"):
                self.fill(review_sha256=self.review_record(record | {field: value}, [self.record]))
                self.check()
        for checksum in (self.store(b"unrelated\n"), self.review_record(record, [self.record], batch="earlier"),
                         self.review_record(record, [self.record], notes=b" \n"),
                         self.review_record(record, [self.record], notes=b"x" * 65536)):
            self.fill(review_sha256=checksum)
            with self.assertRaisesRegex(ValueError, "exact|oversized"):
                self.check()
        self.fill(decision="hold", reason="uncertain", review_sha256=self.response["review_sha256"])
        with self.assertRaisesRegex(ValueError, "exact assignment"):
            self.check()

    def test_cited_issuer_scope_date_and_url_are_part_of_the_review(self):
        save(self.statements, ev.STATEMENT, [self.record])
        self.fill()
        for change in ({"issuer": "new"}, {"issued": "2024-01-02"}, {"applies_to": "DOID:001"},
                       {"url": "https://example.org/other"}):
            save(self.statements, ev.STATEMENT, [self.record | change])
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "exact cited"):
                self.check()
        # Even a previously valid statement cannot be declared to cover an unrelated hold.
        save(self.statements, ev.STATEMENT, [self.record])
        self.fill(decision="hold", reason="rights", rights_sha256="")
        self.assertEqual(self.check()["states"], {"pending": 2, "hold": 1})
        held = forms.read(self.checks, ev.FIXED + ev.RESPONSE)[0]
        self.fill(decision="hold", reason="rights", rights_sha256="", review_sha256=self.review_record(held, []))
        with self.assertRaisesRegex(ValueError, "exact cited"):
            self.check()

    def test_two_cited_statements_follow_purpose_order_even_if_registered_in_reverse(self):
        a = self.record | {"purpose": "authorship"}
        b = self.record | {"purpose": "rights", "statement_sha256": self.store(b"other rights")}
        save(self.statements, ev.STATEMENT, [b, a])
        self.fill(rights_sha256=b["statement_sha256"])
        self.assertEqual(self.check()["states"], {"pending": 2, "recorded": 1})
        record = forms.read(self.checks, ev.FIXED + ev.RESPONSE)[0]
        for wrong in ([a], [b, a], [a, a], [a, b, b], [a, b | {"purpose": "both"}],
                      [a | {"statement_sha256": "a" * 64}, b]):
            self.fill(rights_sha256=b["statement_sha256"], review_sha256=self.review_record(record, wrong))
            with self.subTest(citations=wrong), self.assertRaisesRegex(ValueError, "exact cited"):
                self.check()
        # Without a boundary an extra citation could be mistaken for the only supporting note.
        header = (self.archive / record["review_sha256"]).read_bytes().split(b"\n\n")[0]
        self.fill(rights_sha256=b["statement_sha256"], review_sha256=self.store(header + b"\nother notes"))
        with self.assertRaisesRegex(ValueError, "exact cited"):
            self.check()

    def test_issuer_clinical_and_evidence_roles_are_separate_throughout_the_batch(self):
        save(self.statements, ev.STATEMENT, [self.record])
        self.fill()
        self.vote("reviewer", row=2, person="independent")
        with self.assertRaisesRegex(ValueError, "separate"):
            self.check()
        self.vote("reviewer", row=2, person="provider")
        with self.assertRaisesRegex(ValueError, "separate"):
            self.check()
        self.vote("reviewer", row=2)
        self.fill(1, person="provider", decision="hold", reason="uncertain", authorship_sha256="", rights_sha256="")
        with self.assertRaisesRegex(ValueError, "separate"):
            self.check()

    def test_separate_purposes_and_misapplied_references(self):
        save(self.statements, ev.STATEMENT, [self.record])
        self.fill(2)
        with self.assertRaisesRegex(ValueError, "wrong purpose or source"):
            self.check()
        a = {**self.record, "purpose": "authorship", "applies_to": "DOID:001"}
        b = {**self.record, "purpose": "rights", "statement_sha256": self.store(b"second statement")}
        save(self.statements, ev.STATEMENT, [a, b])
        self.fill(rights_sha256=b["statement_sha256"])
        self.assertEqual(self.check()["statements"], 2)
        for i, changes in [(0, {}), (1, {"rights_sha256": b["statement_sha256"]}),
                           (2, {"rights_sha256": b["statement_sha256"]}), (0, {"rights_sha256": ""}),
                           (0, {"authorship_sha256": b["statement_sha256"], "rights_sha256": b["statement_sha256"]})]:
            with self.subTest(row=i, changes=changes), self.assertRaises(ValueError):
                self.fill(i, **changes)
                self.check()
        save(self.statements, ev.STATEMENT, [{**self.record, "statement_sha256": self.store(b"replacement")}])
        self.fill()
        with self.assertRaisesRegex(ValueError, "missing statement"):
            self.check()

    def test_dated_issuer_and_independent_roles(self):
        self.vote("author")
        for changes in ({"purpose": "approve"}, {"applies_to": "RXNORM:003"}, {"issued": "2023-12-31"},
                        {"issued": "2024-02-02"}, {"issuer": "independent"}, {"issuer": "name here"},
                        {"scope_sha256": "f" * 64}, {"url": "http://example.org"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                save(self.statements, ev.STATEMENT, [{**self.record, **changes}])
                self.fill()
                self.check()
        save(self.statements, ev.STATEMENT, [self.record])
        for changes in ({"reviewed": "2024-01-31"}, {"reviewed": "20240201"}, {"decision": "approve"},
                        {"reviewed": str(date.max)}, {"active_seconds": "0"},
                        {"person": "author"}, {"reason": "unknown"}, {"review_sha256": self.record["statement_sha256"]}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.fill(**changes)
                self.check()

    def test_empty_linked_missing_and_changed_originals(self):
        save(self.statements, ev.STATEMENT, [self.record])
        self.fill()
        checksum = self.check()["inputs_sha256"]
        linked = self.root / "linked"
        linked.symlink_to(self.archive, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "archive"):
            ev.run(self.root, "check", "queue", "inventory", "initial", archive=linked)
        doc = self.archive / self.response["review_sha256"]
        original = doc.read_bytes()
        doc.write_bytes(b"other bytes")
        with self.assertRaisesRegex(ValueError, "evidence document"):
            self.check(expect=checksum)
        doc.unlink()
        with self.assertRaisesRegex(ValueError, "evidence document"):
            self.check()
        other = self.root / "copy"
        other.write_bytes(original)
        doc.symlink_to(other)
        with self.assertRaisesRegex(ValueError, "evidence document"):
            self.check()
        for content in (b"", b"Caf\xc3\xa9", (self.batch / "doid.json").read_bytes()):
            self.fill(review_sha256=self.store(content))
            with self.assertRaises(ValueError):
                self.check()
        self.fill(review_sha256=releases.DOID.sha256)
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.check()

    def test_changed_sample_packet_columns_or_reordered_rows_stop_inventory(self):
        for path in (self.original / "manifest.json", self.original / "candidates.jsonl",
                     self.original / "trace-first.txt", self.batch / "doid.json"):
            old = path.read_bytes()
            path.write_bytes(old + b" ")
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.check()
            path.write_bytes(old)
        for rows in (self.blank[:-1], self.blank[::-1], [{**self.blank[0], "description_sha256": "0" * 64},
                                                         *self.blank[1:]]):
            save(self.checks, ev.FIXED + ev.RESPONSE, rows)
            with self.assertRaisesRegex(ValueError, "rows|assignment"):
                self.check()
        with self.assertRaisesRegex(ValueError, "bounded"):
            with patch.object(review, "verified", return_value=self.rows * 334):
                self.check()

    def test_trace_cannot_change_during_an_inventory_check(self):
        fingerprint = self.check()["inputs_sha256"]
        trace = self.original / "trace-first.txt"
        for name in ("scopes", "statements"):
            get = getattr(ev, name)

            def change(*args):
                data = get(*args)
                trace.write_bytes(b"unexpected\n")
                return data

            with patch.object(ev, name, side_effect=change), self.assertRaisesRegex(ValueError, "trace"):
                if name == "scopes":
                    ev.run(self.root, "prepare", "queue", "bad", "initial")
                else:
                    self.check(expect=fingerprint)
            self.assertFalse((self.root / "bad").exists())
            trace.write_bytes(b"")

    def test_recheck_evidence_after_processing_responses(self):
        save(self.statements, ev.STATEMENT, [self.record])
        self.fill()
        read = ev.check_row

        for path in (self.archive / self.record["statement_sha256"], self.archive / self.response["review_sha256"],
                     self.original / "author.tsv", self.checks, self.statements):
            original = path.read_bytes()

            def change(*args):
                value = read(*args)
                path.write_bytes(b"changed")
                return value

            with (self.subTest(path=path), patch.object(ev, "check_row", side_effect=change),
                  self.assertRaisesRegex(ValueError, "changed")):
                self.check()
            path.write_bytes(original)

    def test_a_change_before_the_combined_fingerprint_cannot_replace_a_verified_input(self):
        freeze = forms.Frozen
        for path in (self.original / "manifest.json", self.original / "reviewer.tsv", self.batch / "doid.json"):
            old = path.read_bytes()

            def change(root, paths, *args):
                if self.checks in paths:
                    path.write_bytes(old + b"\n")
                return freeze(root, paths, *args)

            with (self.subTest(path=path), patch.object(forms, "Frozen", side_effect=change),
                  self.assertRaisesRegex(ValueError, "changed during")):
                self.check()
            path.write_bytes(old)

    def test_earlier_exact_external_annotation_requires_individual_evidence(self):
        path = self.root / "current"
        path.write_bytes(b"test release")
        asset = releases.Asset(path.name, "https://example.org/current", releases.digest(path), path.stat().st_size)
        new = replace(sources.ALL_SOURCES["NCIT"], release="x", asset=asset)
        self.enterContext(patch.dict(sources.ALL_SOURCES, NCIT=new))
        self.enterContext(patch.dict(sources.INVESTIGATIONS, NCIT=new, clear=True))
        self.enterContext(patch.dict(releases.NCIT_SERIES, {"2024-01-01": ("x", asset)}, clear=True))
        now = {"C01": investigations.Record("First", "finding", 5, 8),
               "C02": investigations.Record("Second", "finding", 11, 13)}
        prior = {"C01": investigations.Exclusion(3, False, ("P384",), (7, 9)),
                 "C02": investigations.Exclusion(5, True, ("P384",), ())}
        read = self.enterContext(patch.object(ev.investigations_history, "read_ncit",
                                              return_value=({"2024-01-01": now}, {"2022-01-01": prior})))
        rows = [sources.Candidate("NCIT", k, item.name, True, kind=item.kind) for k, item in now.items()]
        self.harvest.return_value = rows
        original = triage.write_queue(self.root, "more", date(2024, 2, 1), rows, triage.Index(rows))
        review.prepare(original, rows)

        def run(action):
            return ev.run(self.root, action, "more", "extra", "investigations",
                          archive=self.archive if action == "check" else None)

        self.assertEqual(run("prepare")["individual_statements_required"], 1)
        read.assert_called_with({asset: path}, {"C01": "First", "C02": "Second"})
        folder = self.root / "extra"
        data = json.loads((folder / "ncit.json").read_bytes())
        self.assertEqual(data["rows"][0]["earlier_external_wording_annotations"], {"2022-01-01": [7, 9]})
        checks = forms.read(folder / "checks.tsv", ev.FIXED + ev.RESPONSE)
        first = {**self.record, "scope_sha256": checks[0]["scope_sha256"]}
        second = {**first, "statement_sha256": self.store(b"field record")}
        checks[0].update(self.response)
        checks[1].update(self.response)
        checks[1].update(authorship_sha256=second["statement_sha256"], rights_sha256=second["statement_sha256"])
        specific = first | {"applies_to": "NCIT:C01"}
        checks[1]["review_sha256"] = self.review_record(checks[1], [second], batch="extra")
        for scope in ("field", "keys:NCIT:C01,NCIT:C02"):
            grouped = first | {"applies_to": scope}
            save(folder / "statements.tsv", ev.STATEMENT, [grouped, second])
            checks[0]["review_sha256"] = self.review_record(checks[0], [grouped], batch="extra")
            save(folder / "checks.tsv", ev.FIXED + ev.RESPONSE, checks)
            with self.subTest(scope=scope), self.assertRaisesRegex(ValueError, "individual"):
                run("check")
            empty = {key: value if key in ev.FIXED else "" for key, value in checks[0].items()}
            save(folder / "checks.tsv", ev.FIXED + ev.RESPONSE, [empty, checks[1]])
            self.assertEqual(run("check")["registered_purposes_by_source"]["NCIT"],
                             {"both": 1, "authorship_only": 0, "rights_only": 0, "neither": 1})
        checks[0]["review_sha256"] = self.review_record(checks[0], [specific], batch="extra")
        save(folder / "checks.tsv", ev.FIXED + ev.RESPONSE, checks)
        save(folder / "statements.tsv", ev.STATEMENT, [specific, second])
        result = run("check")
        self.assertEqual(result["states"], {"recorded": 2})
        self.assertEqual(result["registered_purposes_by_source"]["NCIT"]["both"], 2)
        now["C01"] = replace(now["C01"], name="Different")
        with self.assertRaisesRegex(ValueError, "current release"):
            run("check")
