# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Project only the checked historical DOID editor serialisations. Never read candidates here."""

import hashlib
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass

from . import investigations as inv, obo_history, source_files

# Commit, exact file digest and number of unresolved Git conflict blocks. Do not choose either side.
QUARANTINE = {
    "39dfdb826331609d2129ef29a9b36ba84dda6a13": ("ccd1a81cdd7e75ff73f77be0991496a66c73de112b0cc7b03a1fc60ba8fd43ad", 4),
    "d7b2d2577cebb454ea491edf9db60406956562e8": ("6476aa59bc27a7c00fa67686b8ef433a7931f3ab4ca75b98ef9884b077cc9773", 6),
    "9297d7fde063c7ecbcbff49cae43a8eefb734b86": ("c285644f6990ee79c5c36eaf81e2c62b7533899ba2fc473f58d11b426665c11d", 6),
    "5d3b8f85309f351d297623adf647ef9321482b78": ("9b33acb765a5780b952df8d5fe08742ca6ba9befae4971e597c877ff4909826d", 2),
}
PREFIXES = obo_history.PREFIXES
NATIVE = inv.OBO + "DOID_"
ONTOLOGY = inv.OBO + "doid.owl"
OIO = "{" + PREFIXES["oboInOwl"] + "}"
DECLARATION = "Declaration(Class("
SUBJECT = "obo:DOID_"
FIELDS = ("oboInOwl:id", "rdfs:label", "owl:deprecated", "oboInOwl:created_by")
STARTS = tuple("AnnotationAssertion(" + field + " " for field in FIELDS)
MARKERS = tuple(field + " " + SUBJECT for field in FIELDS)
LITERAL = re.compile(r'"([^"\\]+)"(@en|\^\^xsd:string|\^\^xsd:boolean)?\)')
ASSERTED = re.compile(r" ?DOID[:_]([0-9]+)")
ALTERNATE = re.compile(r":DOID_([0-9]+)|<http://purl\.obolibrary\.org/obo/(?:DOID:|doid(?:\.owl)?/DOID_)([0-9]+)>")


@dataclass(slots=True)
class Row:
    declaration: int | None = None
    identifier: str | None = None
    id_line: int | None = None
    name: str | None = None
    name_line: int | None = None
    extra_name: int | None = None
    creator: int | None = None
    retired: bool = False
    invalid_type: int | None = None


class Projection:
    def __init__(self):
        self.rows = defaultdict(Row)
        self.flags = defaultdict(set)
        self.issues = Counter()

    def alternate(self, subject: str, line: int) -> None:
        match = ALTERNATE.fullmatch(subject)
        if not match:
            raise ValueError("unsupported DOID subject")
        self.flags[match[1] or match[2]].add(line)

    def finish(self, info: dict) -> source_files.File:
        entries = {}
        for key, row in self.rows.items():
            ambiguous = not row.declaration or not row.identifier or not row.name or bool(row.extra_name)
            mismatch = row.identifier is not None and row.identifier != "DOID:" + key
            if (ambiguous and (mismatch or row.invalid_type)) or (mismatch and row.invalid_type):
                raise ValueError("overlapping DOID editor anomalies")
            if ambiguous:
                points = {p for p in (row.declaration, row.id_line, row.name_line, row.extra_name) if p}
                if not points:
                    raise ValueError("unlocated DOID assertion")
                self.issues["multiple_labels" if row.extra_name else "incomplete"] += 1
                self.flags[key].update(points)
                entries[key] = source_files.Entry(min(points), None, "ambiguous")
            elif mismatch:
                other = ASSERTED.fullmatch(row.identifier)
                if not other:
                    raise ValueError("unsupported DOID identifier syntax")
                self.issues["malformed_identifier" if other[1] == key else "contradictory_identifier"] += 1
                self.flags[key].add(row.id_line)
                self.flags[other[1]].add(row.id_line)
                entries[key] = source_files.Entry(row.id_line, None, "identifier_mismatch")
            elif row.invalid_type:
                self.issues["unexpected_language_tag"] += 1
                self.flags[key].add(row.invalid_type)
                entries[key] = source_files.Entry(row.invalid_type, None, "ambiguous")
            elif row.retired:
                entries[key] = source_files.Entry(row.name_line, None, "inactive")
            else:
                entries[key] = source_files.Entry(row.name_line, row.name, creator_line=row.creator)
        if not entries:
            raise ValueError("no native DOID editor classes")
        info["issues"] = dict(sorted(self.issues.items()))
        return source_files.File(entries, "CC0-1.0", {k: sorted(v) for k, v in self.flags.items()})


