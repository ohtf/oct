# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Deterministic screening of open candidates. No clinical equivalence assertions."""

import hashlib
import json
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import asdict
from datetime import date
from itertools import islice
from pathlib import Path

from .forms import Frozen
from .releases import digest, private_folder, regular
from .sources import Candidate, catalogue


def spelling(text: str) -> str:
    """A retrieval key only: retain accents, units, punctuation and original text."""
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def token_key(text: str) -> tuple[str, ...]:
    return tuple(sorted(spelling(text).split()))


def sample(rows: list[Candidate], count: int) -> list[Candidate]:
    if not 1 <= count <= len(rows):
        raise ValueError("sample size must be between one and the number of candidates")
    if count == len(rows):
        return list(rows)  # Full queues have one canonical order, with or without --sample.
    return list(islice(sample_order(rows), count))


def sample_order(rows: list[Candidate]) -> Iterator[Candidate]:
    """Round-robin across sources, deterministic shuffle within each source."""
    buckets = defaultdict(list)
    for row in rows:
        buckets[row.source].append(row)
    for items in buckets.values():
        items.sort(key=lambda r: hashlib.sha256(r.key.encode()).digest(), reverse=True)
    while buckets:
        for source in sorted(buckets):
            yield buckets[source].pop()
            if not buckets[source]:
                del buckets[source]


class Index:
    """Index the full pool before selecting a sample, so neighbours remain visible."""

    def __init__(self, rows: list[Candidate]):
        self.exact = defaultdict(list)
        self.tokens = defaultdict(list)
        self.by_source = Counter()
        self.by_kind = defaultdict(Counter)
        self.historical = Counter()
        for row in rows:
            self.exact[spelling(row.description)].append(row.key)
            self.tokens[token_key(row.description)].append(row.key)
            self.by_source[row.source] += 1
            if row.kind:
                self.by_kind[row.source][row.kind] += 1
            if row.same_in_2019:
                self.historical[row.source] += 1

    def summary(self) -> dict:
        return {
            "candidate_rows": sum(self.by_source.values()),
            "rows_by_source": self.by_source,
            "kinds_within_source": dict(self.by_kind),
            "unchanged_id_and_description_at_2019_endpoint": self.historical,
            "distinct_normalised_spellings": len(self.exact),
            "spellings_with_multiple_candidates": sum(len(ids) > 1 for ids in self.exact.values()),
            "reviewed_meanings": None,
        }

    def proposals(self, rows: list[Candidate]) -> Iterator[dict]:
        for row in rows:
            same = set(self.exact[spelling(row.description)])
            reordered = set(self.tokens[token_key(row.description)]) - same
            yield {
                "key": row.key,
                **asdict(row),
                "same_spelling": sorted(same - {row.key}),
                "reordered_tokens": sorted(reordered),
                "non_breaking_space": "\u00a0" in row.description,
                "state": "needs_human_review",
            }


def json_line(record: dict) -> bytes:
    return (json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")


def write_jsonl(path: Path, records: Iterator[dict]) -> None:
    with path.open("xb") as stream:
        for record in records:
            stream.write(json_line(record))


def route(folder: Path, name: str, inputs: Frozen, statuses: list[dict]) -> None:
    """Preserve a private decision snapshot tied to the input forms and their manifest."""
    dest = private_folder(folder, name, create=True)
    path = dest / "routing.jsonl"
    write_jsonl(path, iter(statuses))
    (dest / "checksums.json").write_text(
        json.dumps({**inputs.checksums, path.name: digest(regular(path))}, indent=2) + "\n", "utf-8"
    )


def manifest(retrieved: date, count: int, checksum: str, prefixes: set[str]) -> dict:
    if retrieved > date.today():
        raise ValueError("retrieval date cannot be in the future")
    return {
        "schema": 1,
        "purpose": "Unverified candidates only. Do not use for patient care or publish.",
        "retrieved": retrieved.isoformat(),
        "transformation": "Verbatim preferred descriptions. No definitions, aliases or maps.",
        "sources": {key: asdict(source) for key, source in catalogue(prefixes, retrieved).items()},
        "queue_sha256": checksum,
        "rows": count,
    }


def manifest_bytes(metadata: dict) -> bytes:
    """Keep the exact original encoding used by the forms and later evidence checks."""
    return (json.dumps(metadata, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def trace_keys(rows: list[Candidate]) -> list[str]:
    """Choose within the review sample, without using comparator ranks."""
    return [r.key for r in rows if r.source == "ORPHA" and r.same_in_2019][:50]


def trace_bytes(rows: list[Candidate]) -> bytes:
    return "".join(k + "\n" for k in trace_keys(rows)).encode("utf-8")


def write_queue(directory: Path, name: str, retrieved: date, rows: list[Candidate], index: Index) -> Path:
    if retrieved > date.today() or not rows:
        raise ValueError("expected a non-empty queue with an actual retrieval date")
    prefixes = set(index.by_source)
    if not {row.source for row in rows} <= catalogue(prefixes, retrieved).keys():
        raise ValueError("sample contains a source outside the selected pool")
    output = private_folder(directory, name, create=True)
    queue = output / "candidates.jsonl"
    write_jsonl(queue, index.proposals(rows))
    metadata = manifest(retrieved, len(rows), digest(queue), prefixes)
    (output / "manifest.json").write_bytes(manifest_bytes(metadata))
    (output / "trace-first.txt").write_bytes(trace_bytes(rows))
    return output
