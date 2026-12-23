# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Historical file projections for R1. Never use these as candidate readers."""

import hashlib
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from . import investigations as inv, obo_history, source_git, sources

SYMP_NOTICE_ONLY = {
    "e5e719b5d1e3412b231821cbdbe7bdcc6e9915f1",
    "b9bf6e37f7403dbee89e0ea3f9f0c23027e6f0c8",
    "14a5dce66ad8efde25c347f4746876154eebaa76",
}


@dataclass(frozen=True, slots=True)
class Entry:
    position: int
    name: str | None
    state: str = "active"
    creator_line: int | None = None
    editors: tuple[str, ...] = ()


@dataclass
class File:
    entries: dict[str, Entry]
    licence: str
    conflicts: dict[str, list[int]]
    version: str | None = None


def obi(raw: bytes, path: str) -> File:
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ValueError("malformed OBI history file") from exc
    headers = root.findall(inv.OWL + "Ontology")
    uri = "obi.owl" if path == "branches/obi.owl" else "obi/dev/obi-edit.owl"
    if len(headers) != 1 or headers[0].get(inv.RDF + "about") != inv.OBO + uri:
        raise ValueError("unexpected OBI ontology")
    licences = headers[0].findall("{*}license")
    if len(licences) != 1 or len(licences[0]):
        raise ValueError("expected one OBI licence")
    item = licences[0]
    if (item.tag == "{http://purl.org/dc/elements/1.1/}license" and item.text is None
            and item.attrib == {inv.RDF + "resource": "http://creativecommons.org/licenses/by/3.0/"}):
        licence = "CC-BY-3.0"
    elif (item.tag == "{http://purl.org/dc/terms/}license" and not item.attrib
          and item.text == "http://creativecommons.org/licenses/by/4.0/"):
        licence = "CC-BY-4.0"
    else:
        raise ValueError("unexpected OBI licence")
    entries = {}
    for code, position, node in inv.native_obi(root):
        if node.find(inv.OWL + "deprecated") is not None:
            flag = node.find(inv.OWL + "deprecated")
            if (inv.literal(node, inv.OWL + "deprecated") != "true"
                    or flag.attrib != {inv.RDF + "datatype": obo_history.PREFIXES["xsd"] + "boolean"}):
                raise ValueError("unexpected OBI deprecation flag")
            entries[code] = Entry(position, None, "inactive")
        elif node.find(inv.LABEL) is None:
            entries[code] = Entry(position, None, "unlabelled")
        else:
            name = inv.literal(node, inv.LABEL)
            if node.find(inv.LABEL).attrib not in (
                {}, {inv.LANG: "en"}, {inv.RDF + "datatype": obo_history.PREFIXES["xsd"] + "string"},
            ):
                raise ValueError("unexpected OBI label type")
            editors = inv.editor_text(node)
            status = "active" if editors and node.find("{*}source") is None else "outside_screen"
            entries[code] = Entry(position, name, status, editors=editors)
    if not entries:
        raise ValueError("no native OBI classes")
    return File(entries, licence, {})


def editor(text: str, source: str) -> File:
    """Keep both sides of a contradictory identifier assertion visible, without remapping."""
    entries = {}
    conflicts = defaultdict(list)
    for code, row in obo_history.editor_entries(text, source, historical=True).items():
        if row.identifier != code:
            conflicts[code].append(row.id_line)
            conflicts[row.identifier].append(row.id_line)
            entries[code] = Entry(row.id_line, None, "identifier_mismatch")
        elif row.retired:
            entries[code] = Entry(row.name_line, None, "inactive")
        else:
            entries[code] = Entry(row.name_line, row.name, creator_line=row.creator_line)
    return File(entries, "CC0-1.0", dict(conflicts))


def obo(text: str, source: str, path: str, *, repository_notice: bool = False) -> File:
    head = text.partition("[Term]")[0].splitlines()
    identity = "symp"
    pattern = r"releases/(\d{4}-\d{2}-\d{2})(?:/symp\.obo)?"
    if source == "DOID":
        base = path.endswith("/doid-base.obo")
        identity = "doid/doid-base" if base else "doid/doid-non-classified.obo"
        pattern = r"doid/releases/(\d{4}-\d{2}-\d{2})/" + ("doid-base" if base else "doid-non-classified") + r"\.obo"
    versions = [s.removeprefix("data-version: ") for s in head if s.startswith("data-version:")]
    if ([s for s in head if s.startswith("format-version:")] != ["format-version: 1.2"]
            or [s for s in head if s.startswith("ontology:")] != ["ontology: " + identity]
            or len(versions) != 1 or not (version := re.fullmatch(pattern, versions[0]))):
        raise ValueError("check OBO namespace and version")
    date.fromisoformat(version[1])
    notices = [s for s in head if s.startswith("property_value:") and "license" in s]
    accepted = ["property_value: " + field + " " + obo_history.CC0
                for field in ("terms:license", "http://purl.org/dc/terms/license")]
    if len(notices) == 1 and notices[0] in accepted:
        licence = "CC0-1.0"
    elif source == "SYMP" and not notices and repository_notice:
        licence = "CC0-1.0 (repository)"
    else:
        raise ValueError("check OBO licence")
    entries = {code: Entry(line, None, "inactive") if row is None else
               Entry(row.name_line, row.name, creator_line=row.creator_line)
               for code, line, row in sources.obo_entries(text, source, path)}
    # One DOID file used a full URI in place of a native identifier. Locate
    # that line for review, without crediting either its name or its metadata.
    conflicts = defaultdict(list)
    for match in re.finditer(r"(?m)^id: http://purl\.obolibrary\.org/obo/" + source + r":([0-9]+)$", text):
        conflicts[match[1]].append(text.count("\n", 0, match.start()) + 1)
    if not entries or len(entries) + sum(map(len, conflicts.values())) != text.count("\n[Term]\n"):
        raise ValueError("unaccounted OBO stanza")
    return File(entries, licence, dict(conflicts), versions[0])


def read(repo: Path, source: str, info: dict, raw: bytes) -> File:
    if source == "OBI":
        return obi(raw, info["path"])
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if info["path"].endswith(".owl"):
        return editor(text, source)
    notice = False
    if source == "SYMP" and info["commit"] in SYMP_NOTICE_ONLY:
        data = source_git.blob(repo, info["commit"] + ":License")
        digest = hashlib.sha256(data).hexdigest()
        if digest != "b68e8f559aec6bd39d1ae914e85bcfd7a0f0a184edf501b81c789cd66266c7c6":
            raise ValueError("unexpected historical SYMP repository licence")
        info["repository_licence_sha256"] = digest
        notice = True
    return obo(text, source, info["path"], repository_notice=notice)
