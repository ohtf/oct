# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Independent evidence and possible duplicates across completed original batches."""

import hashlib
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import date
from pathlib import Path

from . import authoring, clean_room, evidence, forms, gaps, releases, review, sources, triage

MAX_BATCHES = 100
MAX_PAIRS = 10_000
FORM_LIMIT = 32 * 1024 * 1024
ROLES = ("evidence", *authoring.ROLES)
FIXED = ("manifest_sha256", "role", "item")
DECISION = ("person", "reviewed", "decision", "reason")
FIELDS = (*FIXED, *DECISION, "review_sha256", *authoring.TIME)
HOLDS = {"authorship", "rights", "independence", "scope", "meaning", "safety", "uncertain"}
SCOPE = "Private checks of completed original work. No approval, equivalence map, adoption or assignment."


def read_batches(directory: Path, pins: list[tuple[str, str]], snapshot: dict,
                 receipts: dict[str, authoring.Receipt]) -> list[authoring.Batch]:
    if not 1 <= len(pins) <= MAX_BATCHES or len({name for name, _ in pins}) != len(pins):
        raise ValueError("use 1 to 100 distinct batches with independently retained fingerprints")
    batches = []
    for name, checksum in sorted(pins):
        forms.check_digest(checksum)
        folder = releases.private_folder(directory, name, create=False)
        batch = authoring.read_batch(folder, snapshot=snapshot, expect=checksum, receipt=receipts.get(name))
        if batch.report["panel_awaiting"]:
            raise ValueError("finish both panel reviews and any adjudication before comparing batches")
        batches.append(batch)
    return batches


def catalogue(directory: Path) -> tuple[dict, list[sources.Candidate]]:
    """Both full candidate pools, without the source assessment files or comparator data."""
    rows = []
    for pool, registered in sources.POOLS.items():
        candidates = sources.harvest(directory, pool)
        if {row.source for row in candidates} != registered.keys():
            raise ValueError("expected all registered sources for each pool")
        rows.extend(candidates)
    rows.sort(key=lambda row: row.key)
    if len({r.key for r in rows}) != len(rows):
        raise ValueError("repeated candidate key")
    digest = hashlib.sha256()
    for row in rows:
        digest.update(triage.json_line(asdict(row)))
    return {
        "sources": {k: asdict(v) for k, v in sources.ALL_SOURCES.items()},
        "rows": len(rows), "rows_sha256": digest.hexdigest(),
    }, rows


def screen(batches: list[authoring.Batch], snapshot: dict, candidates: list[sources.Candidate]) -> list[dict]:
    """Each pair involving a submission once. No automatic equivalence or exclusion."""
    index = gaps.Index(snapshot, "en-GB")
    previous = defaultdict(list)
    pool = defaultdict(list)
    for candidate in candidates:
        pool[triage.token_key(candidate.description)].append((candidate.key, triage.spelling(candidate.description)))
    pairs = []

    def add(left, right, kind, match, **extra):
        if len(pairs) >= MAX_PAIRS:
            raise ValueError("over 10,000 pairs; stop for manual review without dropping neighbours")
        pairs.append({"left": left, "right": right, "kind": kind, "match": match, **extra})

    for batch in batches:
        for slot, text in batch.descriptions.items():
            key = f"draft:{batch.name}:{slot}"
            tokens = triage.token_key(text)
            spelling = triage.spelling(text)
            for other, origin, name in previous[tokens]:
                kind = "within_batch" if batch.name == origin else "across_batches"
                add(other, key, kind, "spelling" if name == spelling else "reordered")
            previous[tokens].append((key, batch.name, spelling))
            for hit in index.matches(text):
                add(key, "oct:" + hit["identifier"], "oct", hit["match"], active=hit["active"])
            for other, name in pool.get(tokens, ()):
                add(key, "candidate:" + other, "candidate", "spelling" if name == spelling else "reordered")
    pairs.sort(key=lambda pair: (pair["left"], pair["right"]))
    return [{"item": f"pair-{n:05}", **pair} for n, pair in enumerate(pairs, 1)]


def inventory(batches: list[authoring.Batch]) -> list[str]:
    return [
        *sorted({"brief:" + batch.brief for batch in batches}),
        *("batch:" + batch.name for batch in batches),
        *(f"draft:{batch.name}:{key}" for batch in batches for key in batch.descriptions),
    ]


def check_response(row: dict, earliest: date, docs: evidence.Archive) -> tuple[date, review.Assessment]:
    choice, reason = row["decision"], row["reason"]
    if choice == "hold":
        if reason not in HOLDS:
            raise ValueError("supply a hold reason")
    elif row["role"] == "evidence":
        if (choice, reason) != ("recorded", "checked"):
            raise ValueError("expected recorded/checked or a hold")
    elif choice not in {"same_meaning", "different_meanings"} or reason != "compared":
        raise ValueError("expected a pair decision with compared or a hold")
    stamp = evidence.day(row["reviewed"])
    if stamp < earliest:
        raise ValueError("decision predates the completed work or an assessment in dispute")
    answer = review.timed(row, choice, reason)
    docs.record(row["review_sha256"], tuple(row[k] for k in FIXED + DECISION))
    return stamp, answer


