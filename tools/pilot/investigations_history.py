# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Trace the two investigations selections. No transfer of wording, editor names or links."""

import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import asdict
from datetime import date
from itertools import pairwise
from pathlib import Path
from typing import BinaryIO
from zipfile import ZipFile

from . import investigations as inv, releases, review, sources, triage

Snapshot = dict[str, inv.Record]
Series = dict[str, Snapshot]
Exclusions = dict[str, dict[str, inv.Exclusion]]
Events = dict[str, list[dict]]
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
EVENTS = ("create", "modify", "merge", "split", "retire")


def check_obi(path: Path, day: str | None) -> None:
    """The editor files have no release date. Their tagged byte pins identify the edition."""
    headers = ET.parse(path).getroot().findall(inv.OWL + "Ontology")
    if len(headers) != 1 or inv.literal(headers[0], "{http://purl.org/dc/terms/}license") != (
        "http://creativecommons.org/licenses/by/4.0/"
    ):
        raise ValueError("check OBI licence")
    head = headers[0]
    identity = "obi/dev/obi-edit.owl"
    versions = []
    if day:
        identity = "obi.owl" if day == "2019-11-12" else "obi/obi-base.owl"
        versions = [inv.OBO + "obi/" + day + "/" + identity.split("/")[-1]]
    if (head.get(inv.RDF + "about") != inv.OBO + identity
            or [el.get(inv.RDF + "resource") for el in head.findall(inv.OWL + "versionIRI")] != versions
            or [el.text for el in head.findall(inv.OWL + "versionInfo")] != ([day] if day else [])):
        raise ValueError("check OBI file and version")


def read_ncit(paths: dict[releases.Asset, Path], tracked: dict[str, str]) -> tuple[Series, Exclusions]:
    ncit, exclusions = {}, {}
    for day, (version, asset) in sorted(releases.NCIT_SERIES.items()):
        with ZipFile(paths[asset]) as z:
            if z.namelist() != ["Thesaurus.owl"]:
                raise ValueError("expected one asserted NCI file")
            with z.open("Thesaurus.owl") as stream:
                ncit[day], exclusions[day] = inv.ncit_screen(stream, version, tracked)
    if not ncit or not all(ncit.values()):
        raise ValueError("empty NCI selection")
    return ncit, exclusions


def read_series(paths: dict[releases.Asset, Path], tracked: dict[str, str]) -> tuple[dict[str, Series], Exclusions]:
    obi = {}
    for day, (published, edited) in sorted(releases.OBI_SERIES.items()):
        check_obi(paths[published], day)
        check_obi(paths[edited], None)
        obi[day] = inv.obi_records(paths[published], paths[edited])
    ncit, exclusions = read_ncit(paths, tracked)
    if not obi or not all(obi.values()):
        raise ValueError("empty investigations selection")
    return {"OBI": obi, "NCIT": ncit}, exclusions


def event_date(text: str) -> str:
    """Use English month abbreviations regardless of the local machine's locale."""
    if not re.fullmatch("[0-9]{2}-[A-Z][a-z]{2}-[0-9]{2}", text):
        raise ValueError("unexpected NCI event date")
    day, month, year = text.split("-")
    when = date(2000 + int(year), MONTHS.index(month) + 1, int(day))
    if when.year < 2002 or when.isoformat() > max(releases.NCIT_SERIES):
        raise ValueError("NCI event outside history period")
    return when.isoformat()


def event_rows(stream: BinaryIO, keys: set[str]) -> tuple[Events, dict]:
    """Keep every relevant physical line, with no linked identifiers or inferred corrections."""
    rows = {k: [] for k in keys}
    dates, counts = {}, Counter()
    non_native = bad_reference = edge_space = 0
    for line, raw in enumerate(stream, 1):
        fields = raw.decode("ascii").removesuffix("\n").removesuffix("\r").split("|")
        if len(fields) != 6 or fields[1] or fields[5]:
            raise ValueError(f"unexpected NCI history columns at line {line}")
        subject, _, action, stamp, reference, _ = fields
        if (action not in EVENTS or not re.fullmatch("[A-Za-z0-9-]+", subject)
                or (action in ("create", "modify") and reference != "null")
                or (action in ("merge", "split") and reference == "null")):
            raise ValueError(f"unexpected NCI history action or key at line {line}")
        if stamp not in dates:
            dates[stamp] = event_date(stamp)
        counts[action] += 1
        if not re.fullmatch("C[0-9]+", subject):
            non_native += 1
        if reference != "null" and not re.fullmatch("C[0-9]+", reference):
            if action == "split" and re.fullmatch(" C[0-9]+", reference):
                edge_space += 1
            elif action == "retire" and re.fullmatch("[A-Za-z0-9]+", reference):
                bad_reference += 1
            else:
                raise ValueError(f"unexpected NCI history reference at line {line}")
        # A retire reference names the old parent. It does not retire the parent.
        if subject in rows:
            role = "both" if subject == reference else "subject"
            rows[subject].append({"line": line, "action": action, "date": dates[stamp], "role": role})
        if reference != subject and reference in rows and action in ("merge", "split"):
            rows[reference].append({"line": line, "action": action, "date": dates[stamp], "role": "reference"})
    if not counts:
        raise ValueError("empty NCI history")
    return rows, {
        "lines": counts.total(), "actions": dict(counts), "first_date": min(dates.values()),
        "last_date": max(dates.values()), "other_subject_format": non_native,
        "other_retirement_reference_format": bad_reference, "unmatched_space_prefixed_references": edge_space,
    }


