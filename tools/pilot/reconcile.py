# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Compare sampled rows with both complete open pools. No approvals or automatic merges."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import date
from itertools import combinations
from pathlib import Path

from . import evidence, forms, releases, review, sources, triage

FIXED = ("left", "right", "role", "manifest_sha256")
DECISION = ("person", "decision")
VOTE = (*DECISION, "evidence_sha256", "active_seconds", "rework_seconds", "wait_seconds")


def screen(rows: list[sources.Candidate], sample: set[str]) -> tuple[dict, list[dict]]:
    """Count each unordered pair once. Inspect all pairs in a sampled neighbourhood."""
    by_key = {r.key: r for r in rows}
    if len(by_key) != len(rows) or not sample or not sample <= by_key.keys():
        raise ValueError("expected unique source keys and a non-empty verified sample")
    index = triage.Index(rows)
    population = Counter()
    flagged = set()
    cross_pool = set()
    work = []

    def member(key):
        return {"key": key, "sampled": key in sample, **asdict(by_key[key])}

    for group in index.tokens.values():
        if len(group) < 2:
            continue
        touched = sample.intersection(group)
        flagged.update(touched)
        for left, right in combinations(sorted(group), 2):
            a, b = by_key[left], by_key[right]
            same = triage.spelling(a.description) == triage.spelling(b.description)
            kind = "spelling" if same else "reordered"
            across = (a.source in sources.SOURCES) != (b.source in sources.SOURCES)
            population[kind] += 1
            if across:
                population["across_pools"] += 1
                cross_pool.update(sample.intersection((left, right)))
            if touched:
                work.append({
                    "left": member(left), "right": member(right), "match": kind,
                    "across_pools": across, "group_size": len(group),
                })
    work.sort(key=lambda p: (p["left"]["key"], p["right"]["key"]))
    return {
        "scope": "Spelling and reordered words only. Do not infer equivalence or combine review yields.",
        "population_rows": len(rows),
        "population_pairs": population,
        "sampled_rows": len(sample),
        "sampled_with_neighbours": len(flagged),
        "sampled_with_neighbours_by_source": Counter(by_key[k].source for k in sorted(flagged)),
        "sampled_with_other_pool_neighbours": len(cross_pool),
        "pairs_to_check": len(work),
        "pairs_by_match": Counter(pair["match"] for pair in work),
        "pairs_across_pools": sum(pair["across_pools"] for pair in work),
        "pairs_by_sampled_members": Counter(int(p["left"]["sampled"]) + int(p["right"]["sampled"]) for p in work),
    }, work


def assessments(folder: Path, fixed: dict[str, list[dict]], archive: evidence.Archive,
                earliest: date) -> tuple[dict, list[dict]]:
    votes = [{} for _ in fixed["author"]]
    latest = [earliest] * len(votes)
    effort = defaultdict(Counter)
    busy = set()
    for role in review.ROLES:
        people = set()
        path = folder / f"{role}.tsv"
        for n, row in enumerate(forms.matched(path, FIXED + VOTE, fixed[role], limit=1024 * 1024)):
            if not any(row[field] for field in VOTE):
                continue
            try:
                if row["decision"] not in {"same_meaning", "different_meanings", "hold"}:
                    raise ValueError("unexpected pair decision")
                vote = review.timed(row, row["decision"])
                if vote.person in busy:
                    raise ValueError("keep the three independent roles separate across all pairs")
                stamp = archive.record(row["evidence_sha256"],
                                       ("pair", folder.name, *(row[k] for k in FIXED + DECISION)), dated=True)
                if stamp < earliest or (role == "adjudicator" and stamp < latest[n]):
                    raise ValueError("pair decision predates a source retrieval or the assessments in dispute")
            except ValueError as exc:
                raise ValueError(f"{path.name}:{n + 2}: {exc}") from exc
            latest[n] = max(latest[n], stamp)
            people.add(vote.person)
            votes[n][role] = vote
            effort[role].update(assessments=1, active_seconds=vote.active,
                                rework_seconds=vote.rework, wait_seconds=vote.wait)
        busy.update(people)

    statuses = []
    disagreements = 0
    awaiting = Counter()
    for n, group in enumerate(votes):
        try:
            outcome = review.resolve(group)
        except ValueError as exc:
            raise ValueError(f"pair {n + 1}: {exc}") from exc
        disagreements += int(outcome.disputed)
        awaiting.update(outcome.awaiting)
        entry = fixed["author"][n]
        statuses.append({"left": entry["left"], "right": entry["right"], "state": outcome.state,
                         **({"awaiting": outcome.awaiting} if outcome.awaiting else {})})
    seconds = {role: work["active_seconds"] + work["rework_seconds"] for role, work in effort.items()}
    return {
        "states": Counter(r["state"] for r in statuses),
        "awaiting": awaiting,
        "disagreements": disagreements,
        "person_seconds_by_role": seconds, "additional_effort_by_role": dict(effort),
        "additional_person_hours": sum(seconds.values()) / 3600,
    }, statuses


