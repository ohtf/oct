# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Compare locally harvested English descriptions with an OCT snapshot only."""

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

from . import releases, sources, triage


def screen(pool: list[sources.Candidate], snapshot: dict, language: str) -> list[dict]:
    """Map to possible human checks, preserving all hits including inactive ones."""
    exact, tokens = defaultdict(list), defaultdict(list)
    for concept in snapshot["concepts"]:
        for description in concept["descriptions"].get(language, ()):
            hit = (concept["identifier"], concept["active"])
            exact[triage.spelling(description)].append(hit)
            tokens[triage.token_key(description)].append(hit)
    rows = []
    for row in pool:
        same = set(exact.get(triage.spelling(row.description), ()))
        other = set(tokens.get(triage.token_key(row.description), ())) - same
        hits = [{"identifier": key, "active": active, "match": kind}
                for kind, pairs in [("spelling", same), ("reordered", other)]
                for key, active in sorted(pairs)]
        rows.append({
            "key": row.key, "state": "check_matches" if hits else "check_gap",
            "source_language": sources.ALL_SOURCES[row.source].language, "possible_matches": hits,
        })
    return rows


def analyse(directory: Path, lang: str, queue: str | None, pool: str = "initial") -> dict:
    try:
        import oct_terminology
    except ImportError as exc:
        raise ValueError("install the checkout's Python bindings first (tools/README.md)") from exc
    if lang not in {"en", "en-GB", "en-US"}:
        raise ValueError("compare English candidates with en, en-GB or en-US")
    root = Path(__file__).resolve().parents[2] / "terms"
    snapshot = oct_terminology.build(root)
    if snapshot.get("schema") != 1 or snapshot.get("status") != "research-only":
        raise ValueError("expected a verified OCT research snapshot")
    if not any(lang in c["descriptions"] for c in snapshot["concepts"]):
        raise ValueError("no OCT descriptions in this language; check missing --lang first")
    rows = screen(sources.harvest(directory, pool), snapshot, lang)
    result = {
        "measure": "English wording screen against OCT only. Absence of a match does not establish a new meaning.",
        "language": lang,
        "concepts_in_snapshot": len(snapshot["concepts"]),
        "states": Counter(row["state"] for row in rows),
        "multiple_matches": sum(len(row["possible_matches"]) > 1 for row in rows),
    }
    if queue:
        folder = releases.private_folder(directory, queue, create=True)
        path = folder / "gaps.jsonl"
        triage.write_jsonl(path, iter(rows))
        encoded = json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode("utf-8")
        manifest = {
            "schema": 1, **result, "sources": {k: asdict(v) for k, v in sources.POOLS[pool].items()},
            "snapshot_sha256": hashlib.sha256(encoded).hexdigest(), "queue_sha256": releases.digest(path),
        }
        (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", "utf-8")
        result["queue"] = str(folder)
    return result