def assess(folder: Path, assignments: dict, batches: list[authoring.Batch], docs: evidence.Archive,
           earliest: date, unavailable: set[str]) -> tuple[dict, dict, dict]:
    busy = {writer.person for batch in batches for _, writer in batch.authors.values()}
    busy.update(unavailable)
    busy.update(row["person"] for batch in batches for row in batch.responses)
    decisions = defaultdict(dict)
    latest = {}
    effort = defaultdict(Counter)
    reasons = Counter()
    for role, fixed in assignments.items():
        people = set()
        path = folder / (role + ".tsv")
        for i, row in enumerate(forms.matched(path, FIELDS, fixed, limit=FORM_LIMIT), 2):
            if not any(row[k] for k in FIELDS[len(FIXED):]):
                continue
            item = row["item"]
            start = latest.get(item, earliest) if role == "adjudicator" else earliest
            try:
                if row["person"] in busy:
                    raise ValueError("use separate writers, panels, evidence reviewers and pair roles across all batches")
                stamp, entry = check_response(row, start, docs)
            except ValueError as exc:
                raise ValueError(f"{path.name}:{i}: {exc}") from exc
            people.add(entry.person)
            decisions[item][role] = entry
            latest[item] = max(stamp, latest.get(item, earliest))
            reasons[entry.reason] += 1
            effort[role].update(assessments=1, active_seconds=entry.active, rework_seconds=entry.rework,
                                wait_seconds=entry.wait)
        busy.update(people)
    states = {}
    by_type = defaultdict(Counter)
    for row in assignments["evidence"]:
        item = row["item"]
        answer = decisions[item].get("evidence")
        state = answer.decision if answer else "pending"
        states[item] = state
        by_type[item.partition(":")[0]][state] += 1
    pairs = Counter()
    awaiting = {}
    disputes = 0
    for row in assignments["reviewer-a"]:
        item = row["item"]
        outcome = review.resolve(decisions[item], roles=authoring.ROLES)
        if outcome.awaiting:
            awaiting[item] = outcome.awaiting
        states[item] = outcome.state
        pairs[outcome.state] += 1
        disputes += int(outcome.disputed)
    return {
        "records_by_type": dict(by_type), "pair_states": pairs, "pair_disagreements": disputes,
        "pairs_awaiting": Counter(role for missing in awaiting.values() for role in missing),
        "reasons": reasons, "additional_effort_by_role": dict(effort),
        "additional_person_hours": sum(v["active_seconds"] + v["rework_seconds"] for v in effort.values()) / 3600,
    }, states, awaiting


def routing(batches: list[authoring.Batch], pairs: list[dict], states: dict) -> list[dict]:
    neighbours = defaultdict(Counter)
    for pair in pairs:
        for member in (pair["left"], pair["right"]):
            if member.startswith("draft:"):
                neighbours[member][states[pair["item"]]] += 1
    routed = []
    for batch in batches:
        for row in batch.statuses:
            key = f"draft:{batch.name}:{row['draft']}"
            panel = row["state"]
            records = {states[k] for k in ("brief:" + batch.brief, "batch:" + batch.name, key)}
            checks = neighbours[key]
            if "hold" in records or panel == "hold" or checks["hold"]:
                state = "hold"
            elif "pending" in records or checks["pending"] or checks["needs_adjudication"]:
                state = "incomplete"
            elif panel == "exclude":
                state = "exclude"
            elif checks or panel == "check_neighbours":
                # A different meaning with the same spelling still needs a display decision.
                state = "check_neighbours"
            else:
                state = "records_checked"
            routed.append({"item": key, "state": state, "panel": panel, "pairs": checks})
    return routed


