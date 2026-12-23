# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Narrow projections of pinned OBI and NCI releases for private evidence review."""

import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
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


def literal(node: ET.Element, tag: str) -> str:
    values = node.findall(tag)
    if (len(values) != 1 or len(values[0]) or not values[0].text
            or values[0].get(LANG) not in {None, "en"}):
        raise ValueError("expected exactly one English or untagged literal")
    return values[0].text


def obi_names(path: Path, *, edited: bool = False) -> dict[str, str]:
    """Read native top-level classes. Ignore imports, inferred structure and synonyms."""
    root = ET.parse(path).getroot()
    names = {}
    seen = set()
    for node in root.findall(OWL + "Class"):
        uri = node.get(RDF + "about", "")
        prefix = OBO + "OBI_"
        if not uri.startswith(prefix):
            continue
        code = uri.removeprefix(prefix)
        if not re.fullmatch("[0-9]+", code) or code in seen:
            raise ValueError("invalid or repeated OBI class")
        seen.add(code)
        if node.find(OWL + "deprecated") is not None:
            continue
        if edited:
            editors = node.findall("{" + OBO + "}IAO_0000117")
            if not any((e.text or "").strip() for e in editors) or node.find("{*}source") is not None:
                continue
        names[code] = literal(node, LABEL)
    if not names:
        raise ValueError("no eligible native OBI classes")
    return names


def obi(current: Path, edits: Path, old: Path) -> Iterator[tuple[str, str, bool, str]]:
    published = obi_names(current)
    history = obi_names(old)
    for code, name in obi_names(edits, edited=True).items():
        if published.get(code) == name and not HOLD.search(name):
            yield code, name, history.get(code) == name, "editor-file"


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


def ncit_names(stream: BinaryIO) -> dict[str, tuple[str, str]]:
    """Match explicit preferred-name attestations by subject, independent of XML order."""
    names = {}
    seen = set()
    held = set()
    preferred = {}
    versions = []
    for node in top_level(stream):
        if node.tag == OWL + "Ontology":
            versions.append(node.findtext(OWL + "versionInfo"))
        elif node.tag == OWL + "Class":
            uri = node.get(RDF + "about", "")
            if not uri.startswith(NCIT):
                continue
            code = uri.removeprefix(NCIT)
            if not re.fullmatch("C[0-9]+", code) or code in seen or literal(node, N + "NHC0") != code:
                raise ValueError("invalid or repeated NCI class")
            seen.add(code)
            if node.find(OWL + "deprecated") is not None or any(
                node.find(N + field) is not None for field in ("P310", "P322", "A8", "P375", "P325")
            ):
                continue
            groups = node.findall(N + "P106")
            if len(groups) != 1 or groups[0].text not in GROUPS:
                continue
            name = literal(node, N + "P108")
            if not HOLD.search(name) and any(s.text == name for s in node.findall(N + "P90")):
                names[code] = name, GROUPS[groups[0].text]
        elif node.tag == OWL + "Axiom":
            subject = node.find(OWL + "annotatedSource")
            prop = node.find(OWL + "annotatedProperty")
            if subject is None or prop is None:
                raise ValueError("missing NCI annotation subject or property")
            uri = subject.get(RDF + "resource", "")
            if not uri.startswith(NCIT + "C"):
                continue
            code = uri.removeprefix(NCIT)
            if (any(item.text != "NCI" for field in ("P384", "P378") for item in node.findall(N + field))
                    or node.find(N + "P386") is not None):
                held.add(code)
            if prop.get(RDF + "resource") != NCIT + "P90":
                continue
            if [s.text for s in node.findall(N + "P384")] != ["NCI"]:
                held.add(code)
            elif [s.text for s in node.findall(N + "P383")] == ["PT"]:
                if code in preferred:
                    held.add(code)
                preferred[code] = literal(node, OWL + "annotatedTarget")
    if versions != ["26.11e"]:
        raise ValueError("wrong or missing NCI version")
    return {key: item for key, item in names.items() if key not in held and preferred.get(key) == item[0]}


def ncit(current: Path, old: Path) -> Iterator[tuple[str, str, bool, str]]:
    history = ncit_history(old)
    with ZipFile(current) as archive, archive.open("Thesaurus.owl") as stream:
        names = ncit_names(stream)
    for code, (name, group) in names.items():
        yield code, name, history.get(code) == name, group
