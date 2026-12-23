# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Offline first-parent file histories. Read only pinned local Git objects."""

import hashlib
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from ..git_objects import git, require_history
from . import releases

OBI = "954ec6ab81015db25e1bd756d18ec3fa6a8fd534"
SYMP = "aa73475d7d3f34b6591c34f26b9a276f6e91e96b"
DOID = "15b461c7805b044064c1fa436fa90c7bfb99bc00"
MAX_FILE = 32 * 1024 * 1024


@dataclass(frozen=True)
class Series:
    source: str
    repository: str
    start: str
    release: str
    paths: tuple[str, ...]
    count: int
    sha256: str
    anchors: tuple[str, ...]


SERIES = {
    "obi-editor": Series(
        "OBI", "obi-ontology/obi", "f0159cfdcd6c0cc8bbef893df17883096dff52e3", OBI,
        ("branches/obi.owl", "src/ontology/obi-edit.owl"), 213,
        "df2ee527cdee74104afd417a275117482855ef71d56e75fb87dbf07211fabfc8",
        tuple(editor.sha256 for _, editor in releases.OBI_SERIES.values()),
    ),
    "symp-editor": Series(
        "SYMP", "DiseaseOntology/SymptomOntology", "70700080f01fd0542c8f3c4507e54c85dbfa7f29", SYMP,
        ("src/ontology/symp-edit.owl",), 103,
        "3839e5749a2c56a7bd9409ab92ee776dd9837891457a6e5b3a2a70b6145cde0a",
        (releases.OBO_EDIT["SYMP"].sha256,),
    ),
    "symp-obo": Series(
        "SYMP", "DiseaseOntology/SymptomOntology", "e5e719b5d1e3412b231821cbdbe7bdcc6e9915f1", SYMP,
        ("symp.obo", "src/ontology/symp.obo"), 31,
        "2657c6e2e8647608d7393e2a9ecee3fba3788ac2925517ea6ac25a0e696174dd",
        tuple(a.sha256 for a in releases.OBO_SERIES["SYMP"].values()),
    ),
    "doid-obo": Series(
        "DOID", "DiseaseOntology/HumanDiseaseOntology", "db7df3ba24270dcb20368beeeec79b9004173f8f", DOID,
        ("src/ontology/HumanDO.obo", "src/ontology/doid-base.obo"), 105,
        "3df1e99bdd827763a3ac4c184e0c4290b0d22b0eb607073a386fed9270a72c4b",
        tuple(a.sha256 for a in releases.OBO_SERIES["DOID"].values()),
    ),
    "doid-editor": Series(
        "DOID", "DiseaseOntology/HumanDiseaseOntology", "db7df3ba24270dcb20368beeeec79b9004173f8f", DOID,
        ("src/ontology/doid-edit.owl",), 2216,
        "16039646162965e9ea4a2a0f0b99eec06b4ba3ba66d268053c2528844237cd40",
        (releases.OBO_EDIT["DOID"].sha256,),
    ),
}


def tree(repo: Path, commit: str, series: Series) -> bytes:
    rows = git(repo, "ls-tree", "-r", "--full-tree", commit, "--", *series.paths).splitlines()
    if len(rows) != 1:
        # The two DOID files coexist from March 2023. Prefer the base file once available.
        if series.source != "DOID" or tuple(r.partition(b"\t")[2].decode() for r in rows) != series.paths:
            raise ValueError("missing or ambiguous source file")
    return rows[-1]


def blob(repo: Path, identity: str) -> bytes:
    size = int(git(repo, "cat-file", "-s", identity))
    if not 0 < size <= MAX_FILE:
        raise ValueError("source file outside the expected size range")
    data = git(repo, "cat-file", "blob", identity)
    if len(data) != size:
        raise ValueError("incomplete source file")
    return data


def metadata(repo: Path, commit: str) -> tuple[datetime, list[str], bytes]:
    # Even `show -s` can try to detect renames of unrelated, unfetched blobs.
    header, _, message = git(repo, "log", "--no-walk", "--no-patch", "--no-renames", "--no-show-signature", "--no-notes",
                             "--format=%cI %P%n%B", commit).partition(b"\n")
    stamp, *parents = header.decode("ascii").split()
    if len(parents) not in (1, 2):
        raise ValueError("expected a source commit with one or two parents")
    return datetime.fromisoformat(stamp), parents, message


def snapshot(repo: Path, commit: str, series: Series, retrieved: date | None = None) -> tuple[dict, bytes]:
    """Keep only dates, object references and possible discussion numbers from metadata."""
    row = tree(repo, commit, series)
    mode, kind, oid, path = row.decode("ascii").split()
    if mode not in ("100644", "100755") or kind != "blob" or path not in series.paths:
        raise ValueError("expected a regular source file")
    stamp, parents, message = metadata(repo, commit)
    if retrieved and retrieved < stamp.astimezone(UTC).date():
        raise ValueError("retrieval predates a source revision")
    data = blob(repo, oid)
    # Preserve the committer's local calendar date in schema 1, including on replay.
    info = {"commit": commit, "committed": stamp.date().isoformat(), "path": path,
            "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    numbers = {int(n) for n in re.findall(rb"(?<![\w/])#([1-9][0-9]{0,8})\b", message)}
    if len(parents) == 2:
        info["proposal"] = parents[1]
        info["same_as_proposal"] = row == tree(repo, parents[1], series)
        if match := re.match(rb"Merge pull request #([1-9][0-9]{0,8}) ", message):
            info["pull_request_number"] = int(match[1])
            numbers.discard(info["pull_request_number"])
    info["other_message_numbers"] = sorted(numbers)
    return info, data


def snapshots(repo: Path, series: Series, retrieved: date | None = None) -> Iterator[tuple[dict, bytes]]:
    """The caller must exhaust this iterator before returning or writing any result."""
    require_history(repo)
    if (not series.anchors
            or series.start not in git(repo, "rev-list", "--first-parent", series.release).decode().splitlines()):
        raise ValueError("expected complete first-parent history through the release")
    changed = git(repo, "rev-list", "--first-parent", "--reverse", f"{series.start}..{series.release}",
                  "--", *series.paths).decode().splitlines()
    if len(changed) + 1 != series.count:
        raise ValueError("unexpected number of file revisions")
    checksum = hashlib.sha256()
    anchors = []
    for commit in [series.start, *changed]:
        info, data = snapshot(repo, commit, series, retrieved)
        digest = info["sha256"]
        checksum.update(f"{commit} {info['path']} {digest}\n".encode("ascii"))
        if digest in series.anchors:
            anchors.append(digest)
        yield info, data
    if (checksum.hexdigest() != series.sha256 or tuple(anchors) != series.anchors
            or digest != series.anchors[-1] or tree(repo, commit, series) != tree(repo, series.release, series)):
        raise ValueError("history differs from the pinned sequence or release files")
