# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Reconcile original work with the independently retained commission before any panel comparison."""

import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from . import authoring, commission, evidence, forms, releases, review

MAX_LOG = 16 * 1024 * 1024


def sessions(issue: commission.Issue) -> list[dict]:
    expected = [{k: p[k] for k in commission.SESSION[:2]} for p in issue.plan.packets]
    rows = list(forms.matched(issue.plan.folder / "sessions.tsv", commission.SESSION, expected, limit=authoring.LIMIT))
    if any(row["status"] == "hold" for row in rows):
        raise ValueError("commission on hold: isolate all packets, drafts and subsequent work")
    if any(row["status"] not in {"", "complete"} for row in rows):
        raise ValueError("unrecognised access status: stop for investigation")
    return rows


def session_record(issue: commission.Issue, row: dict, submitted: dict) -> date:
    plan = issue.plan
    who = row["person"]
    opened, closed = evidence.day(row["opened"]), evidence.day(row["closed"])
    if not issue.date <= opened <= closed:
        raise ValueError("access must follow issue and end on or after opening")
    citations = []
    for slot in plan.writers[who]:
        name, key = slot["batch"], slot["draft"]
        author = submitted[name][key]
        if author["person"] != who or not opened <= evidence.day(author["date"]) <= closed:
            raise ValueError("returned work differs from the assigned writer or recorded access dates")
        citations.append((name, *(author[k] for k in authoring.AUTHOR)))
    fields = (issue.sha256, who, row["packet_sha256"], row["opened"], row["closed"])
    plan.docs.check(row["log_sha256"], limit=MAX_LOG)
    returned = plan.docs.record(row["return_sha256"], ("return", *fields), dated=True, citations=tuple(citations))
    verified = plan.docs.record(row["access_sha256"], (
        "access", *fields, row["log_sha256"], row["return_sha256"], plan.person("custodian"),
    ), dated=True)
    if not closed <= returned <= verified:
        raise ValueError("return and access review must follow closure in order")
    return verified


def effort(plan: commission.Plan) -> Counter:
    expected = [{"person": p} for p in sorted(plan.people) if plan.people[p] != "outside"]
    total = Counter()
    for row in forms.matched(plan.folder / "effort.tsv", commission.EFFORT, expected):
        for key in authoring.TIME:
            total[key] += review.seconds(row[key], positive=key == "active_seconds")
    return total


@dataclass
class Return:
    issue: commission.Issue
    inputs: forms.Frozen
    batches: dict[str, forms.Frozen]
    sha256: str
    audit_sha256: str | None
    audited: date | None
    report: dict

    def receipt(self, batch: str) -> authoring.Receipt:
        if not self.audit_sha256 or not self.audited or batch not in self.batches:
            raise ValueError("batch requires its own audited return")
        return authoring.Receipt(self.batches[batch], self.audit_sha256, self.audited, set(self.issue.plan.people))

    def check(self) -> None:
        self.issue.check()
        self.inputs.check()
        for frozen in self.batches.values():
            folder = frozen.folder
            text = releases.private_folder(folder, "text", create=False)
            if {p.name for p in text.iterdir()} != {n[5:] for n in frozen.checksums if n.startswith("text/")}:
                raise ValueError("unexpected files in returned work")
            frozen.check()


