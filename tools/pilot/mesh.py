# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1: compare English MeSH descriptor editions privately, at ConceptUI and TermUI level."""

import gzip
import re
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

from . import investigations, releases, sources

TAGS = {"ABB", "ABX", "ACR", "ACX", "EPO", "HIST", "LAB", "NAM", "NON", "TRD"}
NLM = re.compile(r"NLM \(((?:19|20)[0-9]{2})\)")
ID = {"DescriptorUI": r"D(?:[0-9]{6}|[0-9]{9})", "ConceptUI": r"M(?:[0-9]{7}|[0-9]{9})",
      "TermUI": r"T(?:[0-9]{6}|[0-9]{9})"}


@dataclass(frozen=True, slots=True)
class Line:
    """The key in an edition is TermUI. A DescriptorUI alone can cover several meanings."""

    descriptor: str
    concept: str
    main: bool
    preferred: bool
    text: str
    lexical: str
    thesauri: tuple[str, ...]

    def wording(self) -> tuple:
        return self.descriptor, self.concept, self.main, self.preferred, self.text

    def exclusion(self, year: int) -> str | None:
        # A dated occurrence in MeSH is a lead only. This field cannot identify an author.
        years = [int(match[1]) for value in self.thesauri if (match := NLM.fullmatch(value))]
        if not years or len(years) != len(self.thesauri):
            return "other_or_undated_thesaurus"
        if max(years) > year:
            return "later_year"
        if self.lexical in {"TRD", "LAB", "HIST"}:
            return "lexical_tag"
        if investigations.HOLD.search(self.text):
            return "hold"
        return None


@dataclass
class Edition:
    year: int
    classes: Counter = field(default_factory=Counter)
    permutations: int = 0
    lines: dict[str, Line] = field(default_factory=dict)
    preferred: dict[str, str] = field(default_factory=dict)
    category_e: set[str] = field(default_factory=set)

    def anchored(self, keys: set[str]) -> set[str]:
        """An alternative also needs its own concept's preferred wording to pass."""
        return {k for k in keys if self.preferred[self.lines[k].concept] in keys}

    def counts(self, keys: set[str]) -> dict:
        names = {self.lines[k].concept for k in keys if self.lines[k].preferred}
        others = {self.lines[k].concept for k in keys if not self.lines[k].preferred}
        return {
            "headings": sum(self.lines[self.preferred[c]].main for c in names),
            "preferred": len(names), "alternatives": len(keys) - len(names),
            "with_alternatives": len(others),
        }

    def screen(self) -> tuple[set[str], dict]:
        reasons = {k: row.exclusion(self.year) for k, row in self.lines.items()}
        passed = {k for k, reason in reasons.items() if reason is None}
        kept = self.anchored(passed)
        return kept, {
            "descriptors_by_class": self.classes, "topical_permutations": self.permutations,
            "topical": self.counts(set(self.lines)),
            "excluded_lines": Counter(reason for reason in reasons.values() if reason),
            "also_lacking_preferred": len(passed - kept), "screened": self.counts(kept),
        }


def one(node: ET.Element, name: str) -> ET.Element:
    items = node.findall(name)
    if len(items) != 1:
        raise ValueError(f"expected one MeSH {name}")
    return items[0]


def plain(node: ET.Element) -> str:
    if len(node) or node.attrib or not node.text:
        raise ValueError("expected a plain MeSH value")
    return node.text


def identifier(node: ET.Element, name: str) -> str:
    value = plain(one(node, name))
    if not re.fullmatch(ID[name], value):
        raise ValueError(f"invalid MeSH {name}")
    return value


def yes(node: ET.Element, name: str) -> bool:
    if node.get(name) not in {"Y", "N"}:
        raise ValueError(f"invalid MeSH {name}")
    return node.get(name) == "Y"


def concept(edition: Edition, node: ET.Element, descriptor: str, heading: str) -> bool:
    code = identifier(node, "ConceptUI")
    main = yes(node, "PreferredConceptYN")
    title = plain(one(one(node, "ConceptName"), "String"))
    if code in edition.preferred or (main and title != heading):
        raise ValueError("repeated MeSH concept or unexpected heading")
    originals, permuted = {}, []
    for item in one(node, "TermList"):
        key = identifier(item, "TermUI")
        preferred = yes(item, "ConceptPreferredTermYN")
        record = yes(item, "RecordPreferredTermYN")
        tag = item.get("LexicalTag")
        if item.tag != "Term" or tag not in TAGS or record != (main and preferred):
            raise ValueError("invalid MeSH term, lexical tag or record preference")
        text = plain(one(item, "String"))
        if yes(item, "IsPermutedTermYN"):
            if preferred or item.find("ThesaurusIDlist") is not None:
                raise ValueError("unexpected MeSH permutation metadata")
            permuted.append((key, tag))
            continue
        if key in edition.lines:
            raise ValueError("repeated MeSH TermUI outside permutations")
        ids = one(item, "ThesaurusIDlist")
        thesauri = tuple(plain(src) for src in ids if src.tag == "ThesaurusID")
        if not thesauri or len(ids) != len(set(thesauri)):
            raise ValueError("unexpected MeSH thesaurus list")
        if preferred:
            if text != title or code in edition.preferred:
                raise ValueError("unexpected MeSH preferred term")
            edition.preferred[code] = key
        originals[key] = tag
        edition.lines[key] = Line(descriptor, code, main, preferred, sources.checked_text(text), tag, thesauri)
    if code not in edition.preferred or any(originals.get(k) != tag for k, tag in permuted):
        raise ValueError("missing MeSH preferred term or unmatched permutation")
    edition.permutations += len(permuted)
    return main


