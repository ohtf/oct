# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1: field completeness in published CSDS aggregates. No individual records, codes or provider results."""

import csv
import re
from collections.abc import Iterator
from dataclasses import dataclass
from io import TextIOWrapper
from pathlib import Path
from typing import TextIO
from zipfile import BadZipFile, ZipFile

from . import releases
from .providers import ZERO, Band

QUALITY = ("ReportingPeriodStartDate ReportingPeriodEndDate Org_Code DataTable UID DataItem "
           "Valid Default Invalid Missing Denominator").split()
CORE = ("REPORTING_PERIOD_START REPORTING_PERIOD_END ORG_CODE ORG_NAME ORG_LEVEL DIMENSION COUNT_OF "
        "MEASURE MEASURE_DESC MEASURE_2 MEASURE_2_DESC MEASURE_VALUE MEASURE_VALUE_0_18 "
        "MEASURE_VALUE_19_64 MEASURE_VALUE_65_PLUS").split()
FIELDS = {
    "C202040": ("procedure_scheme", "PROCEDURE SCHEME IN USE (COMMUNITY CARE)"),
    "C202050": ("procedure", "CODED PROCEDURE (CLINICAL TERMINOLOGY)"),
    "C202060": ("finding_scheme", "FINDING SCHEME IN USE (COMMUNITY CARE)"),
    "C202070": ("finding", "CODED FINDING (CODED CLINICAL ENTRY)"),
    "C202080": ("observation_scheme", "OBSERVATION SCHEME IN USE (COMMUNITY CARE)"),
    "C202090": ("observation", "CODED OBSERVATION (CLINICAL TERMINOLOGY)"),
    "C202100": ("value", "OBSERVATION VALUE"),
    "C202110": ("unit", "UCUM UNIT OF MEASUREMENT"),
}
CODES = ("procedure", "finding", "observation")
FLAGS = {"All": "Organisation Submission", "CYP202": "CYP202 Table Submission"}


def published(raw: str) -> int:
    if not re.fullmatch(r"0|5|[1-9][0-9]*[05]", raw):
        raise ValueError("expected a CSDS count rounded to five")
    return int(raw)


def band(n: int) -> Band:
    if n == 0:
        return ZERO
    return Band(1 if n == 5 else n - 2, n + 2)


def rows(stream: TextIO, header: list[str], year: int) -> Iterator[list[str]]:
    data = csv.reader(stream, strict=True)
    if next(data, None) != header:
        raise ValueError("unexpected CSDS header")
    period = [f"{year}-09-01", f"{year}-09-30"]
    for i, r in enumerate(data, 2):
        if len(r) != len(header) or r[:2] != period:
            raise ValueError(f"unexpected CSDS period or width at line {i}")
        yield r


def activity(path: Path, year: int) -> tuple[int, dict[str, int]]:
    """Keep provider and all-submitter totals separate. Other geographies overlap these."""
    counts = {}
    try:
        with ZipFile(path) as book:
            name = f"csds-sep{year % 100}-exp-core-data.csv"
            if book.namelist() != [name]:
                raise ValueError("unexpected CSDS archive members")
            with book.open(name) as raw, TextIOWrapper(raw, encoding="utf-8-sig", newline="") as stream:
                for r in rows(stream, CORE, year):
                    if r[5] != "TotalCareActivities" or r[4] not in ("All Submitters", "Provider"):
                        continue
                    org = r[2]
                    if (not re.fullmatch("[A-Z0-9]{3,6}", org) or org in counts
                            or (org == "ALL") != (r[4] == "All Submitters")
                            or r[6:11] != ["CareActivities", "", "", "", ""] or not r[11].endswith(".0")):
                        raise ValueError("invalid or repeated CSDS activity total")
                    counts[org] = published(r[11][:-2])
    except BadZipFile as exc:
        raise ValueError("invalid CSDS core archive") from exc
    if not counts.get("ALL") or min(counts.values()) <= 0 or len(counts) < 2:
        raise ValueError("missing CSDS activity totals")
    return counts.pop("ALL"), counts


@dataclass(frozen=True)
class Margin:
    valid: int
    missing: int
    total: int

    def bounds(self, n: int) -> Band:
        # In these releases both Invalid and Default are zero for every selected field.
        v, m = band(self.valid), band(self.missing)
        return Band(max(v.low, n - m.high), min(v.high, n - m.low))


def quality(path: Path, year: int, totals: dict[str, int]) -> tuple[int, list[dict[str, Margin]]]:
    flags = {key: {} for key in FLAGS}
    tables = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for _, _, org, table, uid, item, valid, default, invalid, missing, total in rows(stream, QUALITY, year):
            if uid not in FLAGS and uid not in FIELDS:
                continue
            if (not re.fullmatch("[A-Z0-9]{3,6}", org) or org == "ALL" or default != "0" or invalid != "0"
                    or table != ("All" if uid == "All" else "CYP202 Care Activity")):
                raise ValueError("unexpected CSDS provider, table, default or invalid count")
            if uid in flags:
                if (org in flags[uid] or item != FLAGS[uid] or total != "1"
                        or (valid, missing) not in (("0", "1"), ("1", "0"))):
                    raise ValueError("invalid or repeated CSDS submission indicator")
                flags[uid][org] = valid == "1"
            else:
                key, label = FIELDS[uid]
                fields = tables.setdefault(org, {})
                if key in fields or label != item:
                    raise ValueError("repeated or unexpected CSDS field")
                fields[key] = Margin(published(valid), published(missing), published(total))
    submitters = {k for k, yes in flags["All"].items() if yes}
    active = {k for k, yes in flags["CYP202"].items() if yes}
    if (submitters != tables.keys() or submitters != flags["CYP202"].keys() or active != totals.keys()
            or any(len(fields) != len(FIELDS) or any(
                row.total != totals.get(org, 0) or (not row.total and (row.valid or row.missing))
                for row in fields.values()) for org, fields in tables.items())):
        raise ValueError("incomplete CSDS submissions or inconsistent activity denominators")
    return len(submitters), [fields for org, fields in tables.items() if org in active]