def run(directory: Path, action: str, name: str, pins: list[tuple[str, str]], archive: Path, prepared: str, *,
        include_pools: bool = False, route: str | None = None, expect: str | None = None,
        rooms: list[tuple[str, str, str, str]] | None = None, round_sha256: str | None = None) -> dict:
    if action not in {"prepare", "check"} or (action == "prepare" and (route is not None or expect is not None)):
        raise ValueError("use --route and --expect only with check")
    start = evidence.day(prepared)
    if include_pools and any(start < evidence.day(sources.release_date(s)) for s in sources.ALL_SOURCES):
        raise ValueError("review predates a candidate release")
    names = [n for n, _ in pins]
    records = clean_room.replay(directory, archive, rooms, names) if rooms is not None else []
    joint = clean_room.round_manifest(rooms, names) if records else None
    if len(records) > 1 and round_sha256 is None:
        raise ValueError("supply --round from clean-room ready for a joint review")
    if round_sha256 is not None and (not joint or evidence.digest(evidence.encode(joint)) != round_sha256):
        raise ValueError("commission round differs from the retained fingerprint")
    unavailable = {p for record in records for p in record.issue.plan.people}
    receipts = {n: record.receipt(n) for record in records for n in record.batches}
    snapshot = gaps.load_snapshot("en-GB")
    batches = read_batches(directory, pins, snapshot, receipts)
    docs, latest = authoring.archived(batches, archive)
    for record in records:
        docs.used.update(record.issue.plan.docs.used)
    if start < latest:
        raise ValueError("review predates the completed batches")
    source_info, rows = catalogue(directory) if include_pools else (None, [])
    pairs = screen(batches, snapshot, rows)
    work = inventory(batches)
    doc = {
        "schema": 1, "scope": SCOPE, "round": name, "prepared": prepared,
        "snapshot_sha256": gaps.snapshot_digest(snapshot),
        "batches": [{"name": b.name, "inputs_sha256": b.inputs.sha256, "brief_sha256": b.brief} for b in batches],
        "candidate_pools": source_info, "latest_record": latest.isoformat(), "evidence": work, "pairs": pairs,
    }
    if joint:
        doc["commissions"] = joint["commissions"]
    raw = evidence.encode(doc)
    checksum = evidence.digest(raw)
    pair_keys = [p["item"] for p in pairs]
    assignments = {role: [{"manifest_sha256": checksum, "role": role, "item": item}
                          for item in (work if role == "evidence" else pair_keys)] for role in ROLES}
    summary = {
        "scope": SCOPE, "batches": len(batches), "commissioned": sum(len(b.authors) for b in batches),
        "commissions_checked": len(records),
        "submitted": sum(len(b.descriptions) for b in batches), "original_documents": len(docs.documents),
        "evidence_checks": Counter(k.partition(":")[0] for k in work),
        "candidate_rows_compared": len(rows), "pairs": len(pairs),
        "pairs_by_kind": Counter(p["kind"] for p in pairs), "pairs_by_match": Counter(p["match"] for p in pairs),
    }
    if records:
        summary["commission_person_hours"] = sum(r.report["additional_person_hours"] for r in records)
    if action == "check":
        folder = releases.private_folder(directory, name, create=False)
        inputs = forms.Frozen(folder, [folder / "manifest.json", *(folder / (r + ".tsv") for r in ROLES)], expect)
        if inputs.checksums["manifest.json"] != checksum:
            raise ValueError("original batches, sources or review manifest changed")
        docs.used.update(inputs.checksums.values())
        result, states, awaiting = assess(folder, assignments, batches, docs, start, unavailable)
        statuses = routing(batches, pairs, states)
        summary.update(result, inputs_sha256=inputs.sha256, draft_states=Counter(s["state"] for s in statuses))

    authoring.recheck(batches, docs)
    if include_pools:
        for asset in (*releases.CANDIDATES, *releases.INVESTIGATIONS):
            asset.checked(directory)
    for record in records:
        record.check()
    if action == "prepare":
        folder = releases.private_folder(directory, name, create=True)
        with (folder / "manifest.json").open("xb") as stream:
            stream.write(raw)
        for role, fixed in assignments.items():
            forms.write(folder / (role + ".tsv"), FIELDS, fixed)
    else:
        inputs.check()
        if route is not None:
            triage.route(folder, route, inputs, [
                *({"item": k, "state": v, **({"awaiting": awaiting[k]} if k in awaiting else {})}
                  for k, v in states.items() if not k.startswith("draft:")),
                *({**row, "evidence": states[row["item"]]} for row in statuses),
            ])
    return summary


def register(commands) -> None:
    cmd = commands.add_parser("draft-review", help="Check original evidence and neighbouring drafts across batches")
    cmd.add_argument("action", choices=("prepare", "check"))
    cmd.add_argument("name", help="Separate private directory for this review")
    cmd.add_argument("--batch", nargs=2, action="append", required=True, metavar=("BATCH", "SHA256"),
                     help="Original authoring batch and retained archive-check fingerprint; repeat for each batch")
    cmd.add_argument("--archive", type=Path, required=True, help="Private directory of digest-named records")
    mode = cmd.add_mutually_exclusive_group(required=True)
    mode.add_argument("--room", nargs=4, action="append", metavar=("ROOM", "ISSUE", "INPUTS", "AUDIT"),
                       help="Replay a signed commission, repeating to cover all batches exactly once")
    mode.add_argument("--unregistered-fixture", action="store_true", help="Rehearse the legacy standalone forms")
    cmd.add_argument("--round", help="Retained round_sha256 from clean-room ready, required for multiple commissions")
    cmd.add_argument("--prepared", required=True, help="Actual preparation date of this round, YYYY-MM-DD")
    cmd.add_argument("--include-pools", action="store_true", help="Also compare both complete open candidate pools")
    cmd.add_argument("--route", help="Save private statuses in a new directory under this review")
    cmd.add_argument("--expect", help="Independently retained inputs_sha256 from a previous check")
    cmd.set_defaults(run=lambda args: run(releases.workspace(), args.action, args.name, args.batch,
                                          args.archive.expanduser(), args.prepared, include_pools=args.include_pools,
                                           route=args.route, expect=args.expect, rooms=args.room, round_sha256=args.round))
