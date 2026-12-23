# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Private intake of independently authored UK descriptions. No external catalogue or assignment."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from . import evidence, forms, gaps, releases, review, sources, study, triage

BRIEF = ("slots", "language", "brief_sha256")
TIME = ("active_seconds", "rework_seconds", "wait_seconds")
AUTHOR = ("draft", "person", "setting", "domain", "nation", "date", "status", "draft_sha256", "evidence_sha256", *TIME)
FIXED = ("draft", "role", "manifest_sha256")
RESPONSE = ("person", "decision", "reason", "evidence_sha256", *TIME)
ROLES = ("reviewer-a", "reviewer-b", "adjudicator")
REASONS = {"propose": review.REASONS["propose"], "exclude": review.REASONS["exclude"],
           "hold": review.REASONS["hold"] | {"possible_duplicate"}}
LIMIT = 512 * 1024
MAX_SLOTS = 500
SCOPE = "Private original drafts only. No rights clearance, clinical approval or assignment."


@dataclass
class Receipt:
    """One batch within an independently pinned and audited commission."""

    inputs: forms.Frozen
    audit_sha256: str
    reviewed: date
    unavailable: set[str]


@dataclass
class Batch:
    """Private originals and their panel. Only the aggregate report may go to stdout."""

    name: str
    brief: str
    snapshot_sha256: str
    authors: dict[str, tuple[dict, review.Assessment]]
    descriptions: dict[str, str]
    responses: list[dict]
    statuses: list[dict]
    inputs: forms.Frozen
    report: dict
    receipt: Receipt | None

    def check(self) -> None:
        expected = {r["draft"] + ".txt" for r, _ in self.authors.values()}
        folder = self.inputs.folder
        releases.private_folder(folder.parent, self.name, create=False)
        releases.private_folder(folder, "panel", create=False)
        text = releases.private_folder(folder, "text", create=False)
        if {p.name for p in text.iterdir()} != expected:
            raise ValueError("missing or unexpected draft files")
        check_registration(folder, self.receipt)
        self.inputs.check()


def slots(n: int) -> list[dict]:
    if not 1 <= n <= MAX_SLOTS:
        raise ValueError("commission between 1 and 500 drafts in a batch")
    return [{"draft": f"draft-{i:04}"} for i in range(1, n + 1)]


def initialise(directory: Path, name: str, n: int) -> dict:
    keys = slots(n)
    folder = releases.private_folder(directory, name, create=True)
    forms.write(folder / "brief.tsv", BRIEF, [{"slots": n, "language": "en-GB"}])
    forms.write(folder / "authors.tsv", AUTHOR, keys)
    text = releases.private_folder(folder, "text", create=True)
    for row in keys:
        (text / (row["draft"] + ".txt")).touch(exist_ok=False)
    return {"scope": SCOPE, "directory": str(folder), "blank_slots": n}


def description(path: Path, row: dict) -> str | None:
    """Only the first line is a description. Keep the author's scope note private."""
    if releases.regular(path).stat().st_size > 16384:
        raise ValueError("oversized draft")
    data = path.read_bytes()
    if row["status"] == "withdrawn":
        if data or row["draft_sha256"] or row["evidence_sha256"]:
            raise ValueError("withdrawn slots must have empty text and no evidence or draft hashes")
        return None
    if row["status"] != "original":
        raise ValueError("record original or withdrawn for every slot")
    forms.check_digest(row["evidence_sha256"])
    if hashlib.sha256(data).hexdigest() != row["draft_sha256"]:
        raise ValueError("draft differs from the author's recorded bytes")
    if row["draft_sha256"] == row["evidence_sha256"]:
        raise ValueError("authorship requires a separate signed record")
    lines = data.decode("utf-8").replace("\r\n", "\n").removesuffix("\n").split("\n")
    if len(lines) != 2:
        raise ValueError("supply one original description and one separate private scope note")
    sources.checked_text(lines[1])
    return sources.checked_text(lines[0])


def check_registration(folder: Path, receipt: Receipt | None) -> None:
    marker = folder / "commission.json"
    if (marker.exists() or marker.is_symlink()) != (receipt is not None):
        raise ValueError("registered batches require the audited commission with --room and --archive")


