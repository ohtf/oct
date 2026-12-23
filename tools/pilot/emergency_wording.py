# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""How much recorded emergency wording occurs in the two open candidate pools?

Use national displays in memory only. No keys, text, maps, provider results or
authoring suggestions leave this comparison.
"""

from collections import Counter, defaultdict
from pathlib import Path

from . import emergency, providers, releases, sources, triage, usage, wording

Displays = dict[str, dict[str, str | None]]


def read(path: Path, years: range) -> tuple[dict[int, dict[str, emergency.Field]], dict[int, Displays]]:
    displays = {year: {name: {} for name in emergency.FIELDS} for year in years}

    def record(year: int, name: str, key: str, text: str) -> None:
        raw, sep, tail = text.rpartition(" (")
        full = raw.strip()
        if not sep or tail != key + ")" or not full:
            raise ValueError("unexpected emergency display boundary")
        if full.casefold() in {"none", "null"}:
            # A coded row can have no display. Retain the denominator and never fill from another field.
            displays[year][name][key] = None
            return
        suffix = usage.SUFFIX.search(full)
        if not suffix or not full[:suffix.start()].strip():
            raise ValueError("missing emergency display or suffix")
        displays[year][name][key] = full

    return emergency.read_annual(path, years, display=record), displays


def check_repeated(before: Displays, after: Displays) -> dict:
    """Count reformatting on identical field-key pairs in the two publications."""
    changed = 0
    total = 0
    if before.keys() != after.keys():
        raise ValueError("different fields in repeated year")
    for name, rows in before.items():
        if rows.keys() != after[name].keys():
            raise ValueError("different identifiers in repeated field")
        for key, raw in rows.items():
            later = after[name][key]
            total += 1
            if raw != later:
                if raw is None or later is None or triage.spelling(raw) != triage.spelling(later):
                    raise ValueError("different normalised displays between emergency releases")
                changed += 1
    return {"field_identifiers": total, "different_after_trimming": changed}


def population(fields: dict[str, emergency.Field], displays: Displays) -> tuple[dict, dict, dict]:
    """Strip one suffix and measure display ambiguity across the complete set of fields."""
    if not fields or fields.keys() != displays.keys():
        raise ValueError("expected complete emergency fields and candidates")
    # An identifier repeated across fields is still just one possible referent.
    observed = defaultdict(set)
    raw_by_id = defaultdict(set)
    bodies = {}
    missing = set()
    for name, values in displays.items():
        if fields[name].counts.keys() != values.keys():
            raise ValueError("emergency display keys differ from counts")
        bodies[name] = {}
        for key, full in values.items():
            if full is None:
                missing.add(key)
                continue
            body = usage.SUFFIX.sub("", full)
            bodies[name][key] = body
            observed[triage.spelling(body)].add(key)
            raw_by_id[key].add(full)
    return bodies, observed, {
        "distinct_identifiers": len(missing | raw_by_id.keys()),
        "missing_in_any_field": len(missing),
        "missing_in_some_fields_only": len(missing & raw_by_id.keys()),
        "multiple_nonempty_displays": sum(len(values) > 1 for values in raw_by_id.values()),
    }


def compare(fields: dict[str, emergency.Field], displays: Displays, candidates: list[sources.Candidate],
            *, gp: dict[str, tuple[str, str]] | None = None, data: providers.Providers | None = None,
            checks: dict[str, set[str]] | None = None) -> dict:
    if not candidates:
        raise ValueError("expected complete emergency fields and candidates")
    originals = {row.description for row in candidates}
    initials = {wording.first_letter(text) for text in originals}
    index = defaultdict(list)
    for row in candidates:
        index[triage.spelling(row.description)].append(row.source)

    bodies, observed, summary = population(fields, displays)
    gp_names = Counter(body for _, body in gp.values()) if gp is not None else Counter()
    qualifying = wording.eligible_spellings(candidates, checks) if checks else {}

    results = {}
    for name, field in fields.items():
        body = bodies[name]
        normal = {key: triage.spelling(text) for key, text in body.items()}
        matched = {key for key, text in normal.items() if text in index}
        unique = {key for key in matched if len(index[normal[key]]) == len(observed[normal[key]]) == 1}
        by_source = {source: field.subset({k for k in matched if source in index[normal[k]]})
                     for source in sorted({row.source for row in candidates})}
        result = {
            **field.profile(),
            "missing_display": field.subset(field.counts.keys() - body.keys()),
            "verbatim": field.subset({k for k, text in body.items() if text in originals}),
            "first_character": field.subset({k for k, text in body.items() if wording.first_letter(text) in initials}),
            "normalised": field.subset(matched),
            "unique_both": field.subset(unique),
            "by_source": by_source,
            "initial_pool": field.subset({k for k in matched if any(s in sources.SOURCES for s in index[normal[k]])}),
            "largest_single_match": max((field.counts[k] for k in matched), default=0),
        }
        if checks:
            result["screens"] = {
                rule: {
                    "normalised": field.subset({k for k in matched if normal[k] in eligible}),
                    "unique_both": field.subset({k for k in unique if normal[k] in eligible}),
                } for rule, eligible in qualifying.items()
            }
        if gp is not None:
            common = field.counts.keys() & gp.keys()
            same = {k for k in common if k in normal and normal[k] == gp[k][1]}
            result["gp"] = {
                "identifier": field.subset(common),
                "same_full_verbatim": field.subset({k for k in common if displays[name][k] == gp[k][0]}),
                "same_normalised_body": field.subset(same),
                "unique_all_three": field.subset({k for k in unique & same if gp_names[normal[k]] == 1}),
            }
        if data is not None:
            result["local"] = {
                method: providers.local([providers.split(counts, keys)
                                         for _, counts, _ in providers.eligible(data, name)], extremes=True)
                for method, keys in (("normalised", matched), ("unique_both", unique))
            }
        results[name] = result
    return {**summary, "fields": results}


def analyse(directory: Path) -> dict:
    inputs = {a: a.checked(directory) for a in releases.GROUPS["emergency-wording"]}
    candidates = [row for pool in sources.POOLS for row in sources.harvest(directory, pool)]
    earlier, original = read(inputs[releases.ECDS_2023], range(2020, 2024))
    later, displays = read(inputs[releases.ECDS_2025], range(2020, 2026))
    if any(later[year] != group for year, group in earlier.items()):
        raise ValueError("repeated annual emergency counts differ between releases")
    repeated = {str(year): check_repeated(original[year], displays[year]) for year in earlier}
    results = {str(year): compare(later[year], displays[year], candidates) for year in range(2020, 2025)}
    gp = {row.identifier: (full, triage.spelling(body))
          for row, full, body in usage.records(inputs[releases.GP_2025])}
    data = providers.read(inputs[releases.PROVIDERS[2025]], 2025, later[2025])
    results["2025"] = compare(later[2025], displays[2025], candidates, gp=gp, data=data)
    return {
        "measure": "Aggregate spellings only. No mapping, clinical equivalence, authoring or rights decision.",
        "periods": "A&E years starting in April. GP in the latest comparison starts in August.",
        "minimum_coded_field_count_lower_bound": providers.MINIMUM,
        "sha256": {a.filename: a.sha256 for group in ("emergency-wording", "candidates", "investigations")
                   for a in releases.GROUPS[group]},
        "candidate_rows": len(candidates), "gp_identifiers": len(gp),
        "repeated_years": repeated, "years": results,
    }