def read(stream: BinaryIO, year: int) -> Edition:
    """Parse the pinned XML offline. Consume the DTD reference without resolving it."""
    declaration = (f'<?xml version="1.0"?>\n<!DOCTYPE DescriptorRecordSet SYSTEM '
                   f'"https://www.nlm.nih.gov/databases/dtd/nlmdescriptorrecordset_{year}0101.dtd">\n')
    if stream.read(len(declaration)) != declaration.encode():
        raise ValueError("unexpected MeSH XML declaration or production year")
    edition = Edition(year)
    seen = set()
    try:
        events = ET.iterparse(stream, events=("start", "end"))
        _, root = next(events)
        if root.tag != "DescriptorRecordSet" or root.attrib != {"LanguageCode": "eng"}:
            raise ValueError("expected English MeSH descriptor XML")
        for event, node in events:
            if event != "end" or node.tag != "DescriptorRecord":
                continue
            code = identifier(node, "DescriptorUI")
            kind = node.get("DescriptorClass")
            if code in seen or kind not in {"1", "2", "3", "4"}:
                raise ValueError("repeated MeSH record or invalid descriptor class")
            seen.add(code)
            edition.classes[kind] += 1
            if kind == "1":
                heading = plain(one(one(node, "DescriptorName"), "String"))
                trees = one(node, "TreeNumberList")
                # Only use the category, never infer relationships from the paths.
                if not len(trees) or any(t.tag != "TreeNumber" or not re.fullmatch(
                        r"[A-Z][0-9]{2}(?:\.[0-9]{1,3})*", plain(t)) for t in trees):
                    raise ValueError("invalid MeSH tree number")
                if any(t.text.startswith("E") for t in trees):
                    edition.category_e.add(code)
                children = one(node, "ConceptList")
                if any(c.tag != "Concept" for c in children) or sum(
                        concept(edition, c, code, heading) for c in children) != 1:
                    raise ValueError("expected one preferred MeSH concept per descriptor")
            node.clear()
        if not edition.lines or len(root) != len(seen) or any(n.tag != "DescriptorRecord" for n in root):
            raise ValueError("expected topical MeSH records at the root")
    except ET.ParseError as exc:
        raise ValueError("unreadable MeSH XML") from exc
    return edition


def differences(first: Edition, second: Edition) -> dict:
    a, b = first.lines, second.lines
    return {
        "concepts_only_in_2022": len(first.preferred.keys() - second.preferred.keys()),
        "concepts_only_in_2022V2": len(second.preferred.keys() - first.preferred.keys()),
        "lines_only_in_2022": len(a.keys() - b.keys()), "lines_only_in_2022V2": len(b.keys() - a.keys()),
        "different_fields_on_common_lines": sum(a[k] != b[k] for k in a.keys() & b.keys()),
    }


def history(paths: dict[releases.Asset, Path]) -> tuple[Edition, dict[str, set[str]], dict]:
    def load(version):
        path = paths[releases.MESH[version]]
        with gzip.open(path) if path.suffix == ".gz" else path.open("rb") as stream:
            return read(stream, int(version[:4]))

    latest = load("2027")
    selected, counts = latest.screen()
    editions = {"2027": counts}
    same_words, same_fields = selected.copy(), selected.copy()
    earlier_external = set()
    variants = {}
    for version in sorted(releases.MESH):
        if version == "2027":
            continue
        old = load(version)
        eligible, info = old.screen()
        editions[version] = info
        common = selected & old.lines.keys()
        words = {k for k in common if latest.lines[k].wording() == old.lines[k].wording()}
        exact = {k for k in words & eligible if latest.lines[k] == old.lines[k]}
        same_words.intersection_update(words)
        same_fields.intersection_update(exact)
        earlier_external.update(k for k in words if old.lines[k].exclusion(old.year) == "other_or_undated_thesaurus")
        info["matching_2027_wording"] = latest.counts(latest.anchored(words))
        info["matching_2027_fields"] = latest.counts(latest.anchored(exact))
        if version == "2022":
            first = old
        if version == "2022V2":
            variants = differences(first, old)
            del first
        del old
    screens = {
        "screened": selected,
        "stable_wording": latest.anchored(same_words),
        "stable_fields": latest.anchored(same_fields),
        "category_e": {k for k in selected if latest.lines[k].descriptor in latest.category_e},
    }
    return latest, screens, {
        "editions": editions, "topical_2022_variants": variants,
        "matching_words_with_earlier_other_or_undated_thesaurus": len(earlier_external),
        "selections": {name: latest.counts(keys) for name, keys in screens.items()},
    }