def intake(folder: Path) -> tuple[str, dict, dict, forms.Frozen]:
    original = releases.digest(releases.regular(folder / "brief.tsv"))
    brief, = forms.read(folder / "brief.tsv", BRIEF)
    forms.check_digest(brief["brief_sha256"])
    if brief["language"] != "en-GB" or not brief["slots"].isascii() or not brief["slots"].isdigit():
        raise ValueError("expected an en-GB brief and slot count")
    expected = slots(int(brief["slots"]))
    text = releases.private_folder(folder, "text", create=False)
    paths = [text / (r["draft"] + ".txt") for r in expected]
    if set(text.iterdir()) != set(paths):
        raise ValueError("missing or unexpected draft files")
    files = [folder / "brief.tsv", folder / "authors.tsv", *paths]
    marker = folder / "commission.json"
    if marker.exists() or marker.is_symlink():
        files.append(marker)
    inputs = forms.Frozen(folder, files)
    if inputs.checksums["brief.tsv"] != original:
        raise ValueError("brief changed during intake")
    authors, descriptions = {}, {}
    rows = forms.matched(folder / "authors.tsv", AUTHOR, expected, limit=LIMIT)
    for n, (row, path) in enumerate(zip(rows, paths, strict=True), 2):
        try:
            if (row["setting"] not in study.SETTINGS
                    or row["domain"] not in {"observation", "procedure", "finding", "other"}
                    or row["nation"] not in {"England", "Scotland", "Wales", "NI"}):
                raise ValueError("invalid setting, domain or nation")
            evidence.day(row["date"])
            key = row["draft"]
            authors[key] = (row, review.timed(row, row["status"]))
            value = description(path, row)
            if value is not None:
                descriptions[key] = value
        except ValueError as exc:
            raise ValueError(f"authors.tsv:{n}: {exc}") from exc
    return brief["brief_sha256"], authors, descriptions, inputs


def manifest(folder: Path, descriptions: dict, inputs: forms.Frozen, snapshot: dict) -> dict:
    index = gaps.Index(snapshot, "en-GB")
    groups = defaultdict(list)
    for key, text in descriptions.items():
        groups[triage.token_key(text)].append(key)
    checks = []
    for key, text in descriptions.items():
        checks.append({
            "draft": key, "description_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "possible_oct": index.matches(text),
            "possible_drafts": [other for other in groups[triage.token_key(text)] if other != key],
        })
    return {
        "schema": 1, "scope": SCOPE, "batch": folder.name, "language": "en-GB",
        "inputs_sha256": inputs.sha256, "snapshot_sha256": gaps.snapshot_digest(snapshot),
        "checks": checks,
    }


def assess(folder: Path, fixed: dict, authors: dict, checks: list[dict]) -> tuple[dict, list[dict], list[dict]]:
    people = {author.person for _, author in authors.values()}
    references = {key: {row["draft_sha256"], row["evidence_sha256"]} for key, (row, _) in authors.items()}
    votes = defaultdict(dict)
    responses = []
    effort = defaultdict(Counter)
    reasons = Counter()

    def record(role, entry):
        effort[role].update(assessments=1, active_seconds=entry.active, rework_seconds=entry.rework,
                            wait_seconds=entry.wait)

    for _, author in authors.values():
        record("author", author)
    for role in ROLES:
        path = folder / f"{role}.tsv"
        for i, row in enumerate(forms.matched(path, FIXED + RESPONSE, fixed[role], limit=LIMIT), 2):
            if not any(row[field] for field in RESPONSE):
                continue
            if row["person"] in people or row["reason"] not in REASONS.get(row["decision"], set()):
                raise ValueError(f"{path.name}:{i}: author conflict or invalid decision and reason")
            forms.check_digest(row["evidence_sha256"])
            used = references[row["draft"]]
            if row["evidence_sha256"] in used:
                raise ValueError(f"{path.name}:{i}: each reviewer needs a separate signed record")
            used.add(row["evidence_sha256"])
            entry = review.timed(row, row["decision"], row["reason"])
            votes[row["draft"]][role] = entry
            responses.append(row)
            record(role, entry)
            reasons[entry.reason] += 1
    statuses = []
    disputes = 0
    awaiting = Counter()
    for item in checks:
        key = item["draft"]
        try:
            outcome = review.resolve(votes[key], roles=ROLES)
        except ValueError as exc:
            raise ValueError(f"{key}: {exc}") from exc
        state = outcome.state
        if state == "propose" and (item["possible_drafts"] or item["possible_oct"]):
            state = "check_neighbours"
        disputes += int(outcome.disputed)
        awaiting.update(outcome.awaiting)
        statuses.append({"draft": key, "state": state,
                         **({"awaiting": outcome.awaiting} if outcome.awaiting else {})})
    states = Counter(r["state"] for r in statuses)
    minutes = {role: (v["active_seconds"] + v["rework_seconds"]) / 60 for role, v in effort.items()}
    panel = sum(minutes.get(role, 0) for role in ROLES)
    # Include withdrawals in writing effort, and time spent on holds and exclusions in panel effort.
    # Do not describe an incomplete panel as a cheap review.
    complete = not awaiting
    return {
        "states": states, "disagreements": disputes, "panel_awaiting": awaiting,
        "reasons_across_assessments": reasons, "effort_by_role": effort,
        "person_hours": sum(v["active_seconds"] + v["rework_seconds"] for v in effort.values()) / 3600,
        "first_pass": {
            "withdrawal_percent": 100 * (len(authors) - len(checks)) / len(authors),
            "writing_minutes_per_slot": minutes["author"] / len(authors),
            "panel_minutes_per_submission": panel / len(checks) if complete and checks else None,
            "total_minutes_per_unflagged_proposal": (minutes["author"] + panel) / states["propose"]
            if complete and states["propose"] else None,
        },
    }, responses, statuses


