# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Aggregate mental health recording. Never export keys or count code totals as people."""

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from . import etos, gps, providers, releases, settings
from .providers import ZERO, Band

SHA256 = "4a7a6b3f7bd3e818a93c5963eeb127ba8b8074d2a0ace810b370400b071a6b8d"
YEARS = range(2016, 2026)
# Sheet, title, years, SNOMED section header and last data row.
FIELDS = {
    "primary": (3, "Primary Diagnoses", YEARS, 2237, 3439),
    "provisional": (4, "Provisional Diagnoses", range(2016, 2024), 2293, 2508),
    "presenting": (5, "Presenting Complaint", range(2024, 2026), 2294, 2509),
    "secondary": (6, "Secondary Diagnosis", YEARS, 4376, 9068),
}
PEOPLE = {
    "primary": (45, "with a primary diagnosis recorded"),
    "provisional": (44, "with a provisional diagnosis recorded"),
    "presenting": (47, "with a presenting complaint recorded"),
    "secondary": (46, "with a secondary diagnosis recorded"),
}
SUPPRESSED = Band(1, 4)
Counts = dict[str, Band]
Series = dict[str, dict[int, Counts]]


def rows(book: ZipFile, sheet: int) -> dict[int, ET.Element]:
    xml = ET.fromstring(book.read(f"xl/worksheets/sheet{sheet}.xml"))
    result = {}
    for row in xml.findall("{*}sheetData/{*}row"):
        number = int(row.get("r", ""))
        if number <= 0 or number in result:
            raise ValueError("invalid or repeated MHSDS row")
        result[number] = row
    return result


def values(row: ET.Element, columns: str, strings: ET.Element) -> list[str | int]:
    """Only selected cells. Ignore display text and never trust calculated percentages."""
    wanted = set(columns)
    cells = [c for c in row.findall("{*}c") if c.get("r", "").rstrip("0123456789") in wanted]
    if [c.get("r") for c in cells] != [k + row.get("r", "") for k in columns]:
        raise ValueError("missing or repeated MHSDS cell")
    result = []
    for cell in cells:
        raw = cell.findtext("{*}v", "")
        if (cell.find("{*}f") is not None or len(cell.findall("{*}v")) != 1
                or not re.fullmatch("0|[1-9][0-9]{0,14}", raw)):
            raise ValueError("expected literal MHSDS integers of at most 15 digits or shared text")
        n = int(raw)
        if cell.get("t", "n") == "n":
            result.append(n)
        elif (cell.get("t") == "s" and n < len(strings) and len(strings[n]) == 1
              and strings[n].find("{*}t") is not None):
            result.append(strings[n].findtext("{*}t", ""))
        else:
            raise ValueError("unexpected MHSDS cell type")
    return result


def headings(years: range) -> list[str]:
    return [f"{y}-{(y + 1) % 100:02d}" for y in years]


def recording(table: dict[int, ET.Element], strings: ET.Element) -> dict:
    """Use only Table 1's counts of people in contact and diagnoses recorded *in* that year."""
    cols = "BCDEFGHIJK"
    if values(table[10], cols, strings) != headings(YEARS):
        raise ValueError("unexpected years for MHSDS contact counts")
    for n, title in ((31, "People in contact with services in each year with a diagnosis recorded in the year"),
                     (33, "Total People in contact with services"), (35, "with all diagnosis records included:"),
                     (36, "with any diagnosis recorded"), (42, "with unknown diagnosis records excluded:"),
                     (43, "with any diagnosis recorded"), *PEOPLE.values()):
        if values(table[n], "A", strings) != [title]:
            raise ValueError("unexpected MHSDS count definition")
    series = (values(table[n], cols, strings) for n in (33, 36, 43))
    result = {}
    for year, contact, any_code, known in zip(YEARS, *series, strict=True):
        if (not all(isinstance(v, int) for v in (contact, any_code, known))
                or not 0 <= known <= any_code <= contact or not contact):
            raise ValueError("inconsistent MHSDS contact counts")
        result[str(year)] = {
            "people_in_contact": contact, "diagnosis_in_year": any_code,
            "excluding_unknown": known, "percent": 100 * any_code / contact,
            "percent_excluding_unknown": 100 * known / contact,
            "by_field_excluding_unknown": {},
        }
    for name, (n, _) in PEOPLE.items():
        for year, people in zip(YEARS, values(table[n], cols, strings), strict=True):
            if year not in FIELDS[name][2]:
                if people != "-":
                    raise ValueError("unexpected MHSDS field outside its reporting period")
            elif type(people) is int and 0 < people <= result[str(year)]["people_in_contact"]:
                result[str(year)]["by_field_excluding_unknown"][name] = people
            else:
                raise ValueError("invalid MHSDS field denominator")
    return result


