# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Check the preferred wording and editorial status in eight Orphanet snapshots."""

import hashlib
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from . import releases, review, sources, triage


@dataclass(frozen=True, slots=True)
class Record:
    name: str
    status: str
    flag: str
    level: str
    kind: str

    @property
    def included(self) -> bool:
        return (self.status, self.flag, self.level) == ("Active", "1", "36547")


Snapshot = dict[str, Record]
Series = dict[int, Snapshot]
LEVELS = {"36547": "Disorder", "36540": "Group of disorders", "36554": "Subtype of disorder"}
STATUSES = {
    "Active", "Active: Historical Entity", "Inactive: Obsolete", "Inactive: Deprecated",
    "Inactive: Non rare disease in Europe", "Inactive obsolete", "Inactive deprecated",
    "Inactive Non rare disease in Europe",
}
# SHA-256 of the 6 July file in the publisher's RD-CODE repository. See spec/pilot.md.
CORRECTED_2020 = "6910320bd22fa1f918ff72eec6df9f627c4941f537f93052e1fe24e6358350ef"
ATTRIBUTION = (
    "ORPHAcode.org: Data and tools to implement the Orphanet nomenclature of rare diseases. "
    "© INSERM 1999. Available on https://www.orphacode.org/ Data versions 2019 to 2026. "
    "Orphanet © 2019-2026. English preferred names hashed and editorial fields compared. "
    "https://creativecommons.org/licenses/by/4.0/ Outputs may not reflect Orphanet data accurately. "
    "Orphanet is not responsible for their quality."
)


def member(year: int) -> str:
    suffix = f"_{year}" if year >= 2023 else ""
    filename = f"ORPHAnomenclature_en{suffix}.xml"
    if year == 2023:
        return filename
    language = "en" if year == 2022 else "EN"
    return f"Orphanet_Nomenclature_Pack_{language}/{filename}"


def field(node: ET.Element, tag: str) -> ET.Element:
    values = node.findall(tag)
    if len(values) != 1:
        raise ValueError(f"expected a single {tag}")
    return values[0]


def record(node: ET.Element, year: int) -> Record:
    level = field(node, "GroupOfType" if year == 2019 else "ClassificationLevel")
    number = level.get("id", "")
    kind = field(node, "DisorderType").get("id", "")
    status = field(node, "Totalstatus").text
    flag = field(node, "FlagValue").text
    if (number not in LEVELS or sources.english_name(level) != LEVELS[number]
            or status not in STATUSES or not re.fullmatch("[0-9]+", flag or "") or not re.fullmatch("[0-9]+", kind)):
        raise ValueError("unexpected Orphanet classification level, status, flag or type")
    return Record(sources.english_name(node), status, flag, number, kind)


def pack(directory: Path, year: int) -> tuple[dict[str, ET.Element], dict]:
    """Verify the pack before reading any fields, using direct records only."""
    asset = releases.ORPHA_SERIES[year]
    raw = sources.orpha_xml(asset.checked(directory), member(year))
    root = ET.fromstring(raw)
    extracted = (root.get("ExtractionDate") or root.get("date") or "")[:10]
    licence = root.findtext("Availability/Licence/ShortIdentifier")
    if (root.tag != "JDBOR" or date.fromisoformat(extracted).year != year
            or licence != (None if year == 2019 else "CC-BY-4.0")):
        raise ValueError(f"{year}: check source version and licence")
    records = field(root, "DisorderList")
    declared = int(records.get("count", ""))
    if not len(records):
        raise ValueError(f"{year}: empty Orphanet file")
    if declared != len(records):
        # Require byte agreement with the publisher's correction after changing
        # just the count in memory. The recorded checksum always covers the original.
        corrected = raw.replace(b'<DisorderList count="10469"', b'<DisorderList count="10468"', 1)
        if (year, declared, len(records), hashlib.sha256(corrected).hexdigest()) != (2020, 10469, 10468, CORRECTED_2020):
            raise ValueError(f"{year}: unexpected Orphanet record count")
    nodes = dict(sources.direct_records(records, historical=year == 2019))
    return nodes, {
        "archive": asdict(asset), "member": member(year), "xml_sha256": hashlib.sha256(raw).hexdigest(),
        "extracted": extracted, "xml_licence": licence, "declared": declared, "observed": len(nodes),
    }


def snapshot(directory: Path, year: int) -> tuple[Snapshot, dict]:
    nodes, metadata = pack(directory, year)
    rows = {key: record(node, year) for key, node in nodes.items()}
    return rows, {**metadata, "included": sum(item.included for item in rows.values())}


