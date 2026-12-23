# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Aggregate English GP recording frequency, isolated from OCT authorship."""

import csv
import re
from bisect import bisect_left
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from itertools import accumulate
from math import lcm
from pathlib import Path

HEADER = ["SNOMED_Concept_ID", "Description", "Usage", "Active_at_Start", "Active_at_End"]
TAGS = {
    "disorder", "finding", "observable entity", "procedure",
    "record artifact", "regime/therapy", "situation",
}
CUTS = (10, 100, 1000, 5000, 10000, 20000, 50000)
TARGETS = (50, 80, 90, 95, 99, 99.5, 99.9)
SUFFIX = re.compile(r" \(([^()]+)\)$")


@dataclass(frozen=True, slots=True)
class Addition:
    identifier: str
    count: int | None
    group: str
    active_at_end: bool
    wording_hits: int = 0

    @property
    def estimate(self) -> float:
        return self.count if self.count is not None else 2.5


def records(path: Path) -> Iterator[tuple[Addition, str, str]]:
    """For in-memory aggregate comparisons only. Never export individual comparator records."""
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        # Only the free-text column is quoted in these TSVs. Keep one physical
        # line per record and reject quotes in identifiers, counts and flags.
        reader = csv.reader(stream, delimiter="\t", quoting=csv.QUOTE_NONE)
        if next(reader, None) != HEADER:
            raise ValueError(f"{path}: expected the NHS England annual SNOMED usage header")
        for line, fields in enumerate(reader, 2):
            if len(fields) != len(HEADER):
                raise ValueError(f"{path}:{line}: malformed row")
            code, description, raw, start, end = fields
            if not re.fullmatch(r"[0-9]+", code) or code in seen:
                raise ValueError(f"{path}:{line}: invalid or repeated identifier")
            if '"' in description:
                if not re.fullmatch(r'"(?:[^"]|"")*"', description):
                    raise ValueError(f"{path}:{line}: invalid GP description quoting")
                description = description[1:-1].replace('""', '"')
            if not description.strip() or {start, end} - {"0", "1"}:
                raise ValueError(f"{path}:{line}: missing description or invalid activity flag")
            if raw != "*" and not re.fullmatch(r"[1-9][0-9]*0", raw):
                raise ValueError(f"{path}:{line}: expected a positive count rounded to tens or *")
            seen.add(code)
            match = SUFFIX.search(description.rstrip())
            group = match[1] if match and match[1] in TAGS else "other"
            # Remove a single trailing suffix, leaving inner qualifiers intact.
            text = description[:match.start()] if match else description
            yield Addition(code, None if raw == "*" else int(raw), group, end == "1"), description, text
    if not seen:
        raise ValueError(f"{path}: no observations")


def read_usage(path: Path, count_matches: Callable[[str], int] | None = None) -> list[Addition]:
    """Retain only an opaque comparison key, count, status and broad stratum."""
    additions = [
        row if count_matches is None else replace(row, wording_hits=count_matches(text))
        for row, _, text in records(path)
    ]
    return sorted(additions, key=lambda row: (-row.estimate, row.identifier))


def scopes(rows: list[Addition], k: int) -> dict[str, list[Addition]]:
    groups = defaultdict(list)
    for row in rows:
        groups[row.group].append(row)
    return {"all": rows, f"top_{k}": rows[:k], **groups}


def overlap(rows: list[Addition], k: int = 20000) -> dict:
    """Summarise a string-screening experiment without exposing matched rows."""
    result = {}
    for name, subset in scopes(rows, k).items():
        total = Volume.from_rows(subset)
        result[name] = {
            "identifiers": len(subset),
            "any_wording_match": total.subset(r for r in subset if r.wording_hits),
            "single_candidate": total.subset(r for r in subset if r.wording_hits == 1),
        }
    return result


@dataclass(frozen=True)
class Volume:
    numeric_rows: int
    published: int
    suppressed: int

    @classmethod
    def from_rows(cls, rows: Iterable[Addition]) -> "Volume":
        numeric = total = suppressed = 0
        for row in rows:
            if row.count is None:
                suppressed += 1
            else:
                numeric += 1
                total += row.count
        return cls(numeric, total, suppressed)

    @property
    def estimate(self) -> float:
        return self.published + 2.5 * self.suppressed

    @property
    def low(self) -> int:
        return self.published - self.numeric_rows * 5 + self.suppressed

    @property
    def high(self) -> int:
        return self.published + self.numeric_rows * 5 + self.suppressed * 4

    def subset(self, rows: Iterable[Addition]) -> dict:
        part = self.from_rows(rows)
        # Use opposite extremes for the selected set and its disjoint complement.
        return {
            "identifiers": part.numeric_rows + part.suppressed,
            "published_additions": part.published,
            "estimated_additions": part.estimate,
            "estimated_outside": self.estimate - part.estimate,
            "percent": 100 * part.estimate / self.estimate,
            "lower_percent": 100 * part.low / (part.low + self.high - part.high),
            "upper_percent": 100 * part.high / (part.high + self.low - part.low),
        }