def count(x: str | int) -> Band:
    if x == "*":
        return SUPPRESSED
    if type(x) is not int or x < 0 or x % 5:
        raise ValueError("expected MHSDS suppression, zero or a count rounded to five")
    return Band(max(5, x - 2), x + 2) if x else ZERO


def field(table: dict[int, ET.Element], strings: ET.Element, title: str, years: range,
          header: int, last: int) -> dict[int, Counts]:
    columns = "A" + "CDEFGHIJKL"[:len(years)]
    if (values(table[13], columns, strings) != [title, *headings(years)]
            or values(table[header], columns, strings) != ["SNOMED", *([0] * len(years))]):
        raise ValueError("unexpected MHSDS field, years or code scheme")
    if any(n > last and (r.find(".//{*}v") is not None or r.find(".//{*}f") is not None)
           for n, r in table.items()):
        raise ValueError("unexpected data after MHSDS section")
    result = {year: {} for year in years}
    seen = set()
    for i in range(header + 1, last + 1):
        raw, *counts = values(table[i], columns, strings)
        key = str(raw)
        gps.partition(key)
        if key in seen:
            raise ValueError("repeated MHSDS concept identifier within a field")
        seen.add(key)
        for year, x in zip(years, counts, strict=True):
            band = count(x)
            if band != ZERO:
                result[year][key] = band
    return result


def checked(path: Path) -> tuple[dict, Series]:
    if releases.digest(releases.regular(path.expanduser())) != SHA256:
        raise ValueError("expected the unchanged November 2026 MHSDS workbook")
    try:
        with ZipFile(path.expanduser()) as book:
            names = ET.fromstring(book.read("xl/workbook.xml")).findall("{*}sheets/{*}sheet")
            if [r.get("name") for r in names] != [
                    "Title sheet", "Table 1", "Table 2", "Table 3a", "Table 3b", "Table 4", "Table 5"]:
                raise ValueError("unexpected MHSDS tables")
            strings = ET.fromstring(book.read("xl/sharedStrings.xml"))
            people = recording(rows(book, 2), strings)
            series = {name: field(rows(book, sheet), strings, *spec) for name, (sheet, *spec) in FIELDS.items()}
            return people, series
    except (KeyError, ET.ParseError, BadZipFile) as exc:
        raise ValueError("invalid or incomplete MHSDS workbook") from exc


def share(counts: Counts, selected: set[str]) -> dict:
    hits = sum((v for k, v in counts.items() if k in selected), ZERO)
    misses = sum((v for k, v in counts.items() if k not in selected), ZERO)
    return {
        "matched_identifiers": len(counts.keys() & selected),
        "matched_lower": hits.low, "matched_upper": hits.high,
        "percent_lower": 100 * hits.low / (hits.low + misses.high) if counts else None,
        "percent_upper": 100 * hits.high / (hits.high + misses.low) if counts else None,
    }


def profile(counts: Counts, earlier: Counts | None, field_people: int) -> dict:
    total = sum(counts.values(), ZERO)
    largest = max(counts.values(), key=lambda n: n.low, default=ZERO)
    if largest.low > field_people:
        raise ValueError("MHSDS row exceeds the all-scheme field denominator")
    # Distinct people could overlap completely between rows or be disjoint.
    return {
        "positive_identifiers": len(counts), "suppressed": sum(n == SUPPRESSED for n in counts.values()),
        "pairs_lower": total.low, "pairs_upper": total.high,
        "field_people_percent_lower": 100 * largest.low / field_people,
        "field_people_percent_upper": 100 * min(field_people, total.high) / field_people,
        "largest_percent_lower": 100 * largest.low / (largest.low + total.high - largest.high) if counts else None,
        "largest_percent_upper": 100 * largest.high / (largest.high + total.low - largest.low) if counts else None,
        "prior_year_same_field": share(counts, set(earlier)) if earlier is not None else None,
    }


def priorities(series: Series, year: int, *, include_suppressed: bool) -> set[str]:
    """A retrospective test only. A retired field cannot supply the replacement field's history."""
    return {key for years in series.values() if year in years
            for key, n in years.get(year - 1, {}).items() if include_suppressed or n != SUPPRESSED}


def thresholds(order: list[str], fields: dict[str, Counts], target: settings.Period) -> dict:
    """Require 95% in each group separately. Keep the 15 original denominators."""
    groups = target.groups(True)
    exact = {k: v for k, v in groups.items() if k not in target.suffixes}
    base = settings.thresholds(order, exact)["95"]["rank"]
    positions = {key: i for i, key in enumerate(order, 1)}

    def limits(counts: Counts) -> dict:
        steps = sorted((positions[k], n) for k, n in counts.items() if k in positions)
        a, b = providers.prefix_bounds(steps, sum(counts.values(), ZERO), 95)
        return {"first_not_ruled_out": a, "sufficient": b}

    # A single fixed order. Vary scored GP counts as well as MHSDS cells.
    gp = {name: limits({k: SUPPRESSED if n == 2.5 else Band(n - 5, n + 5) for k, n in counts.items()})
          for name, counts in target.suffixes.items()}
    mh = {name: limits(counts) for name, counts in fields.items()}

    def overall(bound: str) -> int | None:
        ranks = [base, *(v[bound] for v in gp.values()), *(v[bound] for v in mh.values())]
        return max(ranks) if all(ranks) else None

    return {
        "emergency_and_medicines": base, "gp_groups": gp, "mental_health": mh,
        "all_first_not_ruled_out": overall("first_not_ruled_out"), "all_sufficient": overall("sufficient"),
    }


