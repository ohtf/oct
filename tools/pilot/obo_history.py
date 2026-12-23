# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Locate evidence for SYMP and DOID candidates without assigning authorship."""

import hashlib
import json
import re
from dataclasses import asdict
from datetime import date
from itertools import pairwise
from pathlib import Path

from . import releases, review, sources, triage


Snapshot = dict[str, sources.OboRecord]
Series = dict[int, Snapshot]
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
PREFIXES = {
    "obo": "http://purl.obolibrary.org/obo/",
    "oboInOwl": "http://www.geneontology.org/formats/oboInOwl#",
    "owl": "http://www.w3.org/2002/07/owl#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "terms": "http://purl.org/dc/terms/",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
}


def editor_lines(path: Path, prefix: str, current: Snapshot) -> dict[str, int]:
    """Check only the simple, line-oriented OWL assertions in these two pinned editor files."""
    subject = f"obo:{prefix}_"
    classes, ids, labels, retired = {}, {}, {}, {}
    patterns = (
        ("Declaration(Class(" + subject, re.compile(r"([0-9]+)\)\)"), classes),
        ("AnnotationAssertion(oboInOwl:id " + subject, re.compile(r'([0-9]+) "' + prefix + r':\1"\)'), ids),
        ("AnnotationAssertion(rdfs:label " + subject, re.compile(r'([0-9]+) "([^"\\]+)"\)'), labels),
        ("AnnotationAssertion(owl:deprecated " + subject, re.compile(r'([0-9]+) "true"\^\^xsd:boolean\)'), retired),
    )
    headers = {f"Prefix({key}:=": f"Prefix({key}:=<{uri}>)" for key, uri in PREFIXES.items()}
    headers["Ontology("] = f"Ontology(<{PREFIXES['obo']}{prefix.lower()}.owl>"
    headers["Annotation(terms:license "] = f"Annotation(terms:license <{CC0}>)"
    seen = set()
    with path.open(encoding="utf-8") as stream:
        for number, raw in enumerate(stream, 1):
            line = raw.rstrip("\n")
            if line.startswith(("Prefix(", "Ontology(", "Annotation(terms:license ")):
                for start, expected in headers.items():
                    if line.startswith(start):
                        if start in seen or line != expected:
                            raise ValueError(f"{path.name}:{number}: unexpected editor header")
                        seen.add(start)
            for start, pattern, locations in patterns:
                if line.startswith(start):
                    match = pattern.fullmatch(line[len(start):])
                    if not match or match[1] in locations:
                        raise ValueError(f"{path.name}:{number}: unexpected or repeated editor assertion")
                    if locations is labels and match[1] in current and current[match[1]].name != match[2]:
                        raise ValueError(f"{path.name}:{number}: editor label differs from release")
                    locations[match[1]] = number
                    break
            else:
                if line.startswith("Declaration(Class(") or (subject in line and any(
                    marker + " " + subject in line for marker in ("owl:deprecated", "rdfs:label", "oboInOwl:id")
                )):
                    raise ValueError(f"{path.name}:{number}: unsupported editor assertion")
    if (seen != headers.keys() or not classes or classes.keys() != ids.keys() or classes.keys() != labels.keys()
            or not retired.keys() <= classes.keys() or classes.keys() - retired.keys() != current.keys()):
        raise ValueError(f"{path.name}: check namespace, licence and full active membership against release")
    return {code: labels[code] for code in current}


def changes(before: Snapshot, after: Snapshot) -> dict:
    return {
        "entered": len(after.keys() - before.keys()),
        "left": len(before.keys() - after.keys()),
        "renamed": sum(before[k].name != after[k].name for k in before.keys() & after.keys()),
    }