def read_batch(folder: Path, *, freeze: bool = False, snapshot: dict | None = None, expect: str | None = None,
               receipt: Receipt | None = None) -> Batch:
    check_registration(folder, receipt)
    brief, authors, descriptions, originals = intake(folder)
    if receipt and (receipt.inputs.folder != folder or receipt.inputs.checksums != originals.checksums):
        raise ValueError("panel work differs from the audited return")
    doc = manifest(folder, descriptions, originals, gaps.load_snapshot("en-GB") if snapshot is None else snapshot)
    if receipt:
        doc["audit_sha256"] = receipt.audit_sha256
    data = (json.dumps(doc, indent=2, sort_keys=True) + "\n").encode()
    checksum = hashlib.sha256(data).hexdigest()
    fixed = {role: [{"draft": key, "role": role, "manifest_sha256": checksum}
                    for key in descriptions] for role in ROLES}
    originals.check()
    panel = releases.private_folder(folder, "panel", create=freeze)
    if freeze:
        (panel / "manifest.json").write_bytes(data)
        for role, expected in fixed.items():
            forms.write(panel / f"{role}.tsv", FIXED + RESPONSE, expected)
    paths = [folder / f for f in originals.checksums]
    paths.extend([panel / "manifest.json", *(panel / f"{r}.tsv" for r in ROLES)])
    inputs = forms.Frozen(folder, paths, expect)
    if (inputs.checksums["panel/manifest.json"] != checksum
            or not originals.checksums.items() <= inputs.checksums.items()):
        raise ValueError("frozen inputs, OCT snapshot or review manifest changed")
    result, responses, statuses = assess(panel, fixed, authors, doc["checks"])
    report = {
        "scope": SCOPE, "commissioned": len(authors), "submitted": len(descriptions),
        "commission_checked": receipt is not None,
        "withdrawn": len(authors) - len(descriptions),
        "submitted_by_domain": Counter(authors[key][0]["domain"] for key in descriptions),
        "submitted_by_setting": Counter(authors[key][0]["setting"] for key in descriptions),
        "submitted_by_nation": Counter(authors[key][0]["nation"] for key in descriptions),
        "with_possible_oct": sum(bool(item["possible_oct"]) for item in doc["checks"]),
        "with_possible_drafts": sum(bool(item["possible_drafts"]) for item in doc["checks"]),
        **result,
    }
    return Batch(folder.name, brief, doc["snapshot_sha256"], authors, descriptions, responses, statuses,
                 inputs, report, receipt)


def original_record(docs: evidence.Archive, name: str, brief: str, row: dict) -> None:
    docs.record(row["evidence_sha256"], (
        "original", name, brief, row["draft"], "en-GB", row["person"], row["date"],
        row["setting"], row["domain"], row["nation"], row["draft_sha256"], "CC-BY-4.0",
    ))


