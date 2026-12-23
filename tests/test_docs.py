# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0

import json
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import check_docs


class SpecificationTests(unittest.TestCase):
    def test_decision_codes_have_one_entry_in_the_index(self):
        spec = Path(__file__).resolve().parents[1] / "spec"
        code = r"\bQ-[A-Z]+-[0-9]+\b"
        index = (spec / "queries.md").read_text("utf-8")
        entries = re.findall(rf"^- \*\*({code})\*\* - ", index, re.MULTILINE)
        self.assertTrue(entries)
        self.assertCountEqual(entries, set(entries))
        for page in spec.glob("*.md"):
            with self.subTest(page=page.name):
                unknown = set(re.findall(code, page.read_text("utf-8"))) - set(entries)
                self.assertEqual(unknown, set(), "record this decision in spec/queries.md")


class DocsTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pages = {"index.html": "index.md", "specification/index.html": "specification/README.md"}
        self.archive = next(iter(check_docs.EXCLUDED))
        for name in [*self.pages.values(), self.archive]:
            page = self.root / "docs" / name
            page.parent.mkdir(exist_ok=True, parents=True)
            page.touch()
        self.config = self.root / "mkdocs.yml"
        self.config.write_text(
            f"exclude_docs: |\n  {self.archive}\nnav:\n  - Home: index.md\n"
            "  - Reference:\n    - Specification: specification/README.md\n"
        )

    def test_omissions_stale_exceptions_bad_targets_and_collisions(self):
        self.assertEqual(check_docs.navigation(self.root), self.pages)
        config = self.config.read_text()
        for invalid in (config.replace("specification/", ""), config.replace(self.archive, "unknown.md"),
                        config + "  - Again: index.md\n", config.replace("  - Home: index.md", "")):
            self.config.write_text(invalid)
            with self.assertRaises(ValueError):
                check_docs.navigation(self.root)
        orphan = self.root / "docs/specification/index.md"
        orphan.touch()
        self.config.write_text(config)
        with self.assertRaisesRegex(ValueError, "omitted"):
            check_docs.navigation(self.root)
        self.config.write_text(config + "  - Conflict: specification/index.md\n")
        with self.assertRaisesRegex(ValueError, "render"):
            check_docs.navigation(self.root)
        orphan.unlink()
        self.config.write_text(config)
        (self.root / "docs" / self.archive).unlink()
        with self.assertRaisesRegex(ValueError, "exclusion"):
            check_docs.navigation(self.root)

    def test_real_relative_links_anchors_and_source_links(self):
        site = self.root / "site"
        locations = []
        for target, source in self.pages.items():
            href = target.removesuffix("index.html")
            locations.append(href)
            path = site / target
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(
                f'<link rel="canonical" href="{check_docs.BASE}{href}">'
                f'<a href="{check_docs.REPO}/edit/main/docs/{source}">Edit</a>'
                f'<a href="{check_docs.REPO}/raw/main/docs/{source}">View</a>'
                '<a class="md-nav__link" href="/">Home</a>'
                '<a class="md-nav__link" href="/specification/#current">Spec</a>'
                '<h1 id="current">Page</h1>'
            )
        (site / "sitemap.xml").write_text(
            "<urlset>" + "".join(f"<url><loc>{check_docs.BASE}{loc}</loc></url>" for loc in locations) + "</urlset>"
        )
        (site / "search.json").write_text(json.dumps({"items": [{"location": loc} for loc in locations]}))
        check_docs.built(self.root, self.pages)
        spec = site / "specification/index.html"
        source = spec.read_text()
        for bad in [source.replace("/main/", "/master/"), source.replace('id="current"', 'id="old"'),
                    source + '<a href="../README.md">Missing</a>', source + '<img src="absent.png">',
                    source.replace(check_docs.BASE, "https://example.com/")]:
            spec.write_text(bad)
            with self.assertRaises(ValueError):
                check_docs.built(self.root, self.pages)
        spec.write_text(source)
        (site / "archive.html").touch()
        with self.assertRaisesRegex(ValueError, "output"):
            check_docs.built(self.root, self.pages)
