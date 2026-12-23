# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Compare the same five RxNorm types in NLM's public prescribable subsets."""

import hashlib
import json
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import date
from itertools import pairwise
from pathlib import Path
from zipfile import ZipFile

from . import releases, review, sources, triage


@dataclass(frozen=True, slots=True)
class Entry:
    name: str
    kind: str
    atom: str
    line: int = field(compare=False)


Snapshot = dict[str, Entry]
Series = dict[str, Snapshot]


def snapshot(path: Path, day: str, counts: dict[str, int]) -> Snapshot:
    when = date.fromisoformat(day)
    readme = f"Readme_Full_Prescribe_{when:%m%d%Y}.txt"
    with ZipFile(path) as archive:
        if archive.namelist().count(readme) != 1:
            raise ValueError(f"{path.name}: expected the dated prescribable subset readme")
        notice = archive.read(readme)
        if b"Current Prescribable Content" not in notice or when.strftime("%m/%d/%Y").encode() not in notice:
            raise ValueError(f"{path.name}: check RxNorm subset and release date")
    items = {
        row.source_id: Entry(row.description, row.kind, row.atom, number)
        for number, row in sources.rxnorm_records(path)
    }
    if not items or dict(Counter(v.kind for v in items.values())) != counts:
        raise ValueError(f"{path.name}: compare type counts with NLM release notes")
    return items


def read_series(directory: Path) -> Series:
    source = sources.SOURCES["RXNORM"]
    assets = releases.RX_SERIES
    if max(assets) != source.release or assets[source.release] != source.asset:
        raise ValueError("history must end at the registered candidate release")
    return {
        day: snapshot(asset.checked(directory), day, releases.RX_COUNTS[day])
        for day, asset in sorted(assets.items())
    }


def changes(before: Snapshot, after: Snapshot) -> tuple[dict, set[str]]:
    """Give each changed RXCUI one reason per interval. Ignore file order."""
    entered, left = after.keys() - before.keys(), before.keys() - after.keys()
    affected = entered | left
    counts = {
        "entered": len(entered), "left": len(left), "renamed": 0, "of_renamed_equal_after_casefold": 0,
        "type_changed_same_name": 0, "atom_only": 0,
    }
    for code in before.keys() & after.keys():
        previous, current = before[code], after[code]
        if previous == current:
            continue
        affected.add(code)
        if previous.name != current.name:
            counts["renamed"] += 1
            counts["of_renamed_equal_after_casefold"] += previous.name.casefold() == current.name.casefold()
        elif previous.kind != current.kind:
            counts["type_changed_same_name"] += 1
        else:
            counts["atom_only"] += 1
    return {**counts, "checks": len(affected)}, affected


def turnover(series: Series) -> dict:
    """Compare December endpoints with all intervening monthly checks in the last year."""
    annual = sorted(day for day in series if day[5:7] == "12")
    monthly = sorted(day for day in series if day >= annual[-2])
    year_changes = {b: changes(series[a], series[b])[0] for a, b in pairwise(annual)}
    month_changes, affected = {}, set()
    for a, b in pairwise(monthly):
        month_changes[b], keys = changes(series[a], series[b])
        affected.update(keys)
    endpoints = year_changes[annual[-1]]["checks"]
    return {
        "december_to_december": year_changes, "monthly": month_changes,
        "monthly_checks": sum(values["checks"] for values in month_changes.values()),
        "distinct_keys_changed_monthly": len(affected),
        "changed_between_equal_or_absent_endpoints": len(affected) - endpoints,
    }