def archived(batches: list[Batch], archive: Path) -> tuple[evidence.Archive, date]:
    """Verify the brief and each declaration in the custodian's archive. No signature checks."""
    writers = {person.person for batch in batches for _, person in batch.authors.values()}
    if any(row["person"] in writers for batch in batches for row in batch.responses):
        raise ValueError("use separate writers and panel members across all batches")
    receipts = [b.receipt for b in batches if b.receipt]
    unavailable = {p for receipt in receipts for p in receipt.unavailable}
    if any(row["person"] in unavailable for batch in batches for row in batch.responses):
        raise ValueError("keep the original panel separate from commissioning and outside teams")
    panel_after = max((r.reviewed for r in receipts), default=date.min)
    reserved = {v for batch in batches for v in batch.inputs.checksums.values()}
    reserved.update(evidence.digest(text.encode()) for batch in batches for text in batch.descriptions.values())
    reserved.update(a.sha256 for assets in releases.GROUPS.values() for a in assets)
    docs = evidence.Archive(archive, reserved)
    briefs = {}
    latest = panel_after
    for batch in batches:
        if batch.brief not in briefs:
            briefs[batch.brief] = docs.record(batch.brief, ("brief", "en-GB"), dated=True)
        written = date.min
        for key, (row, _) in batch.authors.items():
            stamp = evidence.day(row["date"])
            if stamp < briefs[batch.brief]:
                raise ValueError("work predates its original brief")
            written = max(written, stamp)
            if key in batch.descriptions:
                original_record(docs, batch.name, batch.brief, row)
        latest = max(latest, written)
        # assess() returns the two reviewer files before the adjudicator file.
        first_reviews = {}
        for answer in batch.responses:
            key = answer["draft"]
            when = docs.record(answer["evidence_sha256"], (
                "panel", answer["manifest_sha256"], key, answer["role"], answer["person"],
                answer["decision"], answer["reason"],
            ), dated=True)
            if when < max(written, panel_after) or (answer["role"] == "adjudicator" and when < first_reviews[key]):
                raise ValueError("panel record predates the batch or the assessments in dispute")
            first_reviews[key] = max(first_reviews.get(key, written), when)
            latest = max(latest, when)
    return docs, latest


def recheck(batches: list[Batch], docs: evidence.Archive | None) -> None:
    if docs is not None:
        current = gaps.snapshot_digest(gaps.load_snapshot("en-GB"))
        if any(batch.snapshot_sha256 != current for batch in batches):
            raise ValueError("OCT snapshot changed during archive check")
        docs.recheck()
    for batch in batches:
        batch.check()


def run(directory: Path, action: str, name: str, *, count: int | None = None, route: str | None = None,
        archive: Path | None = None, expect: str | None = None, room: tuple[str, str, str, str] | None = None) -> dict:
    if action != "check" and (route is not None or expect is not None):
        raise ValueError("use --route or --expect with check only")
    if expect is not None and archive is None:
        raise ValueError("use --expect with check only and supply --archive")
    if room is not None and archive is None:
        raise ValueError("--room requires --archive")
    if archive is not None and not (action == "check" or (action == "freeze" and room is not None)):
        raise ValueError("use --archive with check only unless freezing with --room")
    if action == "init" and count is not None:
        return initialise(directory, name, count)
    if action not in {"freeze", "check"} or count is not None:
        raise ValueError("use --count with init only")
    folder = releases.private_folder(directory, name, create=False)
    record = None
    if room is not None:
        from . import clean_room
        record = clean_room.audited(directory, archive, room)
    batch = read_batch(folder, freeze=action == "freeze", expect=expect,
                       receipt=record.receipt(name) if record else None)
    report = batch.report
    docs = None
    if archive is not None:
        docs, _ = archived([batch], archive)
        report = {**report, "inputs_sha256": batch.inputs.sha256, "archived_documents": len(docs.documents)}
    recheck([batch], docs)
    if record:
        record.check()
    if route is not None:
        triage.route(folder / "panel", route, batch.inputs, batch.statuses)
    return report


def register(commands) -> None:
    cmd = commands.add_parser("authoring", help="Collect original human drafts privately, independently of catalogues")
    cmd.add_argument("action", choices=("init", "freeze", "check"))
    cmd.add_argument("name", help="Private batch directory name")
    cmd.add_argument("--count", type=int, help="Blank slots to create at init, 1 to 500")
    cmd.add_argument("--route", help="New private subdirectory under panel for individual statuses")
    cmd.add_argument("--archive", type=Path, help="Check the dated brief, writer and panel records in a private archive")
    cmd.add_argument("--room", nargs=4, metavar=("ROOM", "ISSUE", "INPUTS", "AUDIT"),
                      help="Required with --archive to freeze and check a registered commission")
    cmd.add_argument("--unregistered-fixture", action="store_true",
                     help="Explicitly rehearse the legacy forms without a commissioned batch")
    cmd.add_argument("--expect", help="Independently retained inputs_sha256 from a previous archive check")
    cmd.set_defaults(run=dispatch)


def dispatch(args: argparse.Namespace) -> dict:
    if args.unregistered_fixture and (args.action == "init" or args.room):
        raise ValueError("--unregistered-fixture is only for standalone freeze and check without --room")
    if args.action != "init" and not args.room and not args.unregistered_fixture:
        raise ValueError("supply --room and --archive or explicitly select --unregistered-fixture")
    return run(releases.workspace(), args.action, args.name, count=args.count, route=args.route,
               archive=args.archive.expanduser() if args.archive else None, expect=args.expect, room=args.room)
