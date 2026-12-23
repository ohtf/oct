# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Strict local forms for the research pilots. Keep clinical text out of TSV files."""

import csv
import hashlib
import re
from pathlib import Path

from . import releases


def write(path: Path, fields: tuple, rows) -> None:
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read(path: Path, fields: tuple, *, limit: int = 128 * 1024) -> list[dict]:
    if releases.regular(path).stat().st_size > limit:
        raise ValueError(f"{path.name}: oversized form")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", strict=True)
        if reader.fieldnames != list(fields):
            raise ValueError(f"{path.name}: unexpected columns")
        rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise ValueError(f"{path.name}: incomplete or extra columns")
    return rows


def matched(path: Path, fields: tuple, expected: list[dict], *, limit: int = 128 * 1024):
    rows = read(path, fields, limit=limit)
    if len(rows) != len(expected):
        raise ValueError(f"{path.name}: wrong number of rows")
    for i, (row, fixed) in enumerate(zip(rows, expected, strict=True), 2):
        if any(row[k] != v for k, v in fixed.items()):
            raise ValueError(f"{path.name}:{i}: changed or reordered assignment")
        yield row


def alias(value: str) -> str:
    if not re.fullmatch("[a-z][a-z0-9-]{1,31}", value):
        raise ValueError("use a stable alias, starting with a letter")
    return value


def check_digest(value: str) -> None:
    if not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("missing or invalid SHA-256")


def milliseconds(value: str) -> int:
    if not re.fullmatch("[1-9][0-9]{0,8}", value):
        raise ValueError("expected positive whole milliseconds")
    return int(value)


class Frozen:
    """Capture the ordered checksums used for a review and its private routing record."""

    def __init__(self, folder: Path, inputs: list[Path], expect: str | None = None):
        self.folder = folder
        self.checksums = {str(p.relative_to(folder)): releases.digest(releases.regular(p)) for p in inputs}
        if len(self.checksums) != len(inputs):
            raise ValueError("repeated input path")
        hashes = "".join(f"{path}:{checksum}\n" for path, checksum in self.checksums.items())
        self.sha256 = hashlib.sha256(hashes.encode()).hexdigest()
        if expect is not None and expect != self.sha256:
            raise ValueError("review inputs differ from the retained fingerprint")

    def check(self) -> None:
        for name, checksum in self.checksums.items():
            if releases.digest(releases.regular(self.folder / name)) != checksum:
                raise ValueError("inputs changed during the check")


def fingerprint(folder: Path, inputs: list[Path]) -> str:
    return Frozen(folder, inputs).sha256
