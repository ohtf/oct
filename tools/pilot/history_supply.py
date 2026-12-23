# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Compare source supply and recording separately. No authoring input or clinical conclusions."""

from collections import Counter
from pathlib import Path

from . import (
    emergency_wording, history, investigations, investigations_history, measurements, planning, releases,
    rxnorm_history, sources, usage,
)

TARGET = 20_000
Entry = sources.OboRecord | history.Record | rxnorm_history.Entry | investigations.Record
Editions = dict[int | str, dict[str, Entry]]


def fields(item: Entry) -> tuple:
    """Compare only the specified fields. Ignore XML positions, line numbers and changing citations."""
    if isinstance(item, history.Record):
        return item.status, item.flag, item.level, item.kind
    if isinstance(item, rxnorm_history.Entry):
        return item.kind, item.atom
    if isinstance(item, investigations.Record):
        return item.kind, item.editors
    if isinstance(item, sources.OboRecord):
        return ()
    raise ValueError("unknown source format")


def populations(candidates: list[sources.Candidate], series: dict[str, Editions]) -> dict[str, set[str]]:
    """Filter on exact source evidence before reading either NHS comparison."""
    all_keys = {row.key for row in candidates}
    if (len(all_keys) != len(candidates) or {r.source for r in candidates} != sources.ALL_SOURCES.keys()
            or series.keys() != sources.ALL_SOURCES.keys()):
        raise ValueError("expected one current candidate per source key")
    first, exact_names, exact_fields = set(), set(), set()
    for source, editions in series.items():
        rows = [c for c in candidates if c.source == source]
        if len(editions) < 2 or not all(editions.values()):
            raise ValueError("missing or empty source edition")
        current = editions[max(editions)]
        if {r.source_id for r in rows} != current.keys():
            raise ValueError("candidate membership differs from the current edition")
        for row in rows:
            key = row.source_id
            item = current[key]
            if (item.name != row.description or
                    (isinstance(item, rxnorm_history.Entry) and (item.kind, item.atom) != (row.kind, row.atom)) or
                    (isinstance(item, investigations.Record) and item.kind != row.kind)):
                raise ValueError("candidate differs from the current edition")
            if source == "RXNORM":
                early = editions[min(editions)].get(key)
                endpoint = early is not None and early.name == row.description
            else:
                if type(row.same_in_2019) is not bool:
                    raise ValueError("missing original comparison with 2019")
                endpoint = row.same_in_2019
            if endpoint:
                first.add(row.key)
            if all(key in records and records[key].name == row.description for records in editions.values()):
                exact_names.add(row.key)
                if all(fields(records[key]) == fields(item) for records in editions.values()):
                    exact_fields.add(row.key)

    medicines = {row.key for row in candidates if row.source == "RXNORM"}
    composite = {row.key for row in candidates if row.source == "RXNORM" and row.kind in {"SCD", "MIN"}}
    return {
        "current": all_keys,
        "without_rxnorm": all_keys - medicines,
        "original_2019_with_rxnorm": first,
        "selected_same_name": exact_names,
        "selected_same_fields": exact_fields,
        "same_fields_without_scd_min": exact_fields - composite,
        "same_fields_without_rxnorm": exact_fields - medicines,
    }


def read_editions(directory: Path, paths: dict[releases.Asset, Path],
                  candidates: list[sources.Candidate]) -> dict[str, Editions]:
    """Use the same release screens as the individual history commands."""
    series, _ = investigations_history.read_series(paths, {
        c.source_id: c.description for c in candidates if c.source == "NCIT"
    })
    for prefix, editions in releases.OBO_SERIES.items():
        series[prefix] = {year: sources.obo_records(paths[asset], prefix) for year, asset in editions.items()}
    series["ORPHA"] = {}
    for year in releases.ORPHA_SERIES:
        rows, _ = history.snapshot(directory, year)
        series["ORPHA"][year] = {key: item for key, item in rows.items() if item.included}
    series["RXNORM"] = rxnorm_history.read_series(directory)
    return series


def capacity(candidates: list[sources.Candidate], keys: set[str]) -> dict:
    chosen = [row for row in candidates if row.key in keys]
    counts = Counter(row.source for row in chosen)
    return {
        **planning.describe_supply(chosen, [TARGET]),
        "by_source": {name: counts[name] for name in sorted(sources.ALL_SOURCES)},
        "minimum_original_at_assumed_yield": {
            name: max(0, TARGET - len(chosen) * scenario.acceptance_percent // 100)
            for name, scenario in planning.SCENARIOS.items()
        },
    }


def analyse(directory: Path) -> dict:
    paths = {asset: asset.checked(directory) for asset in releases.HISTORY_SOURCES}
    candidates = [r for pool in sources.POOLS for r in sources.harvest(directory, pool)]
    editions = read_editions(directory, paths, candidates)
    checks = populations(candidates, editions)
    dates = {source: sorted(values) for source, values in editions.items()}
    del editions
    supply = {rule: capacity(candidates, keys) for rule, keys in checks.items()}

    for asset in (releases.GP_2024, releases.GP_2025, releases.ECDS_2025):
        paths[asset] = asset.checked(directory)
    previous = {r.identifier for r in usage.read_usage(paths[releases.GP_2024])[:TARGET]}
    gp = measurements.gp(paths[releases.GP_2025], {"six": candidates}, {"six": checks},
                         detailed=True, cut=TARGET, previous_top=previous)["six"]
    annual, text = emergency_wording.read(paths[releases.ECDS_2025], range(2025, 2026))
    emergency = emergency_wording.compare(annual[2025], text[2025], candidates, checks=checks)["fields"]
    return {
        "scope": "Retrospective spelling comparisons and assumed yields only. No clinical or rights assessment.",
        "periods": "GP August 2025 to July 2026, previous GP year for the earlier cut; A&E April 2025 to March 2026.",
        "sha256": {asset.filename: asset.sha256 for asset in paths}, "editions": dates, "target": TARGET,
        "assumed_yield_percent": {name: case.acceptance_percent for name, case in planning.SCENARIOS.items()},
        "supply": supply,
        "gp": {name: {"identifiers": result["identifiers"], "estimated_additions": result["estimated_additions"],
                      "screens": {rule: result[rule] for rule in checks}} for name, result in gp.items()},
        "emergency": {name: {k: result[k] for k in ("identifiers", "coded", "missing_display", "screens")}
                      for name, result in emergency.items()},
    }