def profile(rows: list[Addition], cuts: tuple[int, ...] = CUTS) -> dict:
    """Rows must be in descending usage order; rank ties are broken by ID string."""
    volume = Volume.from_rows(rows)
    cumulative = list(accumulate(row.estimate for row in rows))
    return {
        "identifiers": len(rows),
        "inactive_at_end": sum(not row.active_at_end for row in rows),
        "suppressed": volume.suppressed,
        "published_additions": volume.published,
        "estimated_additions": volume.estimate,
        "first_rank_by_percent": {
            str(goal): 1 + bisect_left(cumulative, volume.estimate * goal / 100)
            for goal in TARGETS
        },
        "top": {
            str(k): {
                **volume.subset(rows[:k]),
                "tie_at_cut": k < len(rows) and rows[k - 1].estimate == rows[k].estimate,
            }
            for k in cuts if 0 < k <= len(rows)
        },
    }


def by_suffix(rows: list[Addition]) -> dict[str, dict[str, float]]:
    groups = defaultdict(dict)
    for row in rows:
        groups[row.group][row.identifier] = row.estimate
    return groups


def suffix_shares(groups: dict[str, dict[str, float]], selected: set[str]) -> dict[str, float]:
    return {
        name: 100 * sum(counts[key] for key in counts.keys() & selected) / sum(counts.values())
        for name, counts in sorted(groups.items())
    }


def half_units(count: float) -> int:
    """Keep halves from the suppressed GP counts exact even when comparing large totals."""
    units = 2 * count
    if count < 0 or int(units) != units:
        raise ValueError("expected a non-negative count in half units")
    return int(units)


def balanced_order(groups: dict[str, dict[str, float]], k: int, *, retained: Iterable[str] = ()) -> list[str]:
    """Choose k additional keys, crediting each retained or new key in every group containing it."""
    totals = {g: sum(map(half_units, items.values())) for g, items in groups.items()}
    if k <= 0 or not totals or any(total <= 0 for total in totals.values()):
        raise ValueError("expected a positive cut and positive volume in each group")
    scale = lcm(*totals.values())
    factors = {g: scale // total for g, total in totals.items()}
    ranks = {g: iter(sorted(items, key=lambda key: (-items[key], key))) for g, items in groups.items()}
    chosen = set(retained)
    ordered = []
    shares = {
        g: factors[g] * sum(half_units(items[i]) for i in items.keys() & chosen)
        for g, items in groups.items()
    }
    while len(ordered) < k:
        if not ranks:
            raise ValueError("rank cut exceeds the distinct identifiers")
        group = min(ranks, key=lambda g: (shares[g], g))
        key = next((i for i in ranks[group] if i not in chosen), None)
        if key is None:
            del ranks[group]
            continue
        chosen.add(key)
        ordered.append(key)
        for g in ranks:
            if key in groups[g]:
                shares[g] += factors[g] * half_units(groups[g][key])
    return ordered


def balanced_selection(rows: list[Addition], k: int) -> set[str]:
    return set(balanced_order(by_suffix(rows), k))


def compare(baseline: list[Addition], target: list[Addition], k: int = 20000) -> dict:
    if not 0 < k <= min(len(baseline), len(target)):
        raise ValueError("rank cut must be within both datasets")
    frozen = {row.identifier for row in baseline[:k]}
    balanced = balanced_selection(baseline, k)
    current = {row.identifier for row in target[:k]}
    groups = defaultdict(list)
    for row in target:
        groups[row.group].append(row)
    total = Volume.from_rows(target)
    cuts = tuple(sorted(set(CUTS) | {k}))
    base_rank = {row.identifier: rank for rank, row in enumerate(baseline, 1)}

    def transfer(rows: list[Addition], volume: Volume) -> dict:
        return {
            str(cut): volume.subset(
                r for r in rows if base_rank.get(r.identifier, len(baseline) + 1) <= cut
            )
            for cut in cuts if cut <= len(baseline)
        }

    strata = {}
    for group, rows in sorted(groups.items()):
        volume = Volume.from_rows(rows)
        strata[group] = {
            **profile(rows, ()),
            "percent_of_all_additions": 100 * volume.estimate / total.estimate,
            "within_current_top": volume.subset(r for r in rows if r.identifier in current),
            "within_frozen_top": transfer(rows, volume),
            "within_frozen_balanced": volume.subset(r for r in rows if r.identifier in balanced),
        }
    return {
        "unit": "additions to participating English GP records",
        "suppression": "1 to 4, midpoint 2.5; published numbers varied by +/-5",
        "baseline": profile(baseline, cuts),
        "target": profile(target, cuts),
        "cut": k,
        "common_identifiers_in_top_sets": len(frozen & current),
        "frozen_top_on_target": transfer(target, total),
        "frozen_balanced_on_target": total.subset(r for r in target if r.identifier in balanced),
        "target_by_description_suffix": strata,
    }
