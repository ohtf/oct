# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Read selected alternatives in memory for aggregate comparisons only.

Keep the candidate readers and review manifests independent of this experiment.
The first string for each original identifier is always its original description.
"""

import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import BinaryIO
from zipfile import ZipFile

from . import investigations as inv, investigations_history, measurements, obo_history, releases, sources, translations

Rows = dict[str, list[str]]
Paths = dict[releases.Asset, Path]
Pairs = set[tuple[str, str]]


class Names:
    def __init__(self, preferred: dict[str, str]):
        if not preferred:
            raise ValueError("expected source descriptions")
        self.rows = {code: [name] for code, name in preferred.items()}
        self.excluded = Counter()
        self.screens: dict[str, Pairs] = {}

    def add(self, code: str, text: str) -> None:
        try:
            sources.checked_text(text)
        except ValueError:
            self.excluded["quarantined_text"] += 1
            return
        if inv.HOLD.search(text):
            self.excluded["hold"] += 1
            return
        self.rows[code].append(text)

    def pairs(self) -> Pairs:
        return {(code, text) for code, lines in self.rows.items() for text in lines[1:]}

    def counts(self) -> dict:
        counts = {
            "preferred": len(self.rows), "alternatives": sum(len(v) - 1 for v in self.rows.values()),
            "with_alternatives": sum(len(v) > 1 for v in self.rows.values()), "excluded": self.excluded,
        }
        if self.screens:
            counts["evidence"] = {rule: len(pairs) for rule, pairs in self.screens.items()}
        return counts


def orpha(path: Path, lang: str, english: dict[str, str]) -> Names:
    preferred = english if lang == "en" else {
        k: x["description"] for k, x in translations.screen(path, lang, english).items() if "description" in x
    }
    result = Names(preferred)
    seen = set()
    for code, record in sources.orpha_records(path, lang):
        if code not in english:
            continue
        seen.add(code)
        lists = record.findall("SynonymList")
        if len(lists) != 1 or lists[0].attrib != {"count": str(len(lists[0]))}:
            raise ValueError("unexpected Orphanet synonym list or count")
        for item in lists[0]:
            if (item.tag != "Synonym" or len(item) or item.attrib.keys() != {"lang"}
                    or item.get("lang") not in {lang, "en"}):
                raise ValueError("unexpected Orphanet synonym or language")
            if item.get("lang") != lang:
                result.excluded["english_fallback"] += 1
            elif code not in preferred:
                result.excluded["unavailable_preferred"] += 1
            else:
                result.add(code, item.text or "")
    if not preferred.keys() <= seen:
        raise ValueError("missing Orphanet records")
    return result


def obo(path: Path, prefix: str, editor: Path | None = None) -> Names:
    records = sources.obo_records(path, prefix)
    result = Names({k: r.name for k, r in records.items()})
    # Only untyped EXACT assertions with no references, escapes or trailing qualifiers.
    other = re.compile(r'synonym: "[^"\\]+" (EXACT|BROAD|NARROW|RELATED)(?: \S+)? \[[^\]]*\](?: \{.*\})?')
    pairs = Counter()
    seen = set()
    for stanza in re.split(r"(?m)^\[", path.read_text(encoding="utf-8")):
        if not stanza.startswith("Term]\n"):
            continue
        code = re.search(r"^id: " + prefix + r":([0-9]+)$", stanza, re.M)
        if not code or (key := code[1]) not in records:
            continue
        seen.add(key)
        for line in stanza.split("\n"):
            if not line.lstrip().startswith("synonym:"):
                continue
            if match := measurements.PLAIN_EXACT.fullmatch(line):
                pairs[key, match[1]] += 1
                result.add(key, match[1])
            elif match := other.fullmatch(line):
                result.excluded["qualified_exact" if match[1] == "EXACT" else "other_scope"] += 1
            else:
                raise ValueError("unsupported OBO synonym syntax")
    if seen != records.keys():
        raise ValueError("missing native OBO records")
    if editor is not None:
        obo_history.editor_lines(editor, prefix, records)
        pattern = re.compile(r'AnnotationAssertion\(oboInOwl:hasExactSynonym obo:' + prefix + r'_([0-9]+) "([^"\\]+)"\)')
        edited = Counter()
        for line in editor.read_text(encoding="utf-8").split("\n"):
            if line.startswith("AnnotationAssertion(oboInOwl:hasExactSynonym "):
                if not (match := pattern.fullmatch(line)):
                    raise ValueError("unexpected OBO editor synonym")
                if match[1] in records:
                    edited[match[1], match[2]] += 1
        if edited != pairs:
            raise ValueError("plain OBO alternatives differ from editor assertions")
    return result


def maxo_locations(pairs: Pairs, files: dict[str, Path]) -> dict[str, Pairs]:
    """Check the alternative itself. A pattern-generated preferred name can have an editor alternative."""
    start = "AnnotationAssertion(<http://www.geneontology.org/formats/oboInOwl#hasExactSynonym> "
    locations = defaultdict(set)
    pattern = re.compile(re.escape(measurements.SUBJECT) + r'([0-9]+)> "([^"\\]+)"(?:@en)?\)')
    for name, path in files.items():
        for line in path.read_text("utf-8").splitlines():
            if line.startswith(start):
                if not (match := pattern.fullmatch(line[len(start):])):
                    raise ValueError("unexpected MAxO synonym assertion")
                pair = match[1], match[2]
                if pair in pairs:
                    locations[pair].add(name)
    if locations.keys() != pairs:
        raise ValueError("MAxO alternative missing from production files")
    groups = defaultdict(set)
    for pair, origins in locations.items():
        groups["_and_".join(sorted(origins))].add(pair)
    return dict(sorted(groups.items()))


def stable_alternatives(names: Names, prefix: str, earlier: list[Path]) -> Pairs:
    if not earlier:
        raise ValueError("no earlier measurement releases")
    stable = names.pairs()
    for path in earlier:
        previous, _, pairs = measurements.historical_fields(path, prefix)
        stable = {(k, text) for k, text in stable & pairs if names.rows[k][0] == previous[k]}
    return stable


def measure(paths: Paths, prefix: str, series: dict[int, releases.Asset]) -> Names:
    path = paths[series[2026]]
    result = obo(path, prefix)
    records = sources.obo_records(path, prefix)
    if prefix == "MAXO":
        files = {"editor": paths[releases.MAXO_EDIT], **{k: paths[a] for k, a in releases.MAXO_COMPONENTS.items()}}
        marked, editor, _ = measurements.maxo_markers(files["editor"], records)
        measurements.maxo_partition(records, editor, {k: files[k] for k in releases.MAXO_COMPONENTS})
        result.screens.update(maxo_locations(result.pairs(), files))
    else:
        marked = {k for k, r in records.items() if r.creator_line and r.date_line}
    stable = stable_alternatives(result, prefix, [paths[a] for year, a in series.items() if year != 2026])
    eligible = {(k, text) for k, text in stable if k in marked and not inv.HOLD.search(records[k].name)}
    if prefix == "MAXO":
        eligible &= result.screens.get("editor", set())
    result.screens.update({
        "stable": stable,
        "stable_marked_without_hold": eligible,
        "also_without_reference": {(k, text) for k, text in eligible if not records[k].has_reference},
    })
    return result


def obi(current: Path, edited: Path, preferred: dict[str, str]) -> Names:
    result = Names(preferred)

    def alternatives(path: Path, edit: bool) -> Counter:
        items = inv.obi_classes(path, edited=edit)
        pairs = Counter()
        for code, name in preferred.items():
            if code not in items or items[code][0] != name:
                raise ValueError("unexpected OBI selection")
            for value in items[code][2].findall("{" + inv.OBO + "}IAO_0000118"):
                if not inv.plain(value):
                    raise ValueError("expected a plain OBI alternative")
                pairs[code, value.text, value.get(inv.LANG)] += 1
        return pairs

    published = alternatives(current, False)
    if published != alternatives(edited, True):
        raise ValueError("OBI alternatives differ from editor assertions")
    for code, text, _ in published.elements():
        result.add(code, text)
    return result


def annotations(stream: BinaryIO, version: str, preferred: dict[str, str], *, current: bool) -> tuple[dict, set]:
    """Check P90 by subject and literal. A single literal can have several annotations."""
    asserted = set()
    annotated = defaultdict(list)
    outside = set()
    versions = []
    for node in inv.top_level(stream):
        if node.tag == inv.OWL + "Ontology":
            versions.append(inv.literal(node, inv.OWL + "versionInfo"))
        elif node.tag == inv.OWL + "Class":
            uri = node.get(inv.RDF + "about", "")
            if not uri.startswith(inv.NCIT) or (code := uri.removeprefix(inv.NCIT)) not in preferred:
                continue
            for value in node.findall(inv.N + "P90"):
                if value.attrib or not inv.plain(value) or (code, value.text) in asserted:
                    raise ValueError("unexpected or repeated NCI synonym")
                asserted.add((code, value.text))
        elif node.tag == inv.OWL + "Axiom":
            uri, prop = inv.annotation_uris(node)
            if prop != inv.NCIT + "P90":
                continue
            if not uri.startswith(inv.NCIT) or (code := uri.removeprefix(inv.NCIT)) not in preferred:
                continue
            target = inv.OWL + "annotatedTarget"
            pair = code, inv.literal(node, target)
            # The checked P90 literals and targets are untagged in all four editions.
            if node.find(target).attrib:
                raise ValueError("unexpected NCI synonym target attributes")
            if inv.literal(node, inv.N + "P384") != "NCI" or node.find(inv.N + "P386") is not None:
                outside.add(pair)
            kind = inv.N + "P383"
            annotated[pair].append(inv.literal(node, kind) if current or node.find(kind) is not None else None)
    if versions != [version] or asserted != annotated.keys():
        raise ValueError("check NCI edition and synonym annotations")
    if current:
        primary = Counter(pair for pair, kinds in annotated.items() for kind in kinds if kind == "PT")
        if outside or primary != Counter(preferred.items()):
            raise ValueError("unexpected NCI source or preferred synonym")
    return annotated, outside


def ncit(paths: Paths, preferred: dict[str, str]) -> tuple[Names, dict]:
    earlier = set()
    previous = []
    latest = {}
    result = Names(preferred)
    for version, asset in releases.NCIT_SERIES.values():
        with ZipFile(paths[asset]) as archive:
            if archive.namelist() != ["Thesaurus.owl"]:
                raise ValueError("expected one asserted NCI file")
            with archive.open("Thesaurus.owl") as stream:
                items, outside = annotations(stream, version, preferred, current=asset == releases.NCIT)
        if asset == releases.NCIT:
            latest = items
        else:
            earlier.update(outside)
            previous.append(items)
    if not latest or not previous:
        raise ValueError("missing NCI releases")
    held = {key for key, _ in earlier}
    for (code, text), kinds in latest.items():
        for kind in kinds:
            if kind == "PT":
                continue
            if kind != "SY":
                result.excluded["other_type"] += 1
            elif code in held:
                result.excluded["earlier_source_on_class"] += 1
            else:
                result.add(code, text)
    result.screens["stable"] = {
        (key, text) for key, text in result.pairs()
        if all("PT" in edition.get((key, preferred[key]), ()) and "SY" in edition.get((key, text), ())
               for edition in previous)
    }
    return result, {
        "earlier_external_or_subsource_classes": len(held),
        "same_preferred_text": len(earlier.intersection(preferred.items())),
        "same_sy_text": sum("SY" in latest[pair] for pair in earlier.intersection(latest)),
        "current_literals_with_multiple_annotations": sum(len(kinds) > 1 for kinds in latest.values()),
    }


def read(directory: Path, paths: Paths) -> tuple[dict[str, Names], dict[str, Names], dict]:
    original = {prefix: {} for prefix in sources.ALL_SOURCES}
    for pool in sources.POOLS:
        for row in sources.harvest(directory, pool):
            original[row.source][row.source_id] = row.description
    groups = {prefix: obo(paths[sources.SOURCES[prefix].asset], prefix, paths[asset])
              for prefix, asset in releases.OBO_EDIT.items()}
    for prefix, series in releases.MEASUREMENT_SERIES.items():
        groups[prefix] = measure(paths, prefix, series)
    groups["UO"] = obo(paths[releases.UNITS], "UO")
    groups["RXNORM"] = Names(original["RXNORM"])
    groups["ORPHA"] = orpha(paths[releases.ORPHANET], "en", original["ORPHA"])
    others = {lang: orpha(paths[asset], lang, original["ORPHA"]) for lang, asset in releases.LANGUAGES.items()}
    investigations_history.check_obi(paths[releases.OBI], sources.INVESTIGATIONS["OBI"].release)
    investigations_history.check_obi(paths[releases.OBI_EDIT], None)
    groups["OBI"] = obi(paths[releases.OBI], paths[releases.OBI_EDIT], original["OBI"])
    groups["NCIT"], evidence = ncit(paths, original["NCIT"])
    for prefix, names in original.items():
        if {k: lines[0] for k, lines in groups[prefix].rows.items()} != names:
            raise ValueError("preferred descriptions differ from the harvest")
    return groups, others, evidence
