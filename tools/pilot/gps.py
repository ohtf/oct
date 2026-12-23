# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Check opaque GP identifiers against a separately obtained Global Patient Set.

Only counts leave the comparison. Never use GPS text or missing identifiers
for OCT authoring. See spec/snomed-convergence.md for scope and permissions.
"""

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

from . import releases, usage


VERSION = "20260101T120000Z"
SHA256 = "1455ba7d8ca93fd3df15d58cee225dd1a262cd358ac70c7d322e56b195aae909"
HEADER = ["ConceptID", "Active", "FSN", "USPreferredTerm"]
STATES = ("active", "inactive", "absent")


def partition(identifier: str) -> str:
    """Origin only. A long-format identifier can occur in the International Edition."""
    code = identifier[-3:-1]
    if not re.fullmatch(r"[1-9][0-9]{5,17}", identifier) or code not in {"00", "10"}:
        raise ValueError("expected a concept identifier with partition 00 or 10")
    return code


def read_index(path: Path) -> dict[str, str]:
    index = {}
    with path.open(encoding="utf-8", newline="") as stream:
        rows = csv.reader(stream, delimiter="\t", quoting=csv.QUOTE_NONE)
        if next(rows, None) != HEADER:
            raise ValueError("expected the GPS release header")
        for line, fields in enumerate(rows, 2):
            if len(fields) != len(HEADER):
                raise ValueError(f"wrong number of GPS fields at line {line}")
            key, flag, fsn, preferred = fields
            partition(key)
            if key in index or flag not in {"0", "1"} or not fsn.strip() or not preferred.strip():
                raise ValueError(f"invalid or repeated GPS row at line {line}")
            index[key] = "active" if flag == "1" else "inactive"
    if not index:
        raise ValueError("empty GPS release")
    return index


def compare(rows: list[usage.Addition], index: dict[str, str], cut: int = 20000) -> dict:
    if not 0 < cut <= len(rows):
        raise ValueError("rank cut must be within the GP dataset")
    groups = defaultdict(list)
    origins = defaultdict(list)
    for row in rows:
        groups[row.group].append(row)
        origins[partition(row.identifier)].append(row)

    def describe(subset):
        volume = usage.Volume.from_rows(subset)
        return {
            "identifiers": len(subset),
            "estimated_additions": volume.estimate,
            "present": volume.subset(r for r in subset if r.identifier in index),
            **{state: volume.subset(r for r in subset if index.get(r.identifier, "absent") == state)
               for state in STATES},
        }

    return {
        "all": describe(rows),
        f"top_{cut}": describe(rows[:cut]),
        "by_partition": {k: describe(v) for k, v in sorted(origins.items())},
        "by_gp_suffix": {k: describe(v) for k, v in sorted(groups.items())},
    }


def checked_index(path: Path) -> dict[str, str]:
    if releases.digest(releases.regular(path)) != SHA256:
        raise ValueError(f"expected the unchanged {VERSION} GPS text file; check release and terms")
    return read_index(path)


def analyse(directory: Path, path: Path) -> dict:
    index = checked_index(path)
    return {
        "measure": "exact identifier presence only; no equivalence, activity at use or OCT meaning inferred",
        "gps": {"version": VERSION, "sha256": SHA256, **Counter(index.values())},
        "unit": "additions to participating English GP records, suppressed counts set to 2.5",
        "years": {asset.filename: compare(usage.read_usage(asset.checked(directory)), index)
                  for asset in (releases.GP_2024, releases.GP_2025)},
    }
