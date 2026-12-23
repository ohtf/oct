# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Test exact identifier transfer between English GP and emergency recording.

Use national counts only. Discard descriptions unless explicitly checking
wording in memory. Never export a key, display or suggestion for authoring.
"""

import csv
import re
from collections import defaultdict
from collections.abc import Callable, Set
from dataclasses import dataclass
from pathlib import Path

from . import gps, releases, usage

HEADER = ["REPORTING_PERIOD", "MEASURE_GROUP", "MEASURE_TYPE", "MEASURE", "MEASURE_VALUE"]
FIELDS = ("Chief Complaint", "First Diagnosis Code", "Secondary Diagnosis Code",
          "Investigation", "Treatment Code")
CUTS = (1000, 5000, 10000, 20000, 50000)


@dataclass(frozen=True)
class Field:
    counts: dict[str, int]
    total: int
    invalid: int
    not_submitted: int | None

    @property
    def coded(self) -> int:
        return self.total - self.invalid - (self.not_submitted or 0)

    def subset(self, keys: Set[str]) -> dict:
        members = self.counts.keys() & keys
        volume = sum(self.counts[key] for key in members)
        return {
            "identifiers": len(members),
            "count": volume,
            "percent_of_coded": 100 * volume / self.coded,
            "percent_of_field_total": 100 * volume / self.total,
        }

    def profile(self) -> dict:
        return {
            "identifiers": len(self.counts),
            "total": self.total,
            "invalid": self.invalid,
            "not_submitted": self.not_submitted,
            "coded": self.coded,
            "coded_percent": 100 * self.coded / self.total,
        }


def field(name: str, values: dict[str, int]) -> Field:
    expected = {"total", "invalid"}
    if name != "Secondary Diagnosis Code":
        expected.add("not submitted")
    counts = {key: count for key, count in values.items() if key.isdigit()}
    if not counts or values.keys() - counts.keys() != expected:
        raise ValueError(f"incomplete emergency counts for {name}")
    result = Field(counts, values["total"], values["invalid"], values.get("not submitted"))
    if result.coded != sum(counts.values()) or result.coded <= 0:
        raise ValueError(f"emergency counts do not reconcile for {name}")
    return result


def row_key(name: str, text: str) -> str:
    # The CSV wraps the full identifier in final parentheses, even when the
    # display itself includes numbers or nested parentheses. Never parse as float.
    match = re.search(r"\(([1-9][0-9]{5,17})\)\Z", text)
    if match:
        gps.partition(match[1])
        return match[1]
    normal = " ".join(text.replace("_", " ").lower().split()).replace("( ", "(").replace(" )", ")")
    for label in ("invalid", "not submitted", name.lower() + " total"):
        if normal == f"{label} ({label})":
            return "total" if label.endswith(" total") else label
    raise ValueError("unexpected emergency identifier or summary row")


def read_annual(path: Path, years: range, *,
                display: Callable[[int, str, str, str], None] | None = None) -> dict[int, dict[str, Field]]:
    periods = {f"{year}/{(year + 1) % 100:02}": year for year in years}
    values = defaultdict(dict)
    with path.open(encoding="cp1252", newline="") as stream:
        records = csv.reader(stream, strict=True)
        header = next(records, None)
        if header not in (HEADER, HEADER + [""] * 3):
            raise ValueError("expected the NHS emergency open data header")
        for line, row in enumerate(records, 2):
            if len(row) != len(header) or any(row[5:]):
                raise ValueError(f"malformed emergency row at line {line}")
            period, name, text, measure, value = row[:5]
            if name not in FIELDS or measure.casefold() != "attendances" or period not in periods:
                continue
            key = row_key(name, text)
            counts = values[period, name]
            if key in counts or not re.fullmatch(r"0|[1-9][0-9]*|[1-9][0-9]{0,2}(,[0-9]{3})+", value):
                raise ValueError(f"invalid or repeated emergency count at line {line}")
            counts[key] = int(value.replace(",", ""))
            if display and key.isdigit():
                display(periods[period], name, key, text)
    result = {}
    for period, year in periods.items():
        annual = {name: field(name, values[period, name]) for name in FIELDS}
        if annual["Chief Complaint"].total != annual["First Diagnosis Code"].total:
            raise ValueError(f"attendance totals disagree in {period}")
        result[year] = annual
    return result


def compare(previous: list[usage.Addition], target: list[usage.Addition],
            earlier: dict[str, Field], later: dict[str, Field], cuts: tuple[int, ...] = CUTS) -> dict:
    if not cuts or min(cuts) <= 0 or max(cuts) > len(previous):
        raise ValueError("rank cuts must fit the earlier GP file")
    gp = usage.by_suffix(previous)
    overall = {row.identifier: row.estimate for row in previous}
    emergency = {name: item.counts for name, item in earlier.items()}
    orders = {
        "gp_frequency": list(overall),
        "gp_balanced": usage.balanced_order(gp, max(cuts)),
        "joint_overall": usage.balanced_order({"GP": overall, **emergency}, max(cuts)),
        "joint_balanced": usage.balanced_order({**gp, **emergency}, max(cuts)),
    }
    all_gp = set(orders["gp_frequency"])
    all_prior = all_gp.union(*(item.counts for item in earlier.values()))
    suffixes = usage.by_suffix(target)
    total = usage.Volume.from_rows(target)

    def score(selected: set[str], top: set[str], balanced: set[str]) -> dict:
        return {
            "places": len(selected),
            "different_from_gp_top": len(selected - top),
            "different_from_gp_balanced": len(selected - balanced),
            "absent_from_earlier_gp": len(selected - all_gp),
            "gp": total.subset(row for row in target if row.identifier in selected),
            "gp_percent_by_suffix": usage.suffix_shares(suffixes, selected),
            "emergency": {name: item.subset(selected) for name, item in later.items()},
        }

    def evaluate(k: int) -> dict:
        sets = {name: set(keys[:k]) for name, keys in orders.items()}
        return {name: score(keys, sets["gp_frequency"], sets["gp_balanced"]) for name, keys in sets.items()}

    return {
        "earlier_gp_identifiers": len(all_gp),
        "earlier_distinct_identifiers": len(all_prior),
        "earlier_fields": {name: item.profile() for name, item in earlier.items()},
        "target_gp_estimated_additions": total.estimate,
        "target_fields": {
            name: {
                **item.profile(),
                "in_earlier_gp": item.subset(all_gp),
                "in_earlier_same_field": item.subset(earlier[name].counts.keys()),
                "in_any_earlier_group": item.subset(all_prior),
            }
            for name, item in later.items()
        },
        "cuts": {str(k): evaluate(k) for k in cuts},
    }


def years(earlier: Path, later: Path) -> dict[int, dict[str, Field]]:
    baseline = read_annual(earlier, range(2020, 2024))
    target = read_annual(later, range(2020, 2026))
    if any(target[y] != fields for y, fields in baseline.items()):
        raise ValueError("repeated annual emergency counts differ between releases")
    return {**target, **baseline}


def analyse(directory: Path, gps_file: Path | None = None) -> dict:
    target = years(releases.ECDS_2023.checked(directory), releases.ECDS_2025.checked(directory))
    assets = dict(zip(target, releases.GP_SERIES[1:], strict=True))
    result = {
        "measure": "exact identifiers only; no OCT coverage, clinical equivalence or new meanings inferred",
        "unit": "GP additions (suppressed = 2.5); separate unplanned emergency field counts, not unique people",
        "periods": "start year, August for GP and April for emergency; two years from baseline to target",
        "sha256": {asset.filename: asset.sha256 for asset in releases.GROUPS["emergency"]},
        "holdouts": {},
    }
    for year in range(2020, 2024):
        previous = usage.read_usage(assets[year].checked(directory))
        later = usage.read_usage(assets[year + 2].checked(directory))
        result["holdouts"][str(year + 2)] = {
            "baseline": year, **compare(previous, later, target[year], target[year + 2]),
        }
    if gps_file is not None:
        index = gps.checked_index(gps_file.expanduser())
        active = {key for key, state in index.items() if state == "active"}
        result["gps"] = {
            "version": gps.VERSION, "sha256": gps.SHA256,
            "emergency_2025_26": {
                name: {"present": item.subset(index.keys()), "active": item.subset(active)}
                for name, item in target[2025].items()
            },
        }
    return result
