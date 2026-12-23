# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Compare measurement and procedure wording without expanding either review pool.

Only aggregate counts leave these comparisons. A marker refers to a class,
not necessarily to the person who wrote its current name.
"""

import gzip
import re
from collections import Counter
from pathlib import Path

from . import emergency_wording, investigations, laboratories, releases, sources, triage, usage, wording

SUBJECT = "<http://purl.obolibrary.org/obo/MAXO_"
PLAIN_EXACT = re.compile(r'^synonym: "([^"\\]+)" EXACT \[\]$', re.M)


def historical_fields(path: Path, prefix: str) -> tuple[dict[str, str], dict, set[tuple[str, str]]]:
    """Quarantine ambiguous historical names. Never trim or choose one of several."""
    raw = path.read_bytes()
    text = (gzip.decompress(raw) if path.suffix == ".gz" else raw).decode("utf-8").replace("\r\n", "\n")
    records = {}
    alternatives = set()
    seen = set()
    multiple = whitespace = 0
    for stanza in re.split(r"(?m)^\[", text):
        if not stanza.startswith("Term]\n"):
            continue
        if re.search(r"^(?=[ \t]*(?:id|name|is_obsolete)\b)(?!\w+: )", stanza, re.M):
            raise ValueError(f"{path.name}: malformed historical field")
        identifiers = re.findall(r"^id: (.*)$", stanza, re.M)
        if len(identifiers) != 1 or not re.fullmatch(prefix + r":[0-9]+", identifiers[0]):
            raise ValueError(f"{path.name}: expected a single native identifier")
        key = identifiers[0].split(":")[1]
        if key in seen:
            raise ValueError(f"{path.name}: repeated identifier")
        seen.add(key)
        status = re.findall(r"^is_obsolete: (.*)$", stanza, re.M)
        if status == ["true"]:
            continue
        if status not in ([], ["false"]):
            raise ValueError(f"{path.name}: unexpected status")
        names = re.findall(r"^name: (.*)$", stanza, re.M)
        if not names or any(not n.strip() or any(c in n for c in "\\!{}") for n in names):
            raise ValueError(f"{path.name}: missing or unsupported name")
        if len(names) > 1:
            multiple += 1
        elif names[0] != names[0].strip():
            whitespace += 1
        else:
            records[key] = sources.checked_text(names[0])
            alternatives.update((key, text) for text in PLAIN_EXACT.findall(stanza))
    if not records:
        raise ValueError(f"{path.name}: no comparable names")
    counts = {"active": len(records) + multiple + whitespace,
              "multiple_names_excluded": multiple, "edge_space_excluded": whitespace}
    return records, counts, alternatives


def historical(path: Path, prefix: str) -> tuple[dict[str, str], dict]:
    names, counts, _ = historical_fields(path, prefix)
    return names, counts


def maxo_labels(text: str) -> dict[str, str]:
    lines = text.splitlines()
    if [line for line in lines if line.startswith("Prefix(rdfs:=")] != [
        "Prefix(rdfs:=<http://www.w3.org/2000/01/rdf-schema#>)"
    ]:
        raise ValueError("check MAxO label prefix")
    labels = {}
    start = "AnnotationAssertion(rdfs:label " + SUBJECT
    for line in lines:
        if line.startswith(start):
            match = re.fullmatch(r'([0-9]+)> "([^"\\]+)"(?:@en)?\)', line[len(start):])
            if not match or match[1] in labels:
                raise ValueError("unexpected MAxO label")
            labels[match[1]] = sources.checked_text(match[2])
    if not labels:
        raise ValueError("no MAxO labels")
    return labels


def maxo_markers(path: Path, current: dict[str, sources.OboRecord]) -> tuple[set[str], set[str], dict]:
    """Check only the line-oriented subset used in the pinned MAxO editor file."""
    text = path.read_text("utf-8")
    required = (
        "Prefix(dce:=<http://purl.org/dc/elements/1.1/>)",
        "Prefix(dcterms:=<http://purl.org/dc/terms/>)",
        "Prefix(owl:=<http://www.w3.org/2002/07/owl#>)",
        "Prefix(xsd:=<http://www.w3.org/2001/XMLSchema#>)",
        "Ontology(<http://purl.obolibrary.org/obo/maxo.owl>",
        "Annotation(dcterms:license <https://creativecommons.org/licenses/by/4.0/>)",
    )
    headers = [line for line in text.splitlines() if line.startswith((
        "Prefix(dce:=", "Prefix(dcterms:=", "Prefix(owl:=", "Prefix(xsd:=",
        "Ontology(", "Annotation(dcterms:license ",
    ))]
    if sorted(headers) != sorted(required):
        raise ValueError("check MAxO editor headers")
    iri = r"https?://orcid\.org/(?:[0-9]{4}-){3}[0-9]{3}[0-9X]"
    classes, creators, retired = set(), set(), set()
    labels = maxo_labels(text)
    for line in text.splitlines():
        if SUBJECT not in line:
            continue
        start, _, tail = line.partition(SUBJECT)
        if start == "Declaration(Class(":
            match = re.fullmatch(r"([0-9]+)>\)\)", tail)
            if not match or match[1] in classes:
                raise ValueError("unexpected MAxO declaration")
            classes.add(match[1])
        elif start in ("AnnotationAssertion(dcterms:creator ", "AnnotationAssertion(dce:creator ",
                       "AnnotationAssertion(<http://www.geneontology.org/formats/oboInOwl#created_by> "):
            match = re.fullmatch(rf'([0-9]+)> (?:<{iri}>|"{iri}")\)', tail)
            if not match:
                raise ValueError("unexpected MAxO creator")
            creators.add(match[1])
        elif start == "AnnotationAssertion(owl:deprecated ":
            match = re.fullmatch(r'([0-9]+)> "true"\^\^xsd:boolean\)', tail)
            if not match or match[1] in retired:
                raise ValueError("unexpected MAxO deprecation")
            retired.add(match[1])
    shared = labels.keys() & current.keys()
    if (not shared or retired & current.keys() or not retired <= classes
            or any(labels[key] != current[key].name for key in shared)):
        raise ValueError("MAxO editor and release disagree")
    return shared & classes & creators, shared, {
        "editor_labels": len(labels), "matching_active_labels": len(shared),
        "matching_declared": len(shared & classes),
    }


def maxo_partition(current: dict[str, sources.OboRecord], editor: set[str],
                   components: dict[str, Path]) -> dict[str, set[str]]:
    """Every current label must agree with exactly one of the three production files."""
    groups = {"editor": editor}
    seen = editor.copy()
    for name, path in components.items():
        labels = maxo_labels(path.read_text("utf-8"))
        if (labels.keys() & seen or not labels.keys() <= current.keys()
                or any(current[k].name != text for k, text in labels.items())):
            raise ValueError("MAxO component overlap or disagreement")
        groups[name] = set(labels)
        seen.update(labels)
    if seen != current.keys():
        raise ValueError("unaccounted MAxO labels")
    return {name: {"MAXO:" + k for k in keys} for name, keys in groups.items()}


def evidence(prefix: str, current: dict[str, sources.OboRecord], markers: set[str],
             history: dict[int, Path]) -> tuple[dict, dict[str, set[str]]]:
    """Build sets of source keys before reading any clinical comparator."""
    stable = set(current)
    earlier = {}
    for year, path in history.items():
        old, counts = historical(path, prefix)
        same = {key for key, record in current.items() if record.name == old.get(key)}
        earlier[year] = {**counts, "same_identifier_and_name": len(same)}
        stable &= same
    flagged = {k for k, r in current.items() if investigations.HOLD.search(r.name)}
    referenced = {k for k, r in current.items() if r.has_reference}
    screened = markers - flagged
    groups = {
        "marked": markers, "marked_without_hold": screened, "stable": stable,
        "stable_marked_without_hold": stable & screened,
        "also_without_reference": (stable & screened) - referenced,
    }
    return {
        "earlier": earlier, "current": len(current), "hold": len(flagged), "reference": len(referenced),
        **{rule: len(keys) for rule, keys in groups.items()},
    }, {rule: {prefix + ":" + k for k in keys} for rule, keys in groups.items()}


def comparison_sets(paths: dict[releases.Asset, Path]) -> tuple[dict, dict, dict]:
    current, checks, profiles = {}, {}, {}
    for prefix, series in releases.MEASUREMENT_SERIES.items():
        rows = sources.obo_records(paths[series[2026]], prefix)
        if prefix == "MAXO":
            marked, shared, extra = maxo_markers(paths[releases.MAXO_EDIT], rows)
            parts = maxo_partition(rows, shared, {k: paths[a] for k, a in releases.MAXO_COMPONENTS.items()})
            extra["label_files"] = {name: len(keys) for name, keys in parts.items()}
        else:
            marked = {k for k, r in rows.items() if r.creator_line and r.date_line}
            extra = {}
        earlier = {year: paths[asset] for year, asset in series.items() if year != 2026}
        profiles[prefix], checks[prefix] = evidence(prefix, rows, marked, earlier)
        if prefix == "MAXO":
            checks[prefix].update(parts)
        profiles[prefix].update(extra)
        current[prefix] = [sources.Candidate(prefix, k, r.name, None) for k, r in rows.items()]
    current["three"] = [row for group in current.values() for row in group]
    checks["three"] = {rule: set.union(*(groups[rule] for groups in checks.values())) for rule in checks["CMO"]}
    # A separate control. Unit names never count towards the three additional sources.
    units = sources.obo_names(paths[releases.UNITS], "UO")
    current["UO"] = [sources.Candidate("UO", k, name, None) for k, name in units.items()]
    return current, checks, profiles


def gp(path: Path, comparisons: dict[str, list[sources.Candidate]], checks: dict[str, dict[str, set[str]]],
       *, detailed: bool, cut: int = 20_000, previous_top: set[str] | None = None) -> dict:
    """Measure ambiguity in whole files, including other groups and inactive identifiers."""
    rows, body, key = [], {}, {}
    for row, _, text in usage.records(path):
        rows.append(row)
        body[row.identifier] = text
        key[row.identifier] = triage.spelling(text)
    counts = Counter(key.values())
    rows.sort(key=lambda r: (-r.estimate, r.identifier))
    if not 0 < cut <= len(rows):
        raise ValueError("rank cut outside comparison")
    groups = usage.scopes(rows, cut)
    if previous_top is not None:
        retained = [r for r in rows if r.identifier in previous_top]
        if len(previous_top) != cut or not retained:
            raise ValueError("expected a complete earlier ranking cut with later observations")
        groups[f"previous_top_{cut}_seen_again"] = retained
    totals = {group: usage.Volume.from_rows(scope) for group, scope in groups.items()}
    results = {}
    for name, items in comparisons.items():
        names = {row.key: triage.spelling(row.description) for row in items}
        if not names or len(items) != len(names):
            raise ValueError("empty comparison or repeated source key")
        frequency = Counter(names.values())
        if detailed:
            texts = {row.description for row in items}
            initials = {wording.first_letter(text) for text in texts}
            qualifying = wording.eligible_spellings(items, checks.get(name, {}))
        results[name] = {}
        for group, scope in groups.items():
            if not detailed and group not in ("observable entity", "procedure"):
                continue
            total = totals[group]
            matched = [row for row in scope if key[row.identifier] in frequency]
            unique = [row for row in matched if frequency[key[row.identifier]] == counts[key[row.identifier]] == 1]
            result = {
                "identifiers": len(scope), "estimated_additions": total.estimate,
                "normalised": total.subset(matched), "unique_both": total.subset(unique),
            }
            if detailed:
                result.update({
                    "verbatim": total.subset(r for r in scope if body[r.identifier] in texts),
                    "first_character": total.subset(
                        r for r in scope if wording.first_letter(body[r.identifier]) in initials),
                    "largest_ten": total.subset(matched[:10]),
                    "after_largest_ten": total.subset(matched[10:]),
                })
                for rule, eligible in qualifying.items():
                    # Removing an ambiguous alternative cannot create evidence of uniqueness.
                    result[rule] = {
                        "normalised": total.subset(r for r in matched if key[r.identifier] in eligible),
                        "unique_both": total.subset(r for r in unique if key[r.identifier] in eligible),
                    }
            results[name][group] = result
    return results


def analyse(directory: Path) -> dict:
    paths = {a: a.checked(directory) for a in releases.GROUPS["measurements"]}
    groups, checks, profiles = comparison_sets(paths)
    groups["six"] = [row for pool in sources.POOLS for row in sources.harvest(directory, pool)]
    groups["nine"] = groups["six"] + groups["three"]
    labs = {item.key for phase, asset in releases.LABORATORIES.items()
            for item in laboratories.read_section(phase, paths[asset].read_bytes())}
    fields, displays = emergency_wording.read(paths[releases.ECDS_2025], range(2025, 2026))
    settings = {}
    for name, items in groups.items():
        frequency = Counter(triage.spelling(row.description) for row in items)
        emergency = emergency_wording.compare(fields[2025], displays[2025], items)["fields"]
        settings[name] = {
            "rows": len(items), "spellings": len(frequency),
            "shared_spellings": sum(n > 1 for n in frequency.values()),
            "scottish_list_matches": len(labs & frequency.keys()),
            "emergency": {field: {k: result[k] for k in (
                "identifiers", "coded", "missing_display", "normalised", "unique_both",
            )} for field, result in emergency.items()},
        }
    annual = {year: gp(paths[asset], groups, checks, detailed=asset == releases.GP_2025)
              for year, asset in enumerate(releases.GP_SERIES, start=2019)}
    return {
        "scope": "Retrospective aggregate spelling only. No authorship, permission, equivalence or adoption inferred.",
        "periods": "Fixed 2026 names. GP years start in August. A&E year starts in April 2025.",
        "sha256": {a.filename: a.sha256 for group in ("measurements", "candidates", "investigations")
                   for a in releases.GROUPS[group]},
        "evidence": profiles, "scottish_list_spellings": len(labs), "comparisons": settings, "gp": annual,
    }
