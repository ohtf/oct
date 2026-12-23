# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Compare the six-source harvest with Scottish laboratory lists. No adoption or mapping."""

import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from . import releases, sources, triage


@dataclass(frozen=True)
class Entry:
    text: str
    abbreviation: bool

    @property
    def key(self) -> str:
        return triage.spelling(self.text)


def entry(node: ET.Element) -> Entry:
    """Use visible text, never title attributes or expansions from another source."""
    if any(child.tag not in {"acronym", "abbr"} or len(child) for child in node):
        raise ValueError("unexpected inline markup")
    return Entry("".join(node.itertext()).strip(), len(node) > 0)


def read_section(phase: str, data: bytes) -> list[Entry]:
    # These three pinned fragments are XML-compatible after this entity substitution.
    try:
        root = ET.fromstring(b"<section>" + data.replace(b"&nbsp;", b"&#160;") + b"</section>")
    except ET.ParseError as exc:
        raise ValueError("unreadable laboratory report section") from exc
    if phase == "phase_2":
        rows = root.findall("table/tbody/tr")
        if (len(rows) != 31 or len(rows[0].findall("th")) != 4
                or any(len(row.findall("td")) != 4 for row in rows[1:])):
            raise ValueError("unexpected table shape")
        columns = [[entry(cell) for cell in col] for col in zip(*rows[1:], strict=True)]
        if [sum(bool(x.text) for x in col) for col in columns] != [21, 15, 30, 4]:
            raise ValueError("unexpected number of tests by discipline")
        return [x for col in columns for x in col if x.text]
    if phase == "phase_3":
        shape = ["h3"] + ["p"] * 70
    elif phase == "phase_4":
        # The Board and GP lists each have four pathways, in the same order.
        shape = (["h3"] + [tag for n in (13, 8, 1, 3) for tag in ["h4"] + ["p"] * n]) * 2
    else:
        raise ValueError("unknown report")
    if [node.tag for node in root] != shape:
        raise ValueError("unexpected report layout")
    items = [entry(node) for node in root.findall("p")]
    if any(not x.text for x in items):
        raise ValueError("empty report paragraph")
    if phase == "phase_4":
        if items[:25] != items[25:]:
            raise ValueError("Board and GP lists differ")
        return items[:25]
    return items


def screen(keys: list[str], index: triage.Index) -> dict:
    """A key counts once per row and at most once per candidate source."""
    hits = [{k.partition(":")[0] for k in index.exact.get(key, ())} for key in keys]
    return {
        "rows": len(keys),
        "matched_rows": sum(bool(h) for h in hits),
        "matched_rows_by_source": Counter(name for h in hits for name in sorted(h)),
        "matched_without_rxnorm": sum(bool(h - {"RXNORM"}) for h in hits),
    }


def compare(reports: dict[str, list[Entry]], index: triage.Index) -> dict:
    keys = {name: {x.key for x in rows} for name, rows in reports.items()}
    frequency = Counter(key for group in keys.values() for key in group)
    return {
        "measure": "Visible wording in Scottish laboratory reports only. No frequency or meaning inferred.",
        "reports": {
            name: {
                **screen([x.key for x in rows], index),
                "distinct_spellings": len(keys[name]),
                "rows_with_abbreviation_markup": sum(x.abbreviation for x in rows),
            }
            for name, rows in reports.items()
        },
        "shared_spellings": {
            f"{a}_and_{b}": len(keys[a] & keys[b]) for a, b in combinations(keys, 2)
        },
        "distinct_spellings_by_number_of_reports": Counter(frequency.values()),
        "one_row_per_distinct_spelling": screen(sorted(frequency), index),
    }


def analyse(directory: Path) -> dict:
    reports = {
        phase: read_section(phase, section.checked(directory).read_bytes())
        for phase, section in releases.LABORATORIES.items()
    }
    index = triage.Index([row for pool in sources.POOLS for row in sources.harvest(directory, pool)])
    return compare(reports, index)