def measures(n: int, fields: dict[str, Band]) -> dict[str, Band]:
    """Extremes for each measure separately, conditional on one provider's activity count."""
    def together(*keys: str) -> Band:
        lower = sum(fields[k].low for k in keys) - (len(keys) - 1) * n
        return Band(max(0, lower), min(fields[k].high for k in keys))

    lo = sorted(fields[k].low for k in CODES)
    hi = sorted(fields[k].high for k in CODES)
    o, v, u = (fields[k] for k in ("observation", "value", "unit"))
    return {
        **fields,
        **{f"{k}_with_scheme": together(k, k + "_scheme") for k in CODES},
        "any_coded_field": Band(max(lo), min(n, sum(hi))),
        # After the first code, an activity can have at most two extra codes.
        # Overlap of even a single pair can require more activities than that.
        "multiple_coded_fields": Band(max(0, (sum(lo) - n + 1) // 2, lo[1] + lo[2] - n),
                                      min(n, sum(hi) // 2, hi[0] + hi[1])),
        "observation_value_unit": together("observation", "value", "unit"),
        "observation_scheme_value_unit": together("observation", "observation_scheme", "value", "unit"),
        "observation_lacking_value_or_unit": Band(max(0, o.low - min(v.high, u.high)),
                                                 min(o.high, 2 * n - v.low - u.low)),
    }


Options = dict[int, dict[str, Band]]


def options(fields: dict[str, Margin]) -> Options:
    total = band(next(iter(fields.values())).total)
    possible = {}
    for n in range(total.low, total.high + 1):
        bounds = {k: row.bounds(n) for k, row in fields.items()}
        if all(a.low <= a.high for a in bounds.values()):
            possible[n] = measures(n, bounds)
    if not possible:
        raise ValueError("no common CSDS activity count fits the reported fields")
    return possible


def aggregate(sites: list[Options], total: Band, key: str) -> dict:
    """Keep extreme sums by feasible subtotal. Never identify providers or reconstruct a record."""
    # The quality file counts submitted records. The core table counts distinct
    # activity identifiers. Also report bounds without assuming the same total.
    independent_low = sum(min(v[key].low for v in site.values()) for site in sites)
    independent_high = sum(max(v[key].high for v in site.values()) for site in sites)
    low = sum(min(site) for site in sites)
    high = sum(max(site) for site in sites)
    states = {0: (0, 0)}
    for site in sites:
        low -= min(site)
        high -= max(site)
        next_states = {}
        for n, values in site.items():
            value = values[key]
            for previous, (a, b) in states.items():
                count = n + previous
                if count + high < total.low or count + low > total.high:
                    continue
                x, y = next_states.get(count, (count, 0))
                next_states[count] = min(x, a + value.low), max(y, b + value.high)
        states = next_states
    if not states:
        raise ValueError("CSDS provider counts cannot give the reported all-submitter total")
    return {
        "quality_only_lower": independent_low, "quality_only_upper": independent_high,
        "lower": min(a for a, _ in states.values()),
        "upper": max(b for _, b in states.values()),
        "percent_lower": min(100 * a / n for n, (a, _) in states.items()),
        "percent_upper": max(100 * b / n for n, (_, b) in states.items()),
    }


def compare(year: int, dq: Path, core: Path) -> dict:
    total, totals = activity(core, year)
    submitted, tables = quality(dq, year, totals)
    sites = [options(fields) for fields in tables]
    large = [fields for fields, site in zip(tables, sites, strict=True) if min(site) >= 10000]
    results = {key: aggregate(sites, band(total), key) for key in next(iter(sites[0].values()))}
    for key in tables[0]:
        results[key].update({
            "sum_of_displayed_valid": sum(fields[key].valid for fields in tables),
            "providers_with_zero": sum(fields[key].valid == 0 for fields in tables),
            "large_providers_with_zero": sum(fields[key].valid == 0 for fields in large),
        })
    return {
        "submitting_providers": submitted, "activity_providers": len(tables),
        "providers_with_at_least_10000_activities": len(large),
        "all_submitters_displayed": total, "sum_of_displayed_provider_totals": sum(totals.values()),
        "quality_only_total_lower": sum(min(site) for site in sites),
        "quality_only_total_upper": sum(max(site) for site in sites),
        "measures": results,
    }


def analyse(directory: Path) -> dict:
    files = {a: a.checked(directory) for a in releases.GROUPS["community"]}
    return {
        "measure": "September CYP202 fields marked valid. No inference of scheme, identifier or clinical suitability.",
        "assumption": "Core and quality activity totals coincide before rounding, except in quality_only bounds.",
        "sha256": {a.filename: a.sha256 for a in files},
        "september": {str(y): compare(y, files[dq], files[core]) for y, (dq, core) in releases.CSDS.items()},
    }
