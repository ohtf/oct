# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Test national selections at emergency providers using published intervals only.

Never export keys, provider rows or local results. Do not estimate suppressed
cells, reconstruct attendances or use these selections for clinical authoring.
"""

import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from . import emergency, releases, settings

HEADER = "REPORTING_PERIOD GEOGRAPHY_LEVEL ORG_CODE ORG_DESCRIPTION MEASURE_TYPE MEASURE MEASURE_VALUE".split()
SINGLE = ("Chief Complaint", "First Diagnosis Code")
PRIORITY = ("Chief Complaint", "Investigation", "Treatment Code")
MINIMUM = 10000


@dataclass(frozen=True, slots=True)
class Band:
    low: int
    high: int

    def __add__(self, other: "Band") -> "Band":
        return Band(self.low + other.low, self.high + other.high)


ZERO = Band(0, 0)
Providers = dict[str, dict[str, dict[str, Band]]]


def published(value: str) -> Band:
    if value == "*":
        return Band(1, 7)
    if not re.fullmatch("[1-9][0-9]*[05]", value):
        raise ValueError("expected suppression or a positive provider count rounded to five")
    n = int(value)
    return Band(n - 2, n + 2)


def read(path: Path, year: int, fields: dict[str, emergency.Field]) -> Providers:
    """Read only clinical provider rows. Confirm compatibility with exact national counts."""
    data = {}
    sums = {name: defaultdict(lambda: ZERO) for name in emergency.FIELDS}
    period = f"{year % 100:02}{(year + 1) % 100:02}"
    with path.open(encoding="cp1252", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        header = next(rows, None)
        if header != (HEADER[:1] + HEADER[2:] if year == 2022 else HEADER):
            raise ValueError("unexpected emergency provider header")
        for i, row in enumerate(rows, 2):
            if len(row) != len(header) or row[0] != period:
                raise ValueError(f"invalid provider row or period at line {i}")
            if year == 2022:
                row.insert(1, "National" if row[1] == "ENG" else "Provider")
            _, level, org, _, kind, measure, raw = row
            name, _, text = kind.partition(": ")
            if level != "Provider" or name not in emergency.FIELDS:
                continue
            if measure.casefold() != "attendances" or not re.fullmatch(r"Unknown|[A-Z0-9]{3}(?:[A-Z0-9]{2})?", org):
                raise ValueError(f"invalid provider or measure at line {i}")
            # Four fields lack the closing parenthesis in the corrected 2022-23 CSV.
            if year == 2022 and name != "First Diagnosis Code":
                text += ")"
            if text in {"INVALID(INVALID)", "NOT SUBMITTED(NOT SUBMITTED)"}:
                text = text.replace("(", " (")
            key = emergency.row_key(name, text)
            counts = data.setdefault(org, {}).setdefault(name, {})
            if key in counts:
                raise ValueError(f"repeated provider count at line {i}")
            counts[key] = published(raw)
            sums[name][key] += counts[key]
    for name, totals in sums.items():
        field = fields[name]
        expected = {**field.counts, "invalid": field.invalid}
        if field.not_submitted is not None:
            expected["not submitted"] = field.not_submitted
        if totals.keys() != expected.keys() or any(
                not totals[k].low <= n <= totals[k].high for k, n in expected.items()):
            raise ValueError(f"provider counts incompatible with national {name} counts")
    low = high = 0
    for provider in data.values():
        if set(emergency.FIELDS) - provider.keys() - {"Secondary Diagnosis Code"}:
            raise ValueError("incomplete provider fields")
        a, b = (sum(provider[name].values(), ZERO) for name in SINGLE)
        if max(a.low, b.low) > min(a.high, b.high):
            raise ValueError("disjoint attendance totals at a provider")
        low += max(a.low, b.low)
        high += min(a.high, b.high)
    if not low <= fields[SINGLE[0]].total <= high:
        raise ValueError("incompatible national attendance total")
    return data


@dataclass(frozen=True)
class Split:
    matched: Band
    missed: Band
    uncoded: Band

    def margins(self, coded: bool) -> tuple[Band, Band]:
        if coded:
            return self.matched + self.missed, self.uncoded
        return self.matched, self.missed + self.uncoded


def split(counts: dict[str, Band], selected: set[str]) -> Split:
    hits = misses = uncoded = ZERO
    for key, n in counts.items():
        if not key.isdigit():
            uncoded += n
        elif key in selected:
            hits += n
        else:
            misses += n
    return Split(hits, misses, uncoded)


def eligible(data: Providers, field: str):
    """Select known provider codes by the lower bound on all coded counts, before matching."""
    for org, fields in data.items():
        if org != "Unknown" and field in fields:
            counts = fields[field]
            total = sum((v for k, v in counts.items() if k.isdigit()), ZERO)
            if total.low >= MINIMUM:
                yield org, counts, total


def local(values: list[Split], *, central: bool = False) -> dict:
    """Bound the middle of the distribution for spelling, or shortfalls for ranked selections."""
    eligible = [(v.matched, v.missed) for v in values if v.matched.low + v.missed.low >= MINIMUM]
    low = [100 * h.low / (h.low + m.high) for h, m in eligible]
    high = [100 * h.high / (h.high + m.low) for h, m in eligible]
    if central:
        # Order statistics are monotone. Provider order can change between the
        # two limits. Never use one endpoint's ordering for the other endpoint.
        trim = len(eligible) // 4
        return {
            "providers": len(eligible),
            "trim_each_end": trim,
            "central_percent_lower": sorted(low)[trim] if trim else None,
            "central_percent_upper": sorted(high)[-1 - trim] if trim else None,
        }
    return {
        "providers": len(eligible),
        "minimum_percent_lower": min(low, default=None),
        "minimum_percent_upper": min(high, default=None),
        "below_95_lower": sum(100 * h.high < 95 * (h.high + m.low) for h, m in eligible),
        "below_95_upper": sum(100 * h.low < 95 * (h.low + m.high) for h, m in eligible),
    }


def prefix_bounds(steps: list[tuple[int, Band]], total: Band, goal: int) -> tuple[int | None, int | None]:
    """First possible and sufficient ranks. Include every unranked count in the total."""
    first = None
    hits = ZERO
    for rank, n in steps:
        hits += n
        if first is None and (100 - goal) * hits.high >= goal * (total.low - hits.low):
            first = rank
        if (100 - goal) * hits.low >= goal * (total.high - hits.high):
            return first, rank
    return first, None


def provider_ranks(data: Providers, order: list[str]) -> dict:
    """Prefixes needed to meet a given share at every eligible provider in a field."""
    position = {key: rank for rank, key in enumerate(order, 1)}
    if len(position) != len(order):
        raise ValueError("repeated place in provider ranking")
    result = {}
    for name in emergency.FIELDS:
        ranks = {90: [], 95: []}
        for _, counts, total in eligible(data, name):
            steps = sorted((position[k], v) for k, v in counts.items() if k in position and k.isdigit())
            for goal, values in ranks.items():
                values.append(prefix_bounds(steps, total, goal))
        result[name] = {
            str(goal): {
                "providers": len(values),
                "first_not_ruled_out": max(a for a, _ in values) if values and all(a for a, _ in values) else None,
                "sufficient": max(b for _, b in values) if values and all(b for _, b in values) else None,
            } for goal, values in ranks.items()
        }
    return result


def joint(pairs: list[tuple[Split, Split]], total: int, a: int, b: int, *, coded: bool) -> dict:
    """Conservative intersection using two single-valued fields on the same attendances."""
    both = neither = only_a = only_b = ceiling = 0
    for first, second in pairs:
        x, other_x = first.margins(coded)
        y, other_y = second.margins(coded)
        # At least x.low - other_y.high must also be in y, and vice versa.
        both += max(0, x.low - other_y.high, y.low - other_x.high)
        neither += max(0, other_x.low - y.high, other_y.low - x.high)
        only_a += max(0, x.low - y.high, other_y.low - other_x.high)
        only_b += max(0, y.low - x.high, other_x.low - other_y.high)
        ceiling += min(x.high, y.high)
    # Apply the four cell minima to the exact national margins.
    low = max(both, a + b - total + neither)
    high = min(ceiling, a - only_a, b - only_b)
    if low > high or total <= 0 or not (0 <= a <= total and 0 <= b <= total):
        raise ValueError("incompatible joint attendance counts")
    return {
        "attendances": total, "chief_complaint": a, "first_diagnosis": b,
        "national_only_lower": max(0, a + b - total), "national_only_upper": min(a, b),
        "lower": low, "upper": high, "lower_percent": 100 * low / total, "upper_percent": 100 * high / total,
    }


def conditional(pairs: list[tuple[Split, Split]], coded: dict, matched: dict) -> dict | None:
    """Bounds on both matched among attendances coded in both fields."""
    if not coded["lower"]:
        return None
    # Each missed coded count can spoil at most one doubly coded attendance.
    most_missed = sum(coded[k] - matched[k] for k in ("chief_complaint", "first_diagnosis"))
    # A provider cannot put more misses outside the pair than the other
    # field's uncoded count. Two misses could be on the same attendance.
    least_missed = sum(max(0, a.missed.low - b.uncoded.high, b.missed.low - a.uncoded.high)
                       for a, b in pairs)
    return {
        "lower_percent": 100 * max(matched["lower"] / coded["upper"], 1 - most_missed / coded["lower"]),
        "upper_percent": 100 * min(matched["upper"] / coded["lower"], 1 - least_missed / coded["upper"]),
    }


def score(data: Providers, target: settings.Period, selected: set[str]) -> dict:
    national = target.score(selected)
    local_fields = defaultdict(list)
    pairs = []
    for org, fields in data.items():
        counts = {name: split(values, selected) for name, values in fields.items()}
        pairs.append(tuple(counts[name] for name in SINGLE))
        if org != "Unknown":
            for name, values in counts.items():
                local_fields[name].append(values)
    total = target.fields[SINGLE[0]].total
    coded = joint(pairs, total, *(target.fields[k].coded for k in SINGLE), coded=True)
    matched = joint(pairs, total, *(national["emergency"][k]["count"] for k in SINGLE), coded=False)
    return {
        "national": national,
        "providers_by_coded_field": {k: local(local_fields[k]) for k in emergency.FIELDS},
        "both_coded": coded, "both_matched": matched,
        "both_matched_among_both_coded": conditional(pairs, coded, matched),
    }


def prioritise(priority: set[str], balanced: list[str]) -> list[str]:
    """Charge each distinct priority identifier once, then preserve the earlier order."""
    return sorted(priority) + [key for key in balanced if key not in priority]


def compare(previous: settings.Period, target: settings.Period, data: Providers,
            cuts: tuple[int, ...] = emergency.CUTS) -> dict:
    priority = set().union(*(previous.fields[name].counts for name in PRIORITY))
    if not cuts or min(cuts) < len(priority) or max(cuts) > len(previous.gp):
        raise ValueError("each budget must fit the priority fields and earlier GP ranking")
    balanced = settings.full_order(previous.groups(True))
    orders = {
        "gp_frequency": [row.identifier for row in previous.gp],
        "all_settings_by_suffix": balanced,
        "three_fields_first": prioritise(priority, balanced),
    }
    result = {}
    for k in cuts:
        base = set(balanced[:k])
        result[str(k)] = {}
        for name, order in orders.items():
            selected = set(order[:k])
            result[str(k)][name] = {
                "places_changed_from_balanced": len(selected - base), **score(data, target, selected),
            }
    return {
        "priority_keys": len(priority), "provider_codes_excluding_unknown": len(data.keys() - {"Unknown"}),
        "cuts": result, "all_earlier_keys": score(data, target, set(balanced)),
        "provider_thresholds": {name: provider_ranks(data, order) for name, order in orders.items()
                                if name != "gp_frequency"},
        "three_fields_first_thresholds": settings.thresholds(orders["three_fields_first"], target.groups(True)),
    }


def analyse(directory: Path) -> dict:
    files = {asset: asset.checked(directory) for asset in releases.GROUPS["providers"]}
    result = {
        "measure": "Exact identifier counts only. No clinical coverage or observed attendance combinations.",
        "periods": "Scored year Y, GP and emergency from Y-2, medicines from October Y-1. See settings.",
        "minimum_coded_field_count_lower_bound": MINIMUM,
        "sha256": {asset.filename: asset.sha256 for asset in files},
        "holdouts": {},
    }
    for year, previous, target, _, _ in settings.holdouts(files):
        data = read(files[releases.PROVIDERS[year]], year, target.fields)
        result["holdouts"][str(year)] = compare(previous, target, data)
    return result