def agreement(series: Series, keys: set[str]) -> dict:
    """Compare UTF-8 strings exactly, independent of normalised spelling comparisons."""
    first, last = min(series), max(series)
    current = series[last]
    same_names = {
        day: {k for k in keys & items.keys() if items[k].name == current[k].name}
        for day, items in series.items()
    }
    throughout = set.intersection(*same_names.values())
    exact = {k for k in throughout if all(items[k] == current[k] for items in series.values())}
    folded = {k for k in keys & series[first].keys() if series[first][k].name.casefold() == current[k].name.casefold()}

    def summary(group: set[str]) -> dict:
        return {
            "current": len(group),
            "same_key_at_endpoints": len(group & series[first].keys()),
            "same_name_after_casefold_at_endpoints": len(group & folded),
            "same_name_at_endpoints": len(group & same_names[first]),
            "same_name_all_snapshots": len(group & throughout),
            "same_name_type_and_atom_all_snapshots": len(group & exact),
        }

    return {
        **summary(keys),
        "by_current_type": {
            kind: summary({k for k in keys if current[k].kind == kind}) for kind in releases.RX_TYPES
        },
    }


def trace(series: Series, candidate: sources.Candidate) -> dict:
    snapshots = {}
    for day, items in series.items():
        item = items.get(candidate.source_id)
        snapshots[day] = None if item is None else {
            "line": item.line, "name_sha256": hashlib.sha256(item.name.encode()).hexdigest(),
            "kind": item.kind, "atom": item.atom, "matches_current_name": item.name == candidate.description,
        }
    return {"key": candidate.key, "snapshots": snapshots, "state": "needs_human_review"}


def analyse(directory: Path, queue: str | None, route: str | None, retrieved: date | None) -> dict:
    if ((route is None) != (retrieved is None) or (route is not None and not queue)
            or (retrieved and retrieved > releases.today())):
        raise ValueError("saving evidence requires a review name, --route and the additional files' --retrieved date")
    source = sources.SOURCES["RXNORM"]
    if queue is not None:
        folder = releases.private_folder(directory, queue, create=False)
        frozen = review.selection(folder)
        selected = [c for c in review.verified(folder, sources.harvest(directory)) if c.source == "RXNORM"]
        if not selected:
            raise ValueError("no RxNorm rows in this review")
        manifest = folder / "manifest.json"
        original = date.fromisoformat(json.loads(manifest.read_text("utf-8"))["retrieved"])
        if original < sources.review_from("RXNORM", source) or (retrieved and any(
                day > retrieved.isoformat() for day in releases.RX_SERIES if day != source.release)):
            raise ValueError("retrieval predates release")
    series = read_series(directory)
    inputs = {}
    for day, items in series.items():
        when = date.fromisoformat(day)
        inputs[day] = {
            **asdict(releases.RX_SERIES[day]), "rows": len(items), "by_type": releases.RX_COUNTS[day],
            "notes": f"https://www.nlm.nih.gov/research/umls/rxnorm/docs/{when:%Y}/"
                     f"rxnorm_releasenotes_prescribe_{when:%m%d%Y}.html",
        }
    current = series[source.release]
    result = {
        "scope": "Changes in the selected subset only. No assertion of authorship, rights, meaning or availability.",
        "attribution": source.attribution, "licence": source.licence, "licence_url": source.licence_url,
        "inputs": inputs, "turnover": turnover(series), "agreement": agreement(series, set(current)),
    }
    if queue is not None:
        if any(current.get(c.source_id) != Entry(c.description, c.kind, c.atom, 0) for c in selected):
            raise ValueError("review differs from current RxNorm selection")
        result["review_subset"] = agreement(series, {c.source_id for c in selected})
        frozen.check()
    if route is not None:
        output = releases.private_folder(folder, route, create=True)
        path = output / "history.jsonl"
        triage.write_jsonl(path, (trace(series, c) for c in selected))
        metadata = {
            "schema": 1, **result, "review_manifest_sha256": frozen.checksums["manifest.json"],
            "history_sha256": releases.digest(path), "rows": len(selected),
            "retrieved": {day: (original if day == source.release else retrieved).isoformat() for day in series},
        }
        (output / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n", "utf-8")
        result["route"] = str(output)
    return result