def returned(folder: Path, archive: Path, issue_sha256: str,
             expect: str | None = None, audit: str | None = None) -> Return:
    if audit is not None and expect is None:
        raise ValueError("supply the retained return fingerprint with --expect before checking the audit")
    issue = commission.issued(folder, archive, create=False, expect=issue_sha256)
    plan = issue.plan
    inputs = forms.Frozen(folder, [folder / "sessions.tsv", folder / "effort.tsv"])
    rows = sessions(issue)
    if any(row["status"] != "complete" for row in rows):
        raise ValueError("account for every writer, including withdrawals, before checking returns")
    total = effort(plan)
    batches = {}
    submitted = {}
    plan.docs.used.update({issue.sha256, evidence.digest(plan.manifest), *inputs.checksums.values(),
                           *issue.approvals.checksums.values(), *(p["packet_sha256"] for p in plan.packets)})
    for batch in plan.batches:
        name = batch["batch"]
        root = releases.private_folder(folder.parent, name, create=False)
        if expect is None and ((root / "panel").exists() or (root / "panel").is_symlink()):
            raise ValueError("freeze returns before the panel sees drafts; use --expect for replay")
        brief, authors, descriptions, frozen = authoring.intake(root)
        if brief != batch["brief_sha256"] or frozen.checksums["brief.tsv"] != batch["brief_form_sha256"]:
            raise ValueError("changed brief form during intake")
        batches[name] = frozen
        submitted[name] = {key: row for key, (row, _) in authors.items()}
        plan.docs.used.update(frozen.checksums.values())
        plan.docs.used.update(evidence.digest(s.encode()) for s in descriptions.values())
    originals = 0
    for name, records in submitted.items():
        for author in records.values():
            if author["status"] == "original":
                authoring.original_record(plan.docs, name, plan.batches[0]["brief_sha256"], author)
                originals += 1
    latest = max(session_record(issue, row, submitted) for row in rows)
    fingerprint = evidence.digest(evidence.encode({
        "schema": 1, "issue_sha256": issue.sha256, "forms": inputs.checksums,
        "batches": {name: frozen.sha256 for name, frozen in batches.items()},
    }))
    if expect is not None and expect != fingerprint:
        raise ValueError("returned work differs from the retained fingerprint")
    audited = None
    if audit is not None:
        audited = plan.docs.record(audit, (
            "audit", folder.name, fingerprint, plan.person("auditor"), "recorded",
        ), dated=True)
        if audited < latest:
            raise ValueError("independent audit predates the access reviews")
    report = {
        **plan.summary(), "issue_sha256": issue.sha256, "inputs_sha256": fingerprint,
        "state": "records_checked" if audited else "awaiting_audit",
        "submitted": originals, "archived_documents": len(plan.docs.documents),
        "additional_seconds": total, "additional_person_hours": (total["active_seconds"] + total["rework_seconds"]) / 3600,
    }
    result = Return(issue, inputs, batches, fingerprint, audit, audited, report)
    result.check()
    return result


def audited(directory: Path, archive: Path, room: tuple[str, str, str, str]) -> Return:
    name, issued, inputs, audit = room
    for digest in (issued, inputs, audit):
        forms.check_digest(digest)
    return returned(releases.private_folder(directory, name, create=False), archive, issued, inputs, audit)


def replay(directory: Path, archive: Path, rooms: list[tuple[str, str, str, str]], names: list[str]) -> list[Return]:
    """Tie every named batch to exactly one reviewed return, including batches with only withdrawals."""
    if not 1 <= len(rooms) <= len(names) <= commission.MAX_BATCHES or len(set(names)) != len(names):
        raise ValueError("supply all commissioned batches exactly once")
    records = []
    assigned = set()
    roles = {}
    seen, briefs, reserved = set(), set(), set()
    for room in sorted(rooms):
        record = audited(directory, archive, room)
        if assigned.intersection(record.batches):
            raise ValueError("a batch cannot belong to two commissions")
        assigned.update(record.batches)
        brief = record.issue.plan.batches[0]["brief_sha256"]
        docs = record.issue.plan.docs
        exclusive = set(docs.documents) - {brief}
        if exclusive & seen or exclusive & briefs or brief in seen:
            raise ValueError("only the same human brief can be shared across commissions")
        reserved.update(docs.used - docs.documents.keys())
        seen.update(exclusive)
        briefs.add(brief)
        for person, role in record.issue.plan.people.items():
            if roles.setdefault(person, role) != role:
                raise ValueError("keep roles separate across all commissions")
        records.append(record)
    if assigned != set(names):
        raise ValueError("supply all commissioned batches exactly once")
    if reserved & (seen | briefs):
        raise ValueError("commission evidence cannot reuse another batch's draft, packet or working file")
    return records


def round_manifest(rooms: list[tuple[str, str, str, str]], names: list[str]) -> dict:
    """One stable set of audited returns, fixed before any joint panel work."""
    return {
        "schema": 1, "batches": sorted(names),
        "commissions": [
            {"room": r, "issue_sha256": i, "inputs_sha256": v, "audit_sha256": a} for r, i, v, a in sorted(rooms)
        ],
    }