def run(directory: Path, initial: str, investigations: str, *, queue: str | None = None,
        check: str | None = None, route: str | None = None, expect: str | None = None,
        archive: Path | None = None) -> dict:
    if (queue is not None and check is not None) or (check is None and any(x is not None for x in (archive, route, expect))):
        raise ValueError("use --queue or --check separately; --archive, --route and --expect require --check")
    folders = [releases.private_folder(directory, name, create=False) for name in (initial, investigations)]
    paths = [p / f for p in folders for f in review.SELECTION]
    if check is not None:
        folder = releases.private_folder(directory, check, create=False)
        paths.extend(folder / f for f in ("manifest.json", "pairs.jsonl", *review.FORMS))
    frozen = forms.Frozen(directory, paths, expect)
    inputs, rows, sample = {}, [], set()
    for pool, review_dir in zip(("initial", "investigations"), folders, strict=True):
        candidates = sources.harvest(directory, pool)
        sample.update(r.key for r in review.verified(review_dir, candidates))
        rows.extend(candidates)
        manifest = review_dir / "manifest.json"
        inputs[pool] = {"manifest_sha256": releases.digest(manifest), **json.loads(manifest.read_text("utf-8"))}
    result, pairs = screen(rows, sample)
    if queue is None and check is None:
        frozen.check()
        return result
    data = "".join(json.dumps(p, sort_keys=True, ensure_ascii=False) + "\n" for p in pairs).encode()
    info = {"schema": 1, "inputs": inputs, "pairs_sha256": hashlib.sha256(data).hexdigest(), **result}
    content = (json.dumps(info, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()
    checksum = hashlib.sha256(content).hexdigest()
    fixed = {role: [
        {"left": p["left"]["key"], "right": p["right"]["key"], "role": role, "manifest_sha256": checksum}
        for p in pairs
    ] for role in review.ROLES}
    if queue is not None:
        frozen.check()
        folder = releases.private_folder(directory, queue, create=True)
        (folder / "manifest.json").write_bytes(content)
        (folder / "pairs.jsonl").write_bytes(data)
        for role, expected in fixed.items():
            forms.write(folder / f"{role}.tsv", FIXED + VOTE, expected)
        return result
    if (releases.digest(releases.regular(folder / "manifest.json")) != checksum
            or releases.digest(releases.regular(folder / "pairs.jsonl")) != info["pairs_sha256"]):
        raise ValueError("pair queue or input manifests changed; preserve originals and investigate")
    reserved = set(frozen.checksums.values()) | {a.sha256 for assets in releases.GROUPS.values() for a in assets}
    docs = evidence.Archive(archive, reserved)
    earliest = max(evidence.day(info["retrieved"]) for info in inputs.values())
    report, statuses = assessments(folder, fixed, docs, earliest)
    docs.recheck()
    frozen.check()
    if route is not None:
        triage.route(folder, route, frozen, statuses)
    return {**result, "review": report, "inputs_sha256": frozen.sha256}


def register(commands) -> None:
    cmd = commands.add_parser("reconcile", help="Check sampled neighbours in both complete open pools")
    cmd.add_argument("initial", help="Name of the initial review directory")
    cmd.add_argument("investigations", help="Name of the investigations review directory")
    mode = cmd.add_mutually_exclusive_group()
    mode.add_argument("--queue", help="New private directory for candidate pairs and blank forms")
    mode.add_argument("--check", help="Existing private pair directory with returned forms")
    cmd.add_argument("--archive", type=Path, help="Private archive of signed pair records named by SHA-256")
    cmd.add_argument("--route", help="New subdirectory in --check for per-pair status")
    cmd.add_argument("--expect", help="Independently retained inputs_sha256 from a previous --check")
    cmd.set_defaults(run=dispatch)


def dispatch(args: argparse.Namespace) -> dict:
    return run(releases.workspace(), args.initial, args.investigations,
               queue=args.queue, check=args.check, route=args.route, expect=args.expect,
               archive=args.archive.expanduser() if args.archive else None)
