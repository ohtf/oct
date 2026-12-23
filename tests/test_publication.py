# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Offline checks on pilot input handling and the notices that accompany each analysis."""

import hashlib
import json
import re
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.pilot import __main__ as cli, releases

SPEC = Path(__file__).resolve().parents[1] / "spec"


class PackTests(unittest.TestCase):
    def test_all_registered_packs_are_separate_even_in_mixed_groups(self):
        packs = set(releases.ORPHA_SERIES.values()) | set(releases.LANGUAGES.values())
        self.assertEqual(len(packs), 16)
        seen = set()
        with TemporaryDirectory() as tmp, patch("urllib.request.urlopen") as request:
            for group, assets in releases.GROUPS.items():
                with self.subTest(group=group):
                    self.assertEqual({a for a in assets if a.separate}, packs.intersection(assets))
                    if packs.intersection(assets):
                        with patch.object(releases, "workspace", return_value=Path(tmp)):
                            with self.assertRaisesRegex(ValueError, "obtain separately"):
                                cli.fetch(Namespace(group=group, list=False))
                    for asset in packs.intersection(assets):
                        with self.assertRaisesRegex(ValueError, "obtain separately"):
                            asset.fetch(Path(tmp))
                        seen.add(asset)
            self.assertEqual(seen, packs)
            request.assert_not_called()
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_list_is_offline_and_never_emits_pack_addresses(self):
        with patch("sys.argv", ["pilot", "fetch", "mesh", "--list"]), redirect_stdout(StringIO()) as out:
            with patch.object(releases, "workspace") as workspace, patch("urllib.request.urlopen") as request:
                cli.main()
            workspace.assert_not_called()
            request.assert_not_called()
        items = json.loads(out.getvalue())
        self.assertNotIn("https://", out.getvalue())
        self.assertEqual(len(items), 57)
        self.assertEqual(sum(a["separate"] for a in items.values()), 10)
        for a in releases.GROUPS["mesh"]:
            self.assertEqual(items[a.filename], {"size": a.size, "sha256": a.sha256, "separate": a.separate})

    def test_complete_local_check_precedes_network_and_preserves_inputs(self):
        sha = hashlib.sha256(b"a").hexdigest()
        other = releases.Asset("other", "https://example.org", sha, 1)
        first = releases.Asset("first", releases.ORPHA, sha, 1)
        last = releases.Asset("last", releases.ORPHA, sha, 1)
        args = Namespace(group="test", list=False)
        with TemporaryDirectory() as tmp, patch("urllib.request.urlopen") as request:
            root = Path(tmp)
            self.enterContext(patch.dict(releases.GROUPS, {"test": (other, first, last)}))
            self.enterContext(patch.object(releases, "workspace", return_value=root))
            (root / "first").write_bytes(b"a")
            path = root / "last"
            path.symlink_to("first")
            with self.assertRaises(ValueError):
                cli.fetch(args)
            path.unlink()
            for raw in (b"b", b"aa"):
                path.write_bytes(raw)
                with self.assertRaisesRegex(ValueError, "unexpected input"):
                    cli.fetch(args)
                self.assertEqual(path.read_bytes(), raw)
            request.assert_not_called()
            path.write_bytes(b"a")
            request.return_value = BytesIO(b"a")
            request.return_value.geturl = lambda: other.url
            result = cli.fetch(args)
            self.assertEqual(list(result), ["other", "first", "last"])
            self.assertEqual({Path(p).read_bytes() for p in result.values()}, {b"a"})
            self.assertEqual(cli.fetch(args), result)
            request.assert_called_once_with(other.url, timeout=90)


class PublicationTests(unittest.TestCase):
    """Checks on the December 2026 notices. A person still has to review scope and disclosure."""

    def pages(self, names):
        for name in names.split():
            yield name, (SPEC / f"{name}.md").read_text(encoding="utf-8")

    def test_nhsbsa_titles_credits_and_ai_disclosure(self):
        for name, text in self.pages("coverage etos medicines mental-health pilot providers publication review-time settings"):
            with self.subTest(name=name):
                self.assertIn("NHS Business Services Authority Open Data", text)
                self.assertIn("Prescription Cost Analysis (PCA) Monthly Administrative Data", text)
                self.assertIn("NHSBSA Copyright 2021-2026", text)
                self.assertIn("AI-assisted analysis uses NHSBSA data and has not been reviewed or approved by NHSBSA", text)
                self.assertIn("https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/", text)
                if name in {"medicines", "pilot", "publication"}:
                    self.assertIn("BNF SNOMED Mapping", text)
                    self.assertIn("NHSBSA Copyright 2026", text)
                if name != "pilot":
                    self.assertIn("Provisional Secondary Care Medicines Data (SCMD) with indicative price", text)
                    if name != "medicines":
                        self.assertIn("Finalised Secondary Care Medicines Data (SCMD) with indicative price", text)

    def test_nhs_england_and_gps(self):
        gps = {"coverage", "emergency", "mental-health", "namespace-decisions", "settings", "snomed-convergence"}
        for name, text in self.pages("alternatives community coverage emergency etos hospital measurements mental-health "
                                     "mesh namespace-decisions pilot providers publication review-time settings snomed-convergence"):
            with self.subTest(name=name):
                self.assertIn("Contains information from NHS England, licenced under the current version of the", text)
                if name in gps:
                    self.assertIn("Global Patient Set © 2026 International Health Terminology Standards Development Organisation", text)
                    self.assertIn("originally created by the College of American Pathologists", text)
                    self.assertIn("https://creativecommons.org/licenses/by-nd/4.0/", text)
        self.assertIn("Contains public sector information licensed under the [Open Government Licence v3.0]",
                      (SPEC / "centres.md").read_text(encoding="utf-8"))
        audience_page = (SPEC.parent / "docs/informaticians/index.md").read_text(encoding="utf-8")
        self.assertIn("Contains information from NHS England, licenced under the current version of the", audience_page)
        self.assertIn("mi-snomed-code-usage-in-primary-care", audience_page)
        self.assertIn("https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/", audience_page)

    def test_nlm_acknowledgement_and_currency(self):
        for name, text in self.pages("alternatives emergency laboratories measurements mesh namespace-decisions "
                                     "pilot publication review-time"):
            with self.subTest(name=name):
                self.assertIn("Courtesy of the U.S. National Library of Medicine", text)
                self.assertIn("do not reflect the most current or accurate data available from NLM", text)
                if name == "pilot":
                    self.assertIn("NLM is not responsible for the product and does not endorse or recommend", text)
                    self.assertIn("10.1136/amiajnl-2011-000116", text)
                else:
                    self.assertIn("pilot.md#", text)

    def test_credited_web_pages_and_separate_data_licence(self):
        linked = set()
        for page in SPEC.glob("*.md"):
            text = page.read_text(encoding="utf-8")
            for line in text.splitlines():
                for link in re.findall(r"https?://(?:www\.)?(?:orphacode\.org|orphadata\.com|orpha\.net)/[^ )>]*", line):
                    with self.subTest(page=page.name):
                        self.assertIn("© INSERM 1999", line)
                        self.assertTrue(link.endswith("/"))
                        self.assertNotIn("/data/", link)
                        linked.add(page.stem)
            if page.stem in linked:
                self.assertIn("Orphanet ©", text)
                self.assertIn("[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)", text)
                self.assertIn("https://www.orphacode.org/legal-notice/", text)
                self.assertIn("may not accurately reflect Orphanet/Orphadata data", text)
                self.assertIn("Orphanet is not responsible for the quality", text)
        self.assertTrue({"alternatives", "mesh", "pilot", "review-time"} <= linked)