def evidence(series: Series, keys: set[str]) -> dict:
    """Credit a creator marker only against the identical active identifier and name."""
    current = series[2026]
    matching = {
        year: {k for k in keys & items.keys() if items[k].name == current[k].name}
        for year, items in series.items()
    }
    markers = {
        year: {k for k in same if series[year][k].creator_line is not None} for year, same in matching.items()
    }
    any_marker = set.union(*markers.values())
    references = {k for k in keys if current[k].has_reference}
    return {
        "current": len(keys),
        "same_name_by_year": {year: len(same) for year, same in matching.items()},
        "same_name_all_snapshots": len(set.intersection(*matching.values())),
        "creator_matching_name_by_year": {year: len(found) for year, found in markers.items()},
        "creator_current": len(markers[2026]),
        "creator_matching_name_any_year": len(any_marker),
        "creator_only_in_history": len(any_marker - markers[2026]),
        "current_with_reference": len(references),
        "creator_matching_name_without_current_reference": len(any_marker - references),
    }


def trace(series: Series, candidate: sources.Candidate, line: int) -> dict:
    years = {}
    for year, items in series.items():
        item = items.get(candidate.source_id)
        years[year] = None if item is None else {
            "name_sha256": hashlib.sha256(item.name.encode()).hexdigest(),
            "matches_current": item.name == candidate.description,
            "name_line": item.name_line, "created_by_line": item.creator_line,
            "creation_date_line": item.date_line, "has_reference": item.has_reference,
        }
    return {"key": candidate.key, "editor_label_line": line, "years": years, "state": "needs_human_review"}


def analyse(directory: Path, queue: str | None, route: str | None, retrieved: date | None) -> dict:
    if ((route is None) != (retrieved is None) or (route is not None and not queue)
            or (retrieved and retrieved > date.today())):
        raise ValueError("saving evidence requires a review name, --route and the additional files' --retrieved date")
    result = {
        "scope": "Locations of source evidence only. No assertion of authorship, meaning, rights or approval.",
        "sources": {},
    }
    rows = []
    if queue is not None:
        folder = releases.private_folder(directory, queue, create=False)
        rows = review.verified(folder, sources.harvest(directory))
        manifest = folder / "manifest.json"
        original = date.fromisoformat(json.loads(manifest.read_text("utf-8"))["retrieved"])
    records = []
    for prefix, edit in releases.OBO_EDIT.items():
        source = sources.SOURCES[prefix]
        assets = releases.OBO_SERIES[prefix]
        series = {year: sources.obo_records(asset.checked(directory), prefix) for year, asset in assets.items()}
        current = series[2026]
        lines = editor_lines(edit.checked(directory), prefix, current)
        info = {
            "attribution": source.attribution, "licence": source.licence, "licence_url": source.licence_url,
            "inputs": {year: asdict(asset) for year, asset in assets.items()},
            "editor": asdict(edit), "active_editor_matches": len(lines),
            "active": {year: len(items) for year, items in series.items()},
            "creator_annotations": {year: sum(r.creator_line is not None for r in items.values())
                                    for year, items in series.items()},
            "changes_from_previous": {b: changes(series[a], series[b]) for a, b in pairwise(sorted(series))},
            "evidence": evidence(series, set(current)),
        }
        result["sources"][prefix] = info
        if queue is not None:
            selected = [c for c in rows if c.source == prefix]
            if any(c.source_id not in current or c.description != current[c.source_id].name for c in selected):
                raise ValueError("review differs from current release")
            info["review_subset"] = evidence(series, {c.source_id for c in selected})
            records.extend(trace(series, c, lines[c.source_id]) for c in selected)
            released = date.fromisoformat(source.release.removeprefix("v"))
            if original < released or (retrieved and retrieved < released):
                raise ValueError("retrieval predates release")
    if queue is not None and not records:
        raise ValueError("no SYMP or DOID rows in this review")
    if route is not None:
        output = releases.private_folder(folder, route, create=True)
        path = output / "history.jsonl"
        triage.write_jsonl(path, iter(records))
        metadata = {
            "schema": 1, **result, "review_manifest_sha256": releases.digest(manifest),
            "history_sha256": releases.digest(path), "rows": len(records),
            "retrieved": {
                **{year: (original if year in (2019, 2026) else retrieved).isoformat()
                   for year in sorted(set().union(*releases.OBO_SERIES.values()))},
                "editor": retrieved.isoformat(),
            },
        }
        (output / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n", "utf-8")
        result["route"] = str(output)
    return result