def ready(args: argparse.Namespace) -> dict:
    directory = releases.workspace()
    records = replay(directory, args.archive.expanduser(), args.room, args.batch)
    digest = evidence.digest(evidence.encode(round_manifest(args.room, args.batch)))
    if args.expect is not None and digest != args.expect:
        raise ValueError("commission round differs from the retained fingerprint")
    for record in records:
        record.check()
        if args.expect is None:
            for batch in record.batches:
                panel = directory / batch / "panel"
                if panel.exists() or panel.is_symlink():
                    raise ValueError("fix the complete round before starting any panel; use --expect for replay")
    return {
        "scope": commission.SCOPE, "commissions": len(records), "batches": len(args.batch),
        "slots": sum(r.report["slots"] for r in records),
        "submitted": sum(r.report["submitted"] for r in records),
        "latest_audit": max(r.audited for r in records).isoformat(), "round_sha256": digest,
    }


def register(commands) -> None:
    cmd = commands.add_parser("clean-room", help="Rehearse isolated personal packets and check original returns")
    stages = cmd.add_subparsers(dest="action", required=True)
    joint = stages.add_parser("ready", help="Check the full set of audited commissions together before any panel")
    joint.add_argument("--archive", type=Path, required=True, help="Independent digest-named archive")
    joint.add_argument("--room", nargs=4, action="append", required=True, metavar=("ROOM", "ISSUE", "INPUTS", "AUDIT"))
    joint.add_argument("--batch", action="append", required=True, help="Repeat for every batch in the joint round")
    joint.add_argument("--expect", help="Independently retained round_sha256 for replay")
    joint.set_defaults(run=ready)
    for stage, description in (
        ("init", "Register existing blank authoring batches with one common brief"),
        ("plan", "Check disclosures and prepare private packets for inspection"),
        ("issue", "Check dated approvals for the retained plan, without sending anything"),
        ("hold", "Stop this commission locally, even if the returns are incomplete"),
        ("verify", "Replay the issue and check for a declared hold without reading drafts"),
        ("check", "Reconcile returned work and access records before panel review"),
    ):
        action = stages.add_parser(stage, help=description)
        action.add_argument("name", help="Private commission directory name")
        if stage == "init":
            action.add_argument("--batch", action="append", required=True, help="Blank authoring batch; repeat for each")
            action.add_argument("--boundary", required=True, help="Digest of the signed scope and exclusions")
        elif stage != "hold":
            action.add_argument("--archive", type=Path, required=True, help="Independent digest-named archive")
        if stage == "issue":
            action.add_argument("--plan", required=True, help="Independently retained plan_sha256")
        if stage in {"verify", "check"}:
            action.add_argument("--issue", required=True, help="Independently retained issue_sha256")
        if stage == "check":
            action.add_argument("--expect", help="Independently retained inputs_sha256 from the first check")
            action.add_argument("--audit", help="Digest of the signed closing review; requires --expect")
        action.set_defaults(run=dispatch)


def dispatch(args: argparse.Namespace) -> dict:
    directory = releases.workspace()
    if args.action == "init":
        return commission.initialise(directory, args.name, args.batch, args.boundary)
    folder = releases.private_folder(directory, args.name, create=False)
    if args.action == "hold":
        releases.regular(folder / "batches.tsv")
        (folder / "hold").touch(mode=0o600, exist_ok=False)
        return {"scope": commission.SCOPE, "state": "hold"}
    archive = args.archive.expanduser()
    if args.action == "plan":
        return commission.prepare(folder, archive, create=True, blank=True).summary()
    if args.action == "check":
        return returned(folder, archive, args.issue, args.expect, args.audit).report
    create = args.action == "issue"
    issue = commission.issued(folder, archive, create=create, expect=args.plan if create else args.issue)
    fixed = forms.Frozen(folder, [folder / "sessions.tsv"])
    sessions(issue)
    issue.check()
    fixed.check()
    return {**issue.plan.summary(), "issue_sha256": issue.sha256}
