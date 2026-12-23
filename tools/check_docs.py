# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Check OCT's source navigation and rendered site. No network or site dependencies."""

import argparse
import json
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree

BASE = "https://openterminology.org/"
REPO = "https://github.com/ohtf/oct"
EXCLUDED = {
    "developers/claude-conversation-pacharanero-oct.md": "Historical conversation with superseded proposals",
}


def navigation(root: Path) -> dict[str, str]:
    """Read the simple, unquoted nav and literal exclusion list used by this project."""
    lines = (root / "mkdocs.yml").read_text("utf-8").splitlines()
    pages = Counter()
    excluded = set()
    block = ""
    for line in lines:
        item = line.split("#", 1)[0].rstrip()
        if not item:
            continue
        if not item[0].isspace():
            block = item
        elif block == "nav:":
            match = re.fullmatch(r"\s+- [^:]+:(?: ([\w./-]+\.md))?", item)
            if not match:
                raise ValueError(f"unexpected navigation entry: {item}")
            if match[1]:
                pages[match[1]] += 1
        elif block == "exclude_docs: |":
            excluded.add(item.strip())
    actual = {p.relative_to(root / "docs").as_posix() for p in (root / "docs").rglob("*.md")}
    if excluded != EXCLUDED.keys() or not excluded <= actual:
        raise ValueError(f"missing or unjustified exclusion: {sorted((excluded ^ EXCLUDED.keys()) | (excluded - actual))}")
    missing = actual - excluded - pages.keys()
    unknown = pages.keys() - (actual - excluded)
    repeated = [name for name, count in pages.items() if count > 1]
    if missing or unknown or repeated or not pages:
        raise ValueError(f"navigation: omitted {sorted(missing)}, unknown {sorted(unknown)}, repeated {repeated}")
    if "specification/README.md" not in pages:
        raise ValueError("the project specification must be in navigation")
    output = {}
    for name in pages:
        path = Path(name)
        folder = path.parent if path.stem in {"index", "README"} else path.with_suffix("")
        target = (folder / "index.html").as_posix()
        if target in output:
            raise ValueError(f"two pages render at {target}")
        output[target] = name
    return output


class Page(HTMLParser):
    def __init__(self, text: str):
        super().__init__()
        self.ids = set()
        self.links = set()
        self.nav = set()
        self.canonical = []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if identifier := attributes.get("id"):
            self.ids.add(identifier)
        for attr in ("href", "src"):
            if (link := attributes.get(attr)) is None:
                continue
            self.links.add(link)
            if tag == "a" and "md-nav__link" in attributes.get("class", "").split():
                self.nav.add(link)
            if tag == "link" and attributes.get("rel") == "canonical":
                self.canonical.append(link)


def local(base: str, link: str) -> tuple[str, str] | None:
    dest = urlsplit(urljoin(base, link))
    if dest.hostname != urlsplit(BASE).hostname:
        return None
    if dest.scheme != "https":
        raise ValueError(f"expected HTTPS: {link}")
    path = unquote(dest.path).lstrip("/")
    if ".." in Path(path).parts:
        raise ValueError(f"invalid link: {link}")
    return path + ("index.html" if not path or path.endswith("/") else ""), unquote(dest.fragment)


def built(root: Path, expected: dict[str, str]) -> None:
    site = root / "site"
    pages = {}
    for path in site.rglob("*.html"):
        html = path.read_text("utf-8")
        if re.search(r"fonts\.(?:googleapis|gstatic)|github\.com/openterminology/oct", html):
            raise ValueError(f"{path}: obsolete repository or remote font")
        pages[path.relative_to(site).as_posix()] = Page(html)
    if pages.keys() - {"404.html"} != expected.keys():
        raise ValueError(f"unexpected or missing output: {sorted((pages.keys() - {'404.html'}) ^ expected.keys())}")
    nav = {dest[0] for link in pages["index.html"].nav if (dest := local(BASE, link))}
    if nav != expected.keys():
        raise ValueError(f"rendered navigation differs: {sorted(nav ^ expected.keys())}")
    urls = set()
    for name, page in pages.items():
        url = BASE + name.removesuffix("index.html")
        if name in expected:
            urls.add(url)
            if page.canonical != [url]:
                raise ValueError(f"{name}: expected a single canonical link to {url}")
            for action in ("edit", "raw"):
                if f"{REPO}/{action}/main/docs/{expected[name]}" not in page.links:
                    raise ValueError(f"{name}: missing {action} link to main")
        for link in page.links:
            if link.startswith((REPO + "/blob/main/", REPO + "/tree/main/")):
                relative = unquote(urlsplit(link).path.split("/main/", 1)[1])
                if not (root / relative).exists():
                    raise ValueError(f"{name}: missing repository path {relative}")
            if dest := local(url, link):
                path, section = dest
                if not (site / path).is_file() or (section and path in pages and section not in pages[path].ids):
                    raise ValueError(f"{name}: broken local link {link}")
    xml = ElementTree.parse(site / "sitemap.xml")
    locations = [element.text for element in xml.findall(".//{*}loc")]
    if set(locations) != urls or len(locations) != len(urls):
        raise ValueError("sitemap differs from published pages")
    search = json.loads((site / "search.json").read_text("utf-8"))
    if {urljoin(BASE, item["location"].split("#")[0]) for item in search["items"]} != urls:
        raise ValueError("search index differs from published pages")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--built", action="store_true", help="Also inspect a clean site/ build")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        expected = navigation(root)
        if args.built:
            built(root, expected)
    except (OSError, ValueError, ElementTree.ParseError) as exc:
        parser.error(str(exc))
    print(f"Checked {len(expected)} pages and {len(EXCLUDED)} exclusion(s)" + (" including built links" if args.built else ""))


if __name__ == "__main__":
    main()
