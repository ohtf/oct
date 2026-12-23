# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""How well does activity in other diagnostic centres predict a centre's mix?

These are broad reporting categories. Retain neither site nor category keys in
results. Each site's selection is based solely on the previous financial year.
"""

import csv
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import median

from . import releases

HEADER = [
    "Region Code", "Regional Name", "ICB", "CDC Code", "CDC Name", "ID",
    "Diagnostic Test Type", "Reporting Month", "Sum of Metric_Value",
]
BASELINE = "Apr-25 May-25 Jun-25 Jul-25 Aug-25 Sep-25 Oct-25 Nov-25 Dec-25 Jan-26 Feb-26 Mar-26".split()
FOLLOW_UP = "Apr-26 May-26 Jun-26 Jul-26 Aug-26 Sep-26 Oct-26".split()
CUTS = (3, 5, 10, 15, 20)


@dataclass
class Activity:
    labels: dict[int, str]
    names: dict[str, str]
    regions: dict[str, str]
    monthly: dict[tuple[str, str], Counter]

    def period(self, months: list[str]) -> dict[str, Counter]:
        result = defaultdict(Counter)
        for (centre, month), counts in self.monthly.items():
            if month in months:
                result[centre].update(counts)
        return dict(result)

    def complete(self, months: list[str]) -> set[str]:
        return {c for c in self.names if all((c, m) in self.monthly for m in months)}

    def profile(self, months: list[str]) -> dict:
        centres = self.period(months)
        totals = sum(centres.values(), Counter())
        other = {k for k, name in self.labels.items() if name.startswith("other ")}
        return {
            "months": months, "centres": len(centres), "regions": len({self.regions[c] for c in centres}),
            "present_every_month": len(self.complete(months)),
            "categories": len(totals), "count": totals.total(),
            "other_categories": len(other), "other_count": sum(totals[k] for k in other),
        }


def read(path: Path, months: list[str]) -> Activity:
    labels, names, regions = {}, {}, {}
    monthly = defaultdict(Counter)
    observed = defaultdict(set)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        if next(rows, None) != HEADER:
            raise ValueError("expected the NHS England diagnostic centre header")
        for line, row in enumerate(rows, 2):
            if len(row) != len(HEADER):
                raise ValueError(f"malformed centre row at line {line}")
            code, name, raw, label, month, count = row[3:]
            region = row[0]
            if (not re.fullmatch("[0-9A-Z]{5}", code) or not region.strip() or not name.strip() or not label.strip()
                    or not re.fullmatch("[1-9][0-9]*", raw) or not re.fullmatch("[1-9][0-9]*", count)
                    or month not in months):
                raise ValueError(f"unexpected centre, category, month or count at line {line}")
            key = int(raw)
            label = label.casefold()
            if (labels.setdefault(key, label) != label or names.setdefault(code, name) != name
                    or regions.setdefault(code, region) != region):
                raise ValueError(f"inconsistent centre, region or category at line {line}")
            if key in monthly[code, month]:
                raise ValueError(f"duplicate centre, category and month at line {line}")
            monthly[code, month][key] = int(count)
            observed[month].add(key)
    if not labels or any(observed[m] != labels.keys() for m in months):
        raise ValueError("expected every reporting category nationally in each month")
    return Activity(labels, names, regions, dict(monthly))


def compare(previous: dict[str, Counter], target: dict[str, Counter], cuts: tuple[int, ...] = CUTS,
            *, regions: dict[str, str] | None = None) -> dict:
    """Compare national, held-out and local selections, using only earlier activity to rank."""
    if not target:
        raise ValueError("no centres to score")
    pooled = sum(previous.values(), Counter())
    national = sorted(pooled, key=lambda k: (-pooled[k], k))
    regional = defaultdict(Counter)
    if regions is not None:
        if not (previous.keys() | target.keys()) <= regions.keys():
            raise ValueError("missing region for a diagnostic centre")
        for centre, counts in previous.items():
            regional[regions[centre]].update(counts)
    orders = {}
    for centre in target:
        own = previous.get(centre, Counter())
        rest = pooled - own
        orders[centre] = {
            "national": national,
            "elsewhere": sorted(rest, key=lambda k: (-rest[k], k)),
            "local": sorted(pooled, key=lambda k: (-own[k], -rest[k], k)),
        }
        if regions is not None:
            outside = pooled - regional[regions[centre]]
            orders[centre]["outside_region"] = sorted(outside, key=lambda k: (-outside[k], k))
        if not cuts or min(cuts) < 1 or any(len(order) < max(cuts) for order in orders[centre].values()):
            raise ValueError("rank cuts must fit the remaining centres")
    volume = sum(row.total() for row in target.values())

    def score(n: int) -> dict:
        result = {}
        hits = {}
        reference = set(national[:n])
        for rule in next(iter(orders.values())):
            selected = {c: set(order[rule][:n]) for c, order in orders.items()}
            counts = {c: sum(target[c][key] for key in keys) for c, keys in selected.items()}
            shares = [100 * count / target[c].total() for c, count in counts.items()]
            result[rule] = {
                "count": sum(counts.values()), "percent": 100 * sum(counts.values()) / volume,
                "distinct_across_centres": len(set.union(*selected.values())),
                "different_from_national": sum(keys != reference for keys in selected.values()),
                "median_percent": median(shares), "minimum_percent": min(shares),
                "below_half": sum(v < 50 for v in shares), "no_hits": shares.count(0),
            }
            hits[rule] = counts
        result["improved_locally"] = sum(hits["local"][c] > hits["elsewhere"][c] for c in target)
        result["worse_locally"] = sum(hits["local"][c] < hits["elsewhere"][c] for c in target)
        return result

    return {"centres": len(target), "count": volume, "cuts": {str(n): score(n) for n in cuts}}


def analyse(directory: Path) -> dict:
    earlier = read(releases.CDC_2025.checked(directory), BASELINE)
    later = read(releases.CDC_2026.checked(directory), FOLLOW_UP)
    if earlier.labels != later.labels:
        raise ValueError("reporting categories changed between releases")
    shared = earlier.names.keys() & later.names.keys()
    if any(earlier.regions[c] != later.regions[c] for c in shared):
        raise ValueError("a centre changed region between releases")
    regions = earlier.regions | later.regions
    previous = earlier.period(BASELINE)
    # The final baseline data were posted in June. Score only later whole months.
    months = FOLLOW_UP[3:]
    scored = later.period(months)
    full = later.complete(months)
    unchanged = {c for c in full & earlier.complete(BASELINE)
                 if earlier.names[c].casefold() == later.names[c].casefold()}
    return {
        "scope": "CDC-funded activity by broad category. No individual tests, clinical meanings or OCT coverage.",
        "sha256": {asset.filename: asset.sha256 for asset in releases.GROUPS["centres"]},
        "baseline": earlier.profile(BASELINE),
        "follow_up": later.profile(FOLLOW_UP),
        "scored": later.profile(months),
        "new_centre_codes": len(scored.keys() - previous.keys()),
        "missing_centre_codes": len(previous.keys() - scored.keys()),
        "all": compare(previous, scored, regions=regions),
        "retrospective_april_to_october": compare(previous, later.period(FOLLOW_UP), regions=regions),
        "unchanged_code_and_name_every_month": compare(previous, {c: scored[c] for c in unchanged}),
        "every_scored_month_at_least_10000_in_total": compare(
            previous, {c: scored[c] for c in full if scored[c].total() >= 10000}
        ),
    }