def changes(before: Snapshot, after: Snapshot) -> dict:
    left, right = ({k for k, v in items.items() if v.included} for items in (before, after))
    retained = left & right
    return {
        "all_new_keys": len(after.keys() - before.keys()),
        "all_missing_keys": len(before.keys() - after.keys()),
        "all_renamed": sum(before[k].name != after[k].name for k in before.keys() & after.keys()),
        "entered_selection": len(right - left),
        "left_selection": len(left - right),
        "retained_renamed": sum(before[k].name != after[k].name for k in retained),
        "retained_type_only": sum(before[k].name == after[k].name and before[k].kind != after[k].kind
                                  for k in retained),
    }


def agreement(series: Series, keys: set[str]) -> dict:
    current = series[2026]
    return {
        "current": len(keys),
        "same_name_2019": sum(k in series[2019] and series[2019][k].name == current[k].name for k in keys),
        "same_name_every_year": sum(
            all(k in s and s[k].name == current[k].name for s in series.values()) for k in keys
        ),
        "same_name_and_included_every_year": sum(
            all(k in s and s[k].included and s[k].name == current[k].name for s in series.values()) for k in keys
        ),
        "same_fields_every_year": sum(all(s.get(k) == current[k] for s in series.values()) for k in keys),
        "same_fields_omitting_2020": sum(
            all(s.get(k) == current[k] for year, s in series.items() if year != 2020) for k in keys
        ),
    }


def trace(series: Series, key: str) -> dict:
    code = key.removeprefix("ORPHA:")
    rows = {}
    for year, items in series.items():
        item = items.get(code)
        rows[year] = None if item is None else {
            "name_sha256": hashlib.sha256(item.name.encode()).hexdigest(),
            "included": item.included, "matches_current_fields": item == series[2026][code],
        }
    return {"key": key, "years": rows, "state": "needs_human_review"}


def retrieval_dates(inputs: dict, original: str, retrieved: date) -> dict[int, str]:
    """The 2025 ZIP includes a 2 July pack description, later than the XML extraction."""
    dates = {y: original if y in (2019, 2026) else retrieved.isoformat() for y in releases.ORPHA_SERIES}
    if retrieved < date(2025, 7, 2) or any(dates[y] < info["extracted"] for y, info in inputs.items()):
        raise ValueError("retrieval predates source extraction or archive")
    return dates


def analyse(directory: Path, queue: str | None, route: str | None, retrieved: date | None) -> dict:
    if ((route is None) != (retrieved is None) or (route is not None and not queue)
            or (retrieved and retrieved > releases.today())):
        raise ValueError("saving evidence requires a review name, --route and the archive --retrieved date")
    series, inputs = {}, {}
    for year in releases.ORPHA_SERIES:
        series[year], inputs[year] = snapshot(directory, year)
    selected = {k for k, item in series[2026].items() if item.included}
    result = {
        "scope": "Snapshot checks only. No assertion of human authorship, stable meaning or rights.",
        "warning": "2020 XML declares 10,469 records but contains 10,468. Compare with and without 2020.",
        "inputs": inputs,
        "changes_from_previous": {y: changes(series[y - 1], series[y]) for y in series if y != 2019},
        "current_selection": agreement(series, selected),
    }
    if queue is None:
        return result
    folder = releases.private_folder(directory, queue, create=False)
    frozen = review.selection(folder)
    rows = review.verified(folder, sources.harvest(directory))
    keys = triage.trace_keys(rows)
    if not keys:
        raise ValueError("empty trace selection")
    codes = {key.removeprefix("ORPHA:") for key in keys}
    if not codes <= selected or any(row.source_id in codes and row.description != series[2026][row.source_id].name
                                    for row in rows if row.source == "ORPHA"):
        raise ValueError("history does not match current selection")
    result["review_subset"] = agreement(series, codes)
    original = json.loads((folder / "manifest.json").read_bytes())["retrieved"]
    frozen.check()
    if route is not None:
        dates = retrieval_dates(inputs, original, retrieved)
        output = releases.private_folder(folder, route, create=True)
        evidence = output / "history.jsonl"
        triage.write_jsonl(evidence, (trace(series, key) for key in keys))
        metadata = {
            "schema": 1, **result, "review_manifest_sha256": frozen.checksums["manifest.json"],
            "selection_sha256": frozen.checksums["trace-first.txt"], "history_sha256": releases.digest(evidence),
            "retrieved": dates,
            "licence_url": sources.SOURCES["ORPHA"].licence_url,
            "attribution": ATTRIBUTION,
        }
        (output / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n", "utf-8")
        result["route"] = str(output)
    return result