def events(path: Path, keys: set[str]) -> tuple[Events, dict]:
    member = "cumulative_history_" + releases.NCIT_SERIES[max(releases.NCIT_SERIES)][0] + ".txt"
    with ZipFile(path) as archive:
        if archive.namelist() != [member]:
            raise ValueError("expected one dated cumulative NCI history")
        with archive.open(member) as stream:
            return event_rows(stream, keys)


def changes(before: Snapshot, after: Snapshot) -> dict:
    shared = before.keys() & after.keys()
    same_name = {k for k in shared if before[k].name == after[k].name}
    same_type = {k for k in same_name if before[k].kind == after[k].kind}
    return {
        "entered": len(after.keys() - before.keys()), "left": len(before.keys() - after.keys()),
        "renamed": len(shared - same_name), "type_changed_same_name": len(same_name - same_type),
        "editor_text_changed_same_name_and_type": sum(before[k].editors != after[k].editors for k in same_type),
    }


def event_summary(keys: set[str], events: Events, after: str, unchanged: set[str]) -> dict:
    creates = [[e["date"] for e in events[k] if e["action"] == "create"] for k in keys]
    structural = {k for k in keys if any(e["action"] in ("split", "merge", "retire") for e in events[k])}
    recent = {k for k in keys if any(e["date"] > after for e in events[k])}
    modified = {k for k in recent if any(e["date"] > after and e["action"] == "modify" for e in events[k])}
    return {
        "without_create": sum(not days for days in creates),
        "multiple_create": sum(len(days) > 1 for days in creates),
        "multiple_create_dates": sum(len(set(days)) > 1 for days in creates),
        "split_merge_or_retirement": len(structural),
        "by_action": {a: sum(any(e["action"] == a for e in events[k]) for k in keys) for a in EVENTS},
        "by_role": {
            action: {role: sum(any(e["action"] == action and e["role"] == role for e in events[k]) for k in keys)
                     for role in ("subject", "both", "reference")} for action in ("split", "merge")
        },
        "after": after, "with_later_event": len(recent), "with_later_modify": len(modified),
        "unchanged_name_and_type_with_later_event": len(unchanged & recent),
        "unchanged_name_and_type_with_later_modify": len(unchanged & modified),
    }


def prior_flags(keys: set[str], excluded: Exclusions) -> dict:
    """Count distinct current keys per edition and across all editions. Flags overlap."""
    counts, ever = {}, set()
    for day, records in excluded.items():
        rejected = keys & records.keys()
        matches = {k for k in rejected if records[k].matches_current_name}
        same_text = {k for k in rejected if records[k].same_text_elements}
        ever.update(same_text)
        counts[day] = {
            "excluded": len(rejected), "same_preferred_name": len(matches),
            "flags_with_same_preferred_name": dict(sorted(Counter(
                flag for k in matches for flag in records[k].flags
            ).items())),
            "same_text_other_source": len(same_text),
            "same_preferred_name_and_same_text_other_source": len(matches & same_text),
        }
    return {"by_date": counts, "same_text_other_source_any_date": len(ever)}


def agreement(series: Series, candidates: list[sources.Candidate], history: Events | None,
              excluded: Exclusions) -> dict:
    first, previous, latest = min(series), sorted(series)[-2], max(series)
    current = series[latest]
    keys = {c.source_id for c in candidates}
    if len(keys) != len(candidates) or any(
        c.source_id not in current or (c.description, c.kind) != (current[c.source_id].name, current[c.source_id].kind)
        for c in candidates
    ):
        raise ValueError("review differs from investigations selection")
    original = {c.source_id for c in candidates if c.same_in_2019}
    same = {day: {k for k in keys & entries.keys() if entries[k].name == current[k].name}
            for day, entries in series.items()}
    throughout = set.intersection(*same.values())
    same_kind = {k for k in throughout if all(rows[k].kind == current[k].kind for rows in series.values())}
    result = {
        "current": len(keys), "original_endpoint_match": len(original),
        "same_name_in_selection": {day: len(items) for day, items in same.items()},
        "original_only": len(original - same[first]), "screened_only": len(same[first] - original),
        "same_name_all": len(throughout), "same_name_and_type_all": len(same_kind),
    }
    if history is None:
        result["same_name_and_editor_text_all"] = sum(
            all(items[k].editors == current[k].editors for items in series.values()) for k in throughout)
        result["current_definition_source"] = sum(current[k].definition_source for k in keys)
    else:
        retained = {k for k in same[previous] if series[previous][k].kind == current[k].kind}
        result["events"] = event_summary(keys, history, previous, retained)
        result["earlier_exclusions"] = prior_flags(keys, excluded)
    return result


