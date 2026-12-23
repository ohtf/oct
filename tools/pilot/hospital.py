# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Compare primary and all-position activity within each HES classification.

Use only the pinned national tables. Never write a row, description, identifier
or selection. Each measure has a separate denominator of published numbers.
"""

import csv
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from . import releases, usage

CUTS = (100, 500, 1000, 2000, 5000)
HEADERS = (
    ["UID", "CODE", "CATEGORY", "MEASURE", "MEASURE_VALUE"],
    ["UID", "Code", "Category", "Attribute", "Value"],
    ["UID", "Code", "Category", "Measure", "Measure Value"],
    ["UID", "Row_Code", "Category", "Attribute", "Value"],
)
FIELDS = {"diagnosis": "DIAG_4_01", "procedure": "OPERTN_4_01"}
MEASURES = {
    "FCE_SUM": "primary",
    "FCE_DAY_CASES": "day_cases",
    "FCE_DAY_CASES_SUM": "day_cases",
    "FCE_BED_DAYS": "bed_days",
    "FCE_BED_DAYS_SUM": "bed_days",
}
SHEETS = {
    "diagnosis": ("All Diagnoses 4 Character", "All diagnoses", "Main diagnosis"),
    "procedure": ("All Procedure 4 Character", "All procedures", "Main procedure"),
}
CATEGORY = re.compile(r"[A-Z][0-9]{2}\.[0-9A-Z]")
type Counts = dict[str, int | None]


def count(value: str) -> int | None:
    if value == "*":
        return None
    if not re.fullmatch(r"0|[1-9][0-9]*", value):
        raise ValueError("expected a non-negative hospital count or *")
    return int(value)


def primary(path: Path, kind: str) -> tuple[dict[str, Counts], int]:
    """Read the primary-position measures only. The earliest release omits the dot."""
    values = {key: {} for key in ("primary", "day_cases", "bed_days")}
    excluded = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        header = next(rows, None)
        if header not in HEADERS:
            raise ValueError("expected the NHS admitted patient care header")
        for line, row in enumerate(rows, 2):
            if len(row) != 5:
                raise ValueError(f"malformed hospital row at line {line}")
            _, key, field, attribute, raw = row
            metric = MEASURES.get(attribute.upper())
            if field != FIELDS[kind] or metric is None:
                continue
            if kind == "procedure" and key in ("-", "&"):
                excluded.add(key)
                continue
            if header == HEADERS[0] and len(key) == 4:
                key = key[:3] + "." + key[3:]
            if not CATEGORY.fullmatch(key) or key in values[metric]:
                raise ValueError(f"invalid or repeated hospital category at line {line}")
            values[metric][key] = count(raw)
    keys = values["primary"].keys()
    if not keys or any(measure.keys() != keys for measure in values.values()):
        raise ValueError("incomplete primary hospital measures")
    for key in keys:
        cases, total = values["day_cases"][key], values["primary"][key]
        if cases is not None and total is not None and cases > total:
            raise ValueError("day cases exceed finished episodes")
    return values, len(excluded)


def _cells(row: ET.Element, strings: list[str]) -> tuple[str, str, str]:
    """Read only category, all positions and main. No formulas or value coercion."""
    cells = {}
    for cell in row:
        column = cell.get("r", "").rstrip("0123456789")
        if column not in ("A", "H", "I"):
            continue
        if column in cells or cell.find("{*}f") is not None:
            raise ValueError("unexpected repeated or calculated hospital cell")
        raw = cell.findtext("{*}v", "")
        if cell.get("t") == "s":
            if not raw.isascii() or not raw.isdecimal() or int(raw) >= len(strings):
                raise ValueError("invalid hospital shared string index")
            raw = strings[int(raw)]
        elif cell.get("t", "n") != "n":
            raise ValueError("unexpected hospital cell type")
        cells[column] = raw
    return tuple(cells.get(column, "") for column in ("A", "H", "I"))


def positions(path: Path, kind: str) -> tuple[Counts, Counts, int]:
    """Read the sixth sheet of a verified release. Missing main counts stay absent."""
    title, all_heading, main_heading = SHEETS[kind]
    all_rows, main = {}, {}
    excluded = 0
    heading = False
    try:
        with ZipFile(path) as book:
            sheets = ET.fromstring(book.read("xl/workbook.xml")).findall("{*}sheets/{*}sheet")
            if len(sheets) < 6 or sheets[5].get("name") != title:
                raise ValueError("expected the four-character all-positions sheet")
            strings = ["".join(item.itertext()) for item in ET.fromstring(book.read("xl/sharedStrings.xml"))]
            with book.open("xl/worksheets/sheet6.xml") as data:
                for _, row in ET.iterparse(data):
                    if not row.tag.endswith("}row"):
                        continue
                    key, every, first = _cells(row, strings)
                    row.clear()
                    if not heading:
                        heading = (every, first) == (all_heading, main_heading)
                        continue
                    if not every and not first and not CATEGORY.fullmatch(key):
                        continue
                    if not CATEGORY.fullmatch(key):
                        if not key or first:
                            raise ValueError("unexpected row in the hospital workbook")
                        # Two known non-category rows have only an all-positions count.
                        count(every)
                        excluded += 1
                        continue
                    if key in all_rows:
                        raise ValueError("repeated hospital workbook category")
                    all_rows[key] = total = count(every)
                    if first:
                        main[key] = subtotal = count(first)
                        if total is not None and subtotal is not None and subtotal > total:
                            raise ValueError("main count exceeds the all-positions count")
    except (KeyError, BadZipFile, ET.ParseError) as exc:
        raise ValueError("invalid hospital workbook") from exc
    if not all_rows or not main:
        raise ValueError("missing hospital workbook headings or counts")
    return all_rows, main, excluded


def numeric(rows: Counts) -> dict[str, int]:
    return {key: value for key, value in rows.items() if value is not None}


def rank(rows: dict[str, int]) -> list[str]:
    return sorted(rows, key=lambda key: (-rows[key], key))


def profile(rows: Counts) -> dict:
    numbers = numeric(rows)
    return {
        "numeric": len(numbers), "suppressed": len(rows) - len(numbers),
        "zero": sum(value == 0 for value in numbers.values()), "count": sum(numbers.values()),
    }


@dataclass(frozen=True)
class Annual:
    measures: dict[str, dict[str, int]]
    summary: dict


def read(csv_path: Path, workbook: Path, kind: str, cuts: tuple[int, ...] = CUTS) -> Annual:
    values, excluded = primary(csv_path, kind)
    every, main, skipped = positions(workbook, kind)
    first = values["primary"]
    shared = first.keys() & main.keys()
    if not shared:
        raise ValueError("no shared categories between hospital tables")
    values["all_positions"] = every
    measures = {name: numeric(rows) for name, rows in values.items()}
    if any(sum(numbers.values()) <= 0 for numbers in measures.values()):
        raise ValueError("missing numeric hospital volume")
    a, b = rank(measures["primary"]), rank(numeric(main))
    return Annual(measures, {
        "measures": {name: profile(rows) for name, rows in values.items()},
        "excluded_csv_categories": excluded,
        "excluded_workbook_rows": skipped,
        "workbook_main": profile(main),
        "blank_main": len(every) - len(main),
        "all_positions_with_blank_main": sum(n for k, n in measures["all_positions"].items() if k not in main),
        "primary_cross_check": {
            "csv_only": len(first) - len(shared), "workbook_only": len(main) - len(shared),
            "shared": len(shared), "disagreements": sum(first[k] != main[k] for k in shared),
            "places_changed_using_workbook": {
                str(k): len(set(a[:k]) - set(b[:k])) for k in cuts if k <= min(len(a), len(b))
            },
        },
    })


def compare(earlier: Annual, later: Annual, cuts: tuple[int, ...] = CUTS) -> dict:
    """Compare earlier rankings against each later measure separately."""
    groups = {k: earlier.measures[k] for k in ("primary", "all_positions")}
    if not cuts or min(cuts) < 1 or max(cuts) > min(map(len, groups.values())):
        raise ValueError("rank cuts must fit both earlier hospital rankings")
    orders = {name: rank(numbers) for name, numbers in groups.items()}
    orders["balanced_positions"] = usage.balanced_order(groups, max(cuts))
    orders["balanced_measures"] = usage.balanced_order(earlier.measures, max(cuts))

    def score(selected: set[str]) -> dict:
        result = {}
        for name, numbers in later.measures.items():
            matched = selected & numbers.keys()
            hits = sum(numbers[k] for k in matched)
            result[name] = {"numeric_matches": len(matched), "count": hits, "percent": 100 * hits / sum(numbers.values())}
        return result

    def evaluate(n: int) -> dict:
        first = set(orders["primary"][:n])
        return {
            name: {
                "different_from_primary": len(set(keys[:n]) - first),
                "measures": score(set(keys[:n])),
            } for name, keys in orders.items()
        }

    return {
        "all_numeric_primary_categories": score(set(groups["primary"])),
        "cuts": {str(n): evaluate(n) for n in cuts},
    }


def analyse(directory: Path) -> dict:
    result = {
        "scope": "England, four-character hospital categories, published numbers only. No OCT coverage inferred.",
        "units": {
            "primary": "finished consultant episodes", "day_cases": "day case episodes",
            "bed_days": "days in finished episodes",
            "all_positions": {"diagnosis": "distinct episode-category pairs", "procedure": "occurrences"},
        },
        "sha256": {a.filename: a.sha256 for a in releases.GROUPS["hospital"]},
    }
    for kind, assets in releases.HOSPITAL.items():
        years = {
            year: read(table.checked(directory), book.checked(directory), kind)
            for year, (table, book) in assets.items()
        }
        result[kind] = {
            "profiles": {year: data.summary for year, data in years.items()},
            "holdouts": {
                f"{a}_to_{b}": compare(years[a], years[b]) for a in years for b in years if a < b
            },
        }
    return result
