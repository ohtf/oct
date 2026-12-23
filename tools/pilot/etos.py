# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Local comparison with unchanged Emergency Care Data Set specifications.

No downloads, descriptions, reassigned identifiers, exported lists or maps.
The only output is aggregate counts for the specified periods.
"""

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from . import gps, providers, releases, settings


@dataclass(frozen=True)
class Edition:
    version: str
    first_year: int
    sha256: str


EDITIONS = (
    Edition("4.0.7", 2024, "2bce58f4d6595ee513153c808d6874dab8ff4e28294ccc45f7de0e44f74857d4"),
    Edition("4.0.8", 2025, "f97a044812709622e196c8e04e6de586ad851d8e6b1fcdbb5c238b7dff7d27ba"),
)
SHEETS = {
    "Chief Complaint": (22, "13.4 CHIEF COMPLAINT", "IQR"),
    "Investigation": (44, "22.1 INVESTIGATION", "IPQ"),
    "Treatment Code": (46, "23.1 TREATMENT", "IPQ"),
}


@dataclass(frozen=True)
class Entry:
    raw: str
    start: date | None
    end: date | None
    quarantined: bool

    def covers(self, year: int) -> bool:
        first, last = date(year, 4, 1), date(year + 1, 3, 31)
        end = self.end or date.max
        if end < first or (self.start and self.start > last):
            return False
        if self.start is None or self.start > first or end < last:
            raise ValueError("partial year in ETOS, cannot compare with annual counts")
        return True


Tables = dict[str, list[Entry]]


def _text(cell: ET.Element, strings: ET.Element) -> str:
    index = cell.findtext("{*}v", "")
    if (cell.get("t") != "s" or not re.fullmatch("[0-9]+", index)
            or int(index) >= len(strings) or len(strings[int(index)]) != 1):
        raise ValueError("expected an exact ETOS text cell")
    return strings[int(index)].findtext("{*}t", "")


def _date(cell: ET.Element) -> date | None:
    value = cell.findtext("{*}v")
    if cell.get("t", "n") != "n" or (value is not None and not re.fullmatch("[0-9]{5}", value)):
        raise ValueError("expected an ETOS date or empty cell")
    if value is None:
        return None
    # These modern dates all follow the fictitious 29 February 1900 in Excel.
    return date(1899, 12, 30) + timedelta(days=int(value))


def _rows(sheet: ET.Element, strings: ET.Element, columns: str, quarantine: str | None) -> list[Entry]:
    entries = []
    seen = set()
    for number, row in enumerate(sheet.findall("{*}sheetData/{*}row"), 1):
        if row.get("r") != str(number):
            raise ValueError("unexpected ETOS row number")
        cells = [c for c in row.findall("{*}c") if c.get("r", "").rstrip("0123456789") in columns]
        if not cells and number > 1 and row.find(".//{*}v") is None and row.find(".//{*}f") is None:
            continue  # The 4.0.8 complaint sheet ends with seven empty formatting rows.
        if ([c.get("r") for c in cells] != [f"{k}{number}" for k in columns]
                or any(c.find("{*}f") is not None for c in cells)):
            raise ValueError("missing, repeated or calculated ETOS cell")
        if number == 1:
            if [_text(c, strings) for c in cells] != ["SNOMED_Code", "Valid_From", "Valid_To"]:
                raise ValueError("unexpected ETOS column headings")
            continue
        raw = _text(cells[0], strings)
        start, end = map(_date, cells[1:])
        if (start is None and end is None) or (start and end and start > end):
            raise ValueError("missing or reversed ETOS dates")
        flagged = cells[0].get("r") == quarantine
        if flagged:
            if not re.fullmatch(r"[1-9][0-9]{15} ", raw):
                raise ValueError("unexpected ETOS quarantine cell")
        else:
            gps.partition(raw)
        if raw in seen:
            raise ValueError("repeated ETOS identifier in a field")
        seen.add(raw)
        entries.append(Entry(raw, start, end, flagged))
    if not entries or sum(item.quarantined for item in entries) != int(quarantine is not None):
        raise ValueError("missing ETOS data or expected quarantine cell")
    return entries


def _read(book: ZipFile, version: str) -> Tables:
    workbook = ET.fromstring(book.read("xl/workbook.xml"))
    properties = workbook.find("{*}workbookPr")
    if properties is None or properties.get("date1904", "0") not in {"0", "false"}:
        raise ValueError("expected the ETOS 1900 calendar")
    names = workbook.findall("{*}sheets/{*}sheet")
    strings = ET.fromstring(book.read("xl/sharedStrings.xml"))
    result = {}
    for field, (n, title, columns) in SHEETS.items():
        if len(names) < n or names[n - 1].get("name") != title:
            raise ValueError("unexpected ETOS sheet")
        sheet = ET.fromstring(book.read(f"xl/worksheets/sheet{n}.xml"))
        quarantine = "I165" if version == "4.0.8" and field == "Chief Complaint" else None
        result[field] = _rows(sheet, strings, columns, quarantine)
    return result


def checked(path: Path) -> tuple[Edition, Tables]:
    path = releases.regular(path.expanduser())
    sha256 = releases.digest(path)
    for edition in EDITIONS:
        if edition.sha256 == sha256:
            try:
                with ZipFile(path) as book:
                    return edition, _read(book, edition.version)
            except (KeyError, BadZipFile, ET.ParseError) as exc:
                raise ValueError("invalid ETOS workbook") from exc
    raise ValueError("expected unchanged ETOS 4.0.7 or 4.0.8, check release and terms")


def checked_books(paths: list[Path]) -> dict[Edition, Tables]:
    if not 1 <= len(paths) <= len(EDITIONS):
        raise ValueError("provide one or both ETOS workbooks")
    books = dict(checked(path) for path in paths)
    if len(books) != len(paths):
        raise ValueError("repeated ETOS version")
    return books


def dated_identifiers(year: int, tables: Tables) -> dict[str, tuple[set[str], set[str]]]:
    """Return exact and quarantined text separately for each of the three small fields."""
    result = {}
    for name in providers.PRIORITY:
        dated = [item for item in tables[name] if item.covers(year)]
        keys = {item.raw for item in dated if not item.quarantined}
        if not keys:
            raise ValueError("empty ETOS field in the comparison year")
        result[name] = keys, {item.raw for item in dated if item.quarantined}
    return result


def compare(year: int, tables: Tables, balanced: list[str], target: settings.Period,
            data: providers.Providers, places: int = 20000) -> dict:
    fields = {}
    priority = set()
    for name, (keys, marked) in dated_identifiers(year, tables).items():
        field = target.fields[name]
        # Diagnostic only. Never change a workbook cell or give credit for a non-match.
        near = {k for k in field.counts.keys() - keys if k + " " in marked}
        fields[name] = {
            "rows": len(tables[name]), "dated_rows": len(keys) + len(marked), "quarantined_in_year": len(marked),
            "exact_identifiers": len(keys), "field": field.profile(), "national": field.subset(keys),
            "unmatched_with_trailing_space_in_quarantine": field.subset(near),
            "local": providers.local([providers.split(counts, keys)
                                      for _, counts, _ in providers.eligible(data, name)]),
        }
        priority.update(keys)
    if not len(priority) <= places <= len(balanced):
        raise ValueError("budget must fit the dated fields and earlier ranking")
    order = providers.prioritise(priority, balanced)
    selected = set(order[:places])
    return {
        "fields_separately": fields, "priority_identifiers": len(priority),
        "priority_absent_from_earlier_data": len(priority.difference(balanced)),
        "places_changed_from_balanced": len(selected.difference(balanced[:places])),
        "priority_then_balanced": providers.score(data, target, selected),
        "national_thresholds": settings.thresholds(order, target.groups(True)),
    }


def analyse(directory: Path, paths: list[Path]) -> dict:
    books = checked_books(paths)
    files = {asset: asset.checked(directory) for asset in releases.GROUPS["providers"]}
    result = {
        "measure": "Exact identifier matches only. No clinical claim, mapping or authoring.",
        "periods": "Scored year Y starting April, GP and A&E from Y-2, medicines from October Y-1.",
        "minimum_coded_field_count_lower_bound": providers.MINIMUM,
        "sha256": {asset.filename: asset.sha256 for asset in files},
        "etos_sha256": {edition.version: edition.sha256 for edition in books},
        "holdouts": {},
    }
    for year, previous, target, _, _ in settings.holdouts(files):
        available = [edition for edition in books if edition.first_year <= year]
        if not available:
            continue
        data = providers.read(files[releases.PROVIDERS[year]], year, target.fields)
        balanced = settings.full_order(previous.groups(True))
        result["holdouts"][str(year)] = {
            edition.version: compare(year, books[edition], balanced, target, data) for edition in available
        }
    return result