def xml(raw: bytes) -> Projection:
    """Locations in RDF/XML count direct children, excluding comments."""
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ValueError("malformed DOID editor XML") from exc
    headers = root.findall(inv.OWL + "Ontology")
    if (root.tag != inv.RDF + "RDF" or len(headers) != 1
            or headers[0].get(inv.RDF + "about") != ONTOLOGY):
        raise ValueError("unexpected DOID ontology")
    notices = headers[0].findall("{*}license")
    if (len(notices) != 1 or notices[0].tag != "{" + PREFIXES["terms"] + "}license"
            or notices[0].attrib != {inv.RDF + "resource": obo_history.CC0} or len(notices[0]) or notices[0].text):
        raise ValueError("unexpected DOID licence")
    result = Projection()
    types = ({}, {inv.RDF + "datatype": PREFIXES["xsd"] + "string"})
    for number, node in enumerate(root, 1):
        subject = node.get(inv.RDF + "about", "")
        if not subject.startswith(NATIVE):
            if "DOID" in subject:
                raise ValueError("unsupported DOID editor URI")
            continue
        key = subject[len(NATIVE):]
        if (node.tag != inv.OWL + "Class" or not key.isascii() or not key.isdigit()
                or key in result.rows):
            raise ValueError("invalid or repeated DOID editor class")
        row = result.rows[key]
        row.declaration = number
        for field, allowed in ((OIO + "id", types), (inv.LABEL, (*types, {inv.LANG: "en"})),
                               (OIO + "created_by", types),
                               (inv.OWL + "deprecated", ({inv.RDF + "datatype": PREFIXES["xsd"] + "boolean"},))):
            values = node.findall(field)
            if not values and field in (OIO + "created_by", inv.OWL + "deprecated"):
                continue
            if (len(values) != 1 or len(values[0]) or values[0].attrib not in allowed
                    or not (value := values[0].text) or not value.strip()):
                raise ValueError("unexpected DOID editor XML assertion")
            if field == OIO + "id":
                row.identifier, row.id_line = value, number
            elif field == inv.LABEL:
                row.name, row.name_line = value, number
            elif field == OIO + "created_by":
                row.creator = number
            elif value == "true":
                row.retired = True
            else:
                raise ValueError("unexpected DOID editor deprecation")
    return result


def assertion(row: Row, field: str, raw: str, number: int) -> None:
    match = LITERAL.fullmatch(raw)
    if not match or not match[1].strip():
        raise ValueError("unsupported DOID editor literal")
    value, kind = match.groups()
    if field == "owl:deprecated":
        if row.retired or value != "true" or kind not in ("^^xsd:boolean", "@en"):
            raise ValueError("unexpected DOID editor deprecation")
        row.retired = True
    elif kind == "^^xsd:boolean":
        raise ValueError("unexpected Boolean DOID editor literal")
    elif field == "oboInOwl:id" and row.identifier is None:
        row.identifier, row.id_line = value, number
    elif field == "rdfs:label" and not row.extra_name:
        if row.name_line:
            row.extra_name = number
        else:
            row.name, row.name_line = value, number
    elif field == "oboInOwl:created_by" and not row.creator and kind != "@en":
        row.creator = number
    else:
        raise ValueError("unexpected or repeated DOID editor assertion")
    if kind == "@en" and field != "rdfs:label":
        if row.invalid_type:
            raise ValueError("multiple unexpected DOID language tags")
        row.invalid_type = number


def functional(text: str) -> Projection:
    headers = {f"Prefix({key}:=": f"Prefix({key}:=<{uri}>)" for key, uri in PREFIXES.items()}
    headers["Ontology("] = f"Ontology(<{ONTOLOGY}>"
    headers["Annotation(terms:license "] = f"Annotation(terms:license <{obo_history.CC0}>)"
    result = Projection()
    seen = set()
    for number, line in enumerate(text.split("\n"), 1):
        if line.startswith(("Prefix(", "Ontology(", "Annotation(terms:license ")):
            for start, expected in headers.items():
                if line.startswith(start):
                    if start in seen or line != expected:
                        raise ValueError("unexpected DOID editor header")
                    seen.add(start)
        elif line.startswith(DECLARATION):
            subject = line[len(DECLARATION):-2]
            if not line.endswith("))"):
                raise ValueError("incomplete DOID editor declaration")
            if subject.startswith(SUBJECT):
                key = subject[len(SUBJECT):]
                if not key.isascii() or not key.isdigit() or result.rows[key].declaration:
                    raise ValueError("invalid or repeated DOID editor declaration")
                result.rows[key].declaration = number
            elif "DOID" in subject:
                result.alternate(subject, number)
                result.issues["non_native_subject"] += 1
        elif line.startswith(STARTS):
            field, subject, raw = line[len("AnnotationAssertion("):].split(" ", 2)
            if subject.startswith(SUBJECT):
                key = subject[len(SUBJECT):]
                if not key.isascii() or not key.isdigit():
                    raise ValueError("invalid DOID assertion subject")
                assertion(result.rows[key], field, raw, number)
            elif field == "oboInOwl:id" and ("DOID" in subject or "DOID" in raw):
                result.alternate(subject, number)
                match = re.fullmatch(r'"DOID:([0-9]+)"\)', raw)
                if not match:
                    raise ValueError("unexpected non-native DOID identifier")
                result.flags[match[1]].add(number)
        elif SUBJECT in line and any(m in line for m in MARKERS):
            raise ValueError("unsupported DOID editor assertion")
    if seen != headers.keys() or not text.rstrip("\n").endswith("\n)"):
        raise ValueError("missing DOID editor header, licence or closing delimiter")
    return result


def read(info: dict, raw: bytes) -> source_files.File | None:
    expected = QUARANTINE.get(info["commit"])
    if expected or b"<<<<<<<" in raw or b">>>>>>>" in raw or b"\n=======\n" in raw:
        blocks = raw.count(b"<<<<<<< ")
        if (not blocks or expected != (info["sha256"], blocks)
                or raw.count(b"\n=======\n") != blocks or raw.count(b"\n>>>>>>> ") != blocks
                or hashlib.sha256(raw).hexdigest() != info["sha256"]):
            raise ValueError("unexpected DOID editor conflict")
        info["conflict_blocks"] = blocks
        return None
    if raw.startswith(b"<?xml "):
        info["syntax"] = "rdf_xml"
        return xml(raw).finish(info)
    info["syntax"] = "functional_owl"
    return functional(raw.decode("utf-8")).finish(info)