def trace(series: Series, candidate: sources.Candidate, history: Events | None, excluded: Exclusions) -> dict:
    code = candidate.source_id
    current = series[max(series)][code]
    snapshots = {}
    for day, entries in series.items():
        entry = entries.get(code)
        if entry is None:
            snapshots[day] = None
            continue
        snapshots[day] = {
            "class_element": entry.class_element, "evidence_element": entry.evidence_element,
            "name_sha256": hashlib.sha256(entry.name.encode()).hexdigest(),
            "matches_current_name": entry.name == candidate.description, "kind": entry.kind,
        }
        if history is None:
            snapshots[day].update({
                "editor_literals": len(entry.editors), "same_editor_text": entry.editors == current.editors,
                "definition_source": entry.definition_source,
            })
    result = {"key": candidate.key, "snapshots": snapshots, "state": "needs_human_review"}
    if history is not None:
        result["events"] = history[code]
        result["exclusions"] = {day: asdict(rows[code]) for day, rows in excluded.items() if code in rows}
    return result


def analyse(directory: Path, queue: str | None, route: str | None, retrieved: date | None) -> dict:
    latest = date.fromisoformat(max(releases.NCIT_SERIES))
    if ((route is None) != (retrieved is None) or (route is not None and not queue)
            or (retrieved and not latest <= retrieved <= date.today())):
        raise ValueError("saving evidence requires a review name, --route and the additional files' --retrieved date")
    paths = {asset: asset.checked(directory) for asset in releases.GROUPS["investigations-history"]}
    candidates = sources.harvest(directory, "investigations")
    if queue is not None:
        folder = releases.private_folder(directory, queue, create=False)
        frozen = review.selection(folder)
        selected = review.verified(folder, candidates)
        manifest = folder / "manifest.json"
        original = date.fromisoformat(json.loads(manifest.read_text("utf-8"))["retrieved"])
        if original < latest:
            raise ValueError("retrieval predates investigations release")
    series, excluded = read_series(paths, {c.source_id: c.description for c in candidates if c.source == "NCIT"})
    event_list, summary = events(paths[releases.NCIT_EVENTS], set(series["NCIT"][max(series["NCIT"])]))
    result = {
        "scope": "Screened selections and concept events only. No assertion of authorship, rights or stable meaning.",
        "inputs": [asdict(asset) for asset in paths], "cumulative_history": summary, "sources": {},
    }
    for prefix, snapshots in series.items():
        history = event_list if prefix == "NCIT" else None
        rows = [c for c in candidates if c.source == prefix]
        current = snapshots[max(snapshots)]
        if not rows or len(rows) != len(current):
            raise ValueError("check current investigations selection")
        source = sources.INVESTIGATIONS[prefix]
        info = {
            "licence": source.licence, "licence_url": source.licence_url,
            "attribution": source.attribution + " Also compared 2022 and 2025 releases locally.",
            "selected": {d: len(items) for d, items in snapshots.items()},
            "changes_from_previous": {b: changes(snapshots[a], snapshots[b]) for a, b in pairwise(sorted(snapshots))},
            "agreement": agreement(snapshots, rows, history, excluded),
        }
        if queue is not None:
            subset = [c for c in selected if c.source == prefix]
            info["review_subset"] = agreement(snapshots, subset, history, excluded)
        result["sources"][prefix] = info
    if queue is not None:
        frozen.check()
    if route is not None:
        output = releases.private_folder(folder, route, create=True)
        path = output / "history.jsonl"
        triage.write_jsonl(path, (trace(series[c.source], c, event_list if c.source == "NCIT" else None, excluded)
                                  for c in selected))
        metadata = {
            "schema": 1, **result, "review_manifest_sha256": frozen.checksums["manifest.json"],
            "history_sha256": releases.digest(path), "rows": len(selected),
            "retrieved": {a.filename: (original if a in releases.GROUPS["investigations"] else retrieved).isoformat()
                          for a in paths},
        }
        (output / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n", "utf-8")
        result["route"] = str(output)
    return result
