# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Narrow projections of pinned OBI and NCI releases for private evidence review."""

import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
from zipfile import ZipFile


OWL = "{http://www.w3.org/2002/07/owl#}"
RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
LABEL = "{http://www.w3.org/2000/01/rdf-schema#}label"
LANG = "{http://www.w3.org/XML/1998/namespace}lang"
OBO = "http://purl.obolibrary.org/obo/"
NCIT = "http://ncicb.nci.nih.gov/xml/owl/EVS/Thesaurus.owl#"
N = "{" + NCIT + "}"
GROUPS = {
    "Clinical Attribute": "attribute",
    "Diagnostic Procedure": "diagnostic",
    "Finding": "finding",
    "Laboratory Procedure": "laboratory",
    "Laboratory or Test Result": "result",
    "Sign or Symptom": "symptom",
    "Therapeutic or Preventive Procedure": "treatment",
}
# A precautionary screen, not a list of all works subject to separate rights.
HOLD = re.compile(
    r"AJCC|TNM|CTCAE|FIGO|\b(?:WHO|ICD|SNOMED|LOINC|CPT|DSM|UICC|grade|stage|"
    r"scale|score|questionnaire|assessment|version|v[0-9]+)\b|[©®™]",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class Record:
    """One screened name and its one-based XML element locations. Keep editor text in memory."""
    name: str
    kind: str
    class_element: int
    evidence_element: int
    editors: tuple[str, ...] = ()
    definition_source: bool = False


@dataclass(frozen=True, slots=True)
class Exclusion:
    """Evidence to check for a current key that failed an earlier screen. No excluded text."""
    class_element: int
    matches_current_name: bool
    flags: tuple[str, ...]
    same_text_elements: tuple[int, ...]


def plain(value: ET.Element) -> bool:
    return (not len(value) and bool(value.text) and value.get(LANG) in {None, "en"}
            and RDF + "resource" not in value.attrib)


def literal(node: ET.Element, tag: str) -> str:
    values = node.findall(tag)
    if len(values) != 1 or not plain(values[0]):
        raise ValueError("expected exactly one English or untagged literal")
    return values[0].text


def native_obi(root: ET.Element) -> Iterator[tuple[str, int, ET.Element]]:
    """Read native top-level classes. Ignore imports, inferred structure and synonyms."""
    if root.tag != RDF + "RDF":
        raise ValueError("expected RDF/XML")
    seen = set()
    for number, node in enumerate(root, 1):
        if node.tag != OWL + "Class":
            continue
        uri = node.get(RDF + "about", "")
        prefix = OBO + "OBI_"
        if not uri.startswith(prefix):
            continue
        code = uri.removeprefix(prefix)
        if not re.fullmatch("[0-9]+", code) or code in seen:
            raise ValueError("invalid or repeated OBI class")
        seen.add(code)
        yield code, number, node


def editor_text(node: ET.Element) -> tuple[str, ...]:
    return tuple(sorted(e.text for e in node.findall("{" + OBO + "}IAO_0000117") if plain(e) and e.text.strip()))


def obi_classes(path: Path, *, edited: bool = False) -> dict[str, tuple[str, int, ET.Element]]:
    items = {}
    for code, number, node in native_obi(ET.parse(path).getroot()):
        if node.find(OWL + "deprecated") is not None:
            continue
        if edited and (not editor_text(node) or node.find("{*}source") is not None):
            continue
        items[code] = literal(node, LABEL), number, node
    if not items:
        raise ValueError("no eligible native OBI classes")
    return items


def obi_names(path: Path, *, edited: bool = False) -> dict[str, str]:
    return {k: item[0] for k, item in obi_classes(path, edited=edited).items()}


def obi_records(current: Path, edits: Path) -> dict[str, Record]:
    published = obi_classes(current)
    records = {}
    for code, (name, number, node) in obi_classes(edits, edited=True).items():
        if code not in published or published[code][0] != name or HOLD.search(name):
            continue
        cited = any((e.text or e.get(RDF + "resource") or "").strip()
                    for e in node.findall("{" + OBO + "}IAO_0000119"))
        records[code] = Record(name, "editor-file", published[code][1], number, editor_text(node), cited)
    return records


def obi(current: Path, edits: Path, old: Path) -> Iterator[tuple[str, str, bool, str]]:
    history = obi_names(old)
    for code, item in obi_records(current, edits).items():
        yield code, item.name, history.get(code) == item.name, item.kind


def ncit_history(path: Path) -> dict[str, str]:
    """The first synonym in the December 2019 file is the preferred name or fallback."""
    history = {}
    seen = set()
    with ZipFile(path) as archive, archive.open("Thesaurus.txt") as stream:
        for raw in stream:
            row = raw.decode("utf-8").rstrip("\r\n").split("\t")
            if len(row) != 8 or not re.fullmatch("C[0-9]+", row[0]) or row[0] in seen:
                raise ValueError("unexpected or repeated historical NCI row")
            seen.add(row[0])
            if not row[6]:
                history[row[0]] = row[3].partition("|")[0]
    if not history:
        raise ValueError("missing historical NCI names")
    return history


def top_level(stream: BinaryIO) -> Iterator[ET.Element]:
    """Stream the 756 MB asserted OWL file. Never follow links or evaluate axioms."""
    events = ET.iterparse(stream, events=("start", "end"))
    _, root = next(events)
    if root.tag != RDF + "RDF":
        raise ValueError("expected RDF/XML")
    depth = 0
    for event, node in events:
        if event == "start":
            depth += 1
        elif node is not root:
            depth -= 1
            if depth == 0:
                yield node
                node.clear()
                root.clear()


def annotation_uris(node: ET.Element) -> tuple[str, str]:
    subjects = node.findall(OWL + "annotatedSource")
    props = node.findall(OWL + "annotatedProperty")
    if (len(subjects) != 1 or len(props) != 1 or not subjects[0].get(RDF + "resource")
            or not props[0].get(RDF + "resource")):
        raise ValueError("missing or ambiguous NCI annotation subject or property")
    return subjects[0].attrib[RDF + "resource"], props[0].attrib[RDF + "resource"]


def ncit_screen(stream: BinaryIO, version: str,
                tracked: dict[str, str]) -> tuple[dict[str, Record], dict[str, Exclusion]]:
    """Match explicit preferred-name attestations by subject, independent of XML order."""
    names = {}
    seen = set()
    held = set()
    preferred = {}
    versions = []
    observed = {}
    reasons = defaultdict(set)
    same_text = defaultdict(list)

    def hold(key: str, flag: str) -> None:
        held.add(key)
        if key in tracked:
            reasons[key].add(flag)

    for number, node in enumerate(top_level(stream), 1):
        if node.tag == OWL + "Ontology":
            versions.append(literal(node, OWL + "versionInfo"))
        elif node.tag == OWL + "Class":
            uri = node.get(RDF + "about", "")
            if not uri.startswith(NCIT):
                continue
            code = uri.removeprefix(NCIT)
            if not re.fullmatch("C[0-9]+", code) or code in seen or literal(node, N + "NHC0") != code:
                raise ValueError("invalid or repeated NCI class")
            seen.add(code)
            if code in tracked:
                match = node.find(N + "P108") is not None and literal(node, N + "P108") == tracked[code]
                observed[code] = number, match
            flags = [field for field in ("P310", "P322", "A8", "P375", "P325") if node.find(N + field) is not None]
            if node.find(OWL + "deprecated") is not None:
                flags.append("deprecated")
            groups = node.findall(N + "P106")
            if len(groups) != 1 or not plain(groups[0]) or groups[0].text not in GROUPS:
                flags.append("type")
            if flags:
                for field in flags:
                    hold(code, field)
                continue
            name = literal(node, N + "P108")
            if HOLD.search(name):
                hold(code, "name")
            elif not any(s.text == name and plain(s) for s in node.findall(N + "P90")):
                hold(code, "missing_synonym")
            else:
                names[code] = name, GROUPS[groups[0].text], number
        elif node.tag == OWL + "Axiom":
            uri, prop = annotation_uris(node)
            if not uri.startswith(NCIT + "C"):
                continue
            code = uri.removeprefix(NCIT)
            term_sources = node.findall(N + "P384")
            external = any(not plain(s) or s.text != "NCI" for s in term_sources)
            if external:
                hold(code, "P384")
            if any(not plain(s) or s.text != "NCI" for s in node.findall(N + "P378")):
                hold(code, "P378")
            if node.find(N + "P386") is not None:
                hold(code, "P386")
            if prop != NCIT + "P90":
                continue
            if external:
                if (code in tracked and any(plain(s) and s.text.strip() and s.text != "NCI" for s in term_sources)
                        and literal(node, OWL + "annotatedTarget") == tracked[code]):
                    same_text[code].append(number)
            elif len(term_sources) != 1:
                hold(code, "term_source_count")
            elif [s.text if plain(s) else None for s in node.findall(N + "P383")] == ["PT"]:
                if code in preferred:
                    hold(code, "multiple_preferred")
                preferred[code] = literal(node, OWL + "annotatedTarget"), number
    if versions != [version]:
        raise ValueError("wrong or missing NCI version")
    selected = {}
    for key, (name, kind, location) in names.items():
        if key not in held:
            if key in preferred and preferred[key][0] == name:
                selected[key] = Record(name, kind, location, preferred[key][1])
            else:
                hold(key, "unconfirmed_preferred")
    excluded = {k: Exclusion(*observed[k], tuple(sorted(reasons[k])), tuple(same_text[k]))
                for k in observed.keys() & held}
    return selected, excluded


def ncit_names(stream: BinaryIO) -> dict[str, tuple[str, str]]:
    records, _ = ncit_screen(stream, "26.11e", {})
    return {k: (v.name, v.kind) for k, v in records.items()}


def ncit(current: Path, old: Path) -> Iterator[tuple[str, str, bool, str]]:
    history = ncit_history(old)
    with ZipFile(current) as archive, archive.open("Thesaurus.owl") as stream:
        names = ncit_names(stream)
    for code, (name, group) in names.items():
        yield code, name, history.get(code) == name, group