def compare(year: int, series: Series, previous: settings.Period, target: settings.Period,
            places: int = 20000, *, books: dict[etos.Edition, etos.Tables] | None = None,
            data: providers.Providers | None = None) -> dict:
    balanced = settings.full_order(previous.groups(True))
    gp = [row.identifier for row in previous.gp]
    fields = {k: v[year] for k, v in series.items() if year in v}
    if not fields or not all(fields.values()) or not 0 < places <= min(len(gp), len(balanced)):
        raise ValueError("need positive mental health fields and a budget within both earlier rankings")
    fixed = set(balanced[:places])

    def scores(selected):
        return {k: share(counts, selected) for k, counts in fields.items()}

    result = {
        "places": places, "gp_frequency": scores(set(gp[:places])),
        "balanced": scores(fixed), "all_earlier_keys": scores(set(balanced)),
        "balanced_95": thresholds(balanced, fields, target),
        "balanced_without_largest": {},
    }
    for name, counts in fields.items():
        largest = min(counts, key=lambda key: (-counts[key].low, key))
        result["balanced_without_largest"][name] = share({k: n for k, n in counts.items() if k != largest}, fixed)

    def prioritised(keys: set[str], *, local: bool = False) -> dict:
        if len(keys) > places:
            raise ValueError("mental health priority exceeds budget")
        order = providers.prioritise(keys, balanced)
        selected = set(order[:places])
        report = {
            "priority": len(keys), "absent_from_earlier_keys": len(keys.difference(balanced)),
            "changed_places": len(selected - fixed), "mental_health": scores(selected),
            "thresholds_95": thresholds(order, fields, target),
        }
        if local:
            if data is None:
                raise ValueError("missing A&E provider data")
            report["other_settings"] = providers.score(data, target, selected)
        else:
            report["other_settings"] = {"national": target.score(selected)}
        return report

    rounded = priorities(series, year, include_suppressed=False)
    result["prior_rounded_only"] = prioritised(rounded)
    result["prior_all_positive"] = prioritised(priorities(series, year, include_suppressed=True))
    for edition, tables in (books or {}).items():
        if edition.first_year <= year:
            dated = etos.dated_identifiers(year, tables)
            emergency = set().union(*(keys for keys, _ in dated.values()))
            result.setdefault("etos", {})[edition.version] = {
                "etos_only": prioritised(emergency, local=True),
                "etos_and_prior_rounded": prioritised(emergency | rounded, local=True),
            }
    return result


def analyse(directory: Path, path: Path, gps_file: Path | None = None, paths: list[Path] | None = None) -> dict:
    people, series = checked(path)
    books = etos.checked_books(paths) if paths is not None else {}
    assets = list(releases.SETTINGS)
    if books:
        assets.extend(a for y, a in releases.PROVIDERS.items() if any(b.first_year <= y for b in books))
    files = {a: a.checked(directory) for a in assets}
    result = {
        "measure": "People in Table 1. Separate person-identifier pairs per SNOMED field elsewhere. No clinical claim.",
        "periods": "Year starting April. Same-field priorities from Y-1 are retrospective, published November 2026.",
        "mhsds_sha256": SHA256, "sha256": {asset.filename: asset.sha256 for asset in files},
        "etos_sha256": {b.version: b.sha256 for b in books},
        "recording_all_schemes": people,
        "reported_snomed": {
            name: {str(y): profile(counts, years.get(y - 1), people[str(y)]["by_field_excluding_unknown"][name])
                   for y, counts in years.items()}
            for name, years in series.items()
        },
        "holdouts": {},
    }
    for y, previous, target, _, _ in settings.holdouts(files):
        provider_file = files.get(releases.PROVIDERS[y])
        data = providers.read(provider_file, y, target.fields) if provider_file else None
        result["holdouts"][str(y)] = compare(y, series, previous, target, books=books, data=data)
    if gps_file is not None:
        index = gps.checked_index(gps_file.expanduser())
        present = set(index)
        active = {i for i, state in index.items() if state == "active"}
        result["gps"] = {
            "version": gps.VERSION, "sha256": gps.SHA256,
            "present_2025_26": {k: share(v[2025], present) for k, v in series.items() if 2025 in v},
            "active_2025_26": {k: share(v[2025], active) for k, v in series.items() if 2025 in v},
        }
    return result
