# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1/R12: check the dates of actual files without changing the original review scopes."""

import io
import json
import sys
import unittest
from contextlib import contextmanager, redirect_stderr
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import __main__, evidence, forms, investigations_history, releases, review, sources, translations, triage


# The embedded date is part of the original digest. Check it separately from the
# earliest date we accept for the exact release files (spec/pilot.md).
DATES = {
    "SYMP": ("v2026-07-30", "2026-07-30", "2026-07-31"),
    "DOID": ("v2026-11-30", "2026-11-30", "2026-11-30"),
    "ORPHA": ("July 2026", "2026-07-01", "2026-09-11"),
    "RXNORM": ("2026-12-07", "2026-12-07", "2026-12-07"),
    "OBI": ("2026-11-03", "2026-11-03", "2026-11-18"),
    "NCIT": ("26.11e", "2026-11-30", "2026-12-02"),
}


class EvidenceDates(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))

    @contextmanager
    def on_boundary(self, when):
        try:
            yield
        except ValueError as exc:
            self.fail(f"first admissible date {when} was rejected: {exc}")

    def test_retrieval_and_statement_dates_at_both_sides_of_every_boundary(self):
        self.assertEqual(sources.ALL_SOURCES.keys(), DATES.keys())
        archive = self.root / "archive"
        archive.mkdir()
        data = b"Private example supplied by the issuer"
        checksum = evidence.digest(data)
        (archive / checksum).write_bytes(data)
        # No NCI rows in this date-only fixture. Do not open the real files.
        self.enterContext(patch.object(releases.Asset, "checked"))
        self.enterContext(patch.object(investigations_history, "read_ncit", return_value=({"2026-11-30": {}}, {})))
        for name, (edition, nominal, minimum) in DATES.items():
            with self.subTest(name=name):
                self.assertEqual(sources.ALL_SOURCES[name].release, edition)
                before = str(date.fromisoformat(minimum) - timedelta(days=1))
                with self.assertRaisesRegex(ValueError, "predates"):
                    evidence.source_checks(self.root, name, [], before)
                with self.on_boundary(minimum):
                    recorded, _, _ = evidence.source_checks(self.root, name, [], minimum)
                self.assertEqual(recorded, nominal)
                packet = {"source": name, "earliest": nominal, "rows": []}
                row = {"scope_sha256": evidence.digest(evidence.encode(packet)), "issuer": "publisher",
                       "statement_sha256": checksum, "purpose": "both", "url": "https://example.org/record",
                       "applies_to": "field"}
                folder = self.root / name
                folder.mkdir()
                for stamp in (before, minimum):
                    path = folder / "statements.tsv"
                    forms.write(path, evidence.STATEMENT, [row | {"issued": stamp}])
                    args = folder, {name: packet}, evidence.Archive(archive, set())
                    if stamp == before:
                        with self.assertRaisesRegex(ValueError, "statement predates"):
                            evidence.statements(*args)
                    else:
                        with self.on_boundary(minimum):
                            self.assertEqual(evidence.statements(*args)[checksum]["issued"], minimum)
                    path.unlink()

    def test_unsampled_nci_archive_limits_both_queue_and_replay(self):
        rows = [sources.Candidate("OBI", "1", "Example", True)]
        for when in (date(2026, 11, 30), date(2026, 12, 1)):
            with self.assertRaisesRegex(ValueError, "predates"):
                triage.write_queue(self.root, "early", when, rows, triage.Index(rows))
        self.assertFalse((self.root / "early").exists())
        with self.on_boundary("2026-12-02"):
            folder = triage.write_queue(self.root, "test", date(2026, 12, 2), rows, triage.Index(rows))
            self.assertEqual(review.verified(folder, rows), rows)
        manifest = folder / "manifest.json"
        changed = json.loads(manifest.read_bytes()) | {"retrieved": "2026-12-01"}
        manifest.write_bytes(triage.manifest_bytes(changed))
        with self.assertRaisesRegex(ValueError, "predates"):
            review.verified(folder, rows)
        with self.assertRaisesRegex(ValueError, "additional files"):
            investigations_history.analyse(self.root, "test", "history", date(2026, 12, 1))
        self.assertFalse((folder / "history").exists())

    def test_all_language_packs_required_before_writing_a_queue(self):
        with (patch.object(releases.Asset, "checked") as checked,
              patch.object(sources, "orpha_names", return_value={}),
              patch.object(translations, "screen", return_value={})):
            for stamp in (date(2026, 7, 1), date(2026, 9, 10)):
                with self.assertRaisesRegex(ValueError, "retrieved"):
                    translations.analyse(self.root, "early", stamp)
            checked.assert_not_called()
            self.assertFalse((self.root / "early").exists())
            with self.on_boundary("2026-09-11"):
                translations.analyse(self.root, "test", date(2026, 9, 11))
            self.assertEqual(checked.call_count, 9)
            doc = json.loads((self.root / "test/manifest.json").read_bytes())
            self.assertEqual((doc["release"], doc["retrieved"]), ("July 2026", "2026-09-11"))

    def test_utc_dates_and_canonical_cli_input_before_opening_local_files(self):
        rows = [sources.Candidate("SYMP", "1", "Example", True)]
        with patch.object(releases, "datetime") as clock:
            clock.now.return_value = datetime(2026, 12, 7, 23, 59, tzinfo=UTC)
            self.assertEqual(evidence.day("2026-12-07"), date(2026, 12, 7))
            clock.now.assert_called_once_with(UTC)
            with self.assertRaisesRegex(ValueError, "actual date"):
                evidence.day("2026-12-08")
            with self.assertRaisesRegex(ValueError, "actual retrieval date"):
                triage.write_queue(self.root, "bad", date(2026, 12, 8), rows, triage.Index(rows))
            self.assertFalse((self.root / "bad").exists())
        for command in ("candidates", "translations", "orpha-history", "investigations-history"):
            argv = ["pilot", command, "--retrieved", "20261207"]
            with (self.subTest(command=command), patch.object(sys, "argv", argv),
                  patch.object(releases, "workspace") as workspace, redirect_stderr(io.StringIO()) as err,
                  self.assertRaises(SystemExit) as result):
                __main__.main()
            self.assertEqual(result.exception.code, 2)
            self.assertIn("--retrieved", err.getvalue())
            workspace.assert_not_called()
