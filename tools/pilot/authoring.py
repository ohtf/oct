# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Private intake of independently authored UK descriptions. No external catalogue or assignment."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from . import forms, gaps, releases, review, sources, study, triage

BRIEF = ("slots", "language", "brief_sha256")
TIME = ("active_seconds", "rework_seconds", "wait_seconds")
AUTHOR = ("draft", "person", "setting", "domain", "nation", "date", "status", "draft_sha256", "evidence_sha256", *TIME)
FIXED = ("draft", "role", "manifest_sha256")
RESPONSE = ("person", "decision", "reason", "evidence_sha256", *TIME)
ROLES = ("reviewer-a", "reviewer-b", "adjudicator")
REASONS = {"propose": review.REASONS["propose"], "exclude": review.REASONS["exclude"],
           "hold": review.REASONS["hold"] | {"possible_duplicate"}}
LIMIT = 512 * 1024
SCOPE = "Private original drafts only. No rights clearance, clinical approval or assignment."


def slots(n: int) -> list[dict]:
    if not 1 <= n <= 500:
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


def intake(folder: Path) -> tuple[dict, dict, list[Path]]:
    brief, = forms.read(folder / "brief.tsv", BRIEF)
    forms.check_digest(brief["brief_sha256"])
    if brief["language"] != "en-GB" or not brief["slots"].isascii() or not brief["slots"].isdigit():
        raise ValueError("expected an en-GB brief and slot count")
    expected = slots(int(brief["slots"]))
    text = releases.private_folder(folder, "text", create=False)
    paths = [text / (r["draft"] + ".txt") for r in expected]
    if set(text.iterdir()) != set(paths):
        raise ValueError("missing or unexpected draft files")
    authors, descriptions = {}, {}
    rows = forms.matched(folder / "authors.tsv", AUTHOR, expected, limit=LIMIT)
    for n, (row, path) in enumerate(zip(rows, paths, strict=True), 2):
        try:
            if (row["setting"] not in study.SETTINGS
                    or row["domain"] not in {"observation", "procedure", "finding", "other"}
                    or row["nation"] not in {"England", "Scotland", "Wales", "NI"}):
                raise ValueError("invalid setting, domain or nation")
            try:
                day = date.fromisoformat(row["date"])
            except ValueError:
                raise ValueError("expected the actual date in YYYY-MM-DD format") from None
            if day > date.today() or day.isoformat() != row["date"]:
                raise ValueError("expected the actual date in YYYY-MM-DD format")
            key = row["draft"]
            authors[key] = (row, review.timed(row, row["status"]))
            value = description(path, row)
            if value is not None:
                descriptions[key] = value
        except ValueError as exc:
            raise ValueError(f"authors.tsv:{n}: {exc}") from exc
    return authors, descriptions, [folder / "brief.tsv", folder / "authors.tsv", *paths]


def manifest(folder: Path, descriptions: dict, inputs: list[Path], snapshot: dict) -> dict:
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
        "inputs_sha256": forms.fingerprint(folder, inputs), "snapshot_sha256": gaps.snapshot_digest(snapshot),
        "checks": checks,
    }


def assess(folder: Path, fixed: dict, authors: dict, checks: list[dict], route: str | None) -> dict:
    inputs = forms.Frozen(folder, [folder / "manifest.json", *(folder / f"{r}.tsv" for r in ROLES)])
    people = {author.person for _, author in authors.values()}
    evidence = {key: {row["draft_sha256"], row["evidence_sha256"]} for key, (row, _) in authors.items()}
    votes = defaultdict(dict)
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
            used = evidence[row["draft"]]
            if row["evidence_sha256"] in used:
                raise ValueError(f"{path.name}:{i}: each reviewer needs a separate signed record")
            used.add(row["evidence_sha256"])
            entry = review.timed(row, row["decision"], row["reason"])
            votes[row["draft"]][role] = entry
            record(role, entry)
            reasons[entry.reason] += 1
    statuses = []
    disputes = 0
    for item in checks:
        key = item["draft"]
        try:
            state, dispute = review.resolve(votes[key], roles=ROLES)
        except ValueError as exc:
            raise ValueError(f"{key}: {exc}") from exc
        if state == "propose" and (item["possible_drafts"] or item["possible_oct"]):
            state = "check_neighbours"
        disputes += int(dispute)
        statuses.append({"draft": key, "state": state})
    inputs.check()
    if route is not None:
        triage.route(folder, route, inputs, statuses)
    states = Counter(r["state"] for r in statuses)
    minutes = {role: (v["active_seconds"] + v["rework_seconds"]) / 60 for role, v in effort.items()}
    panel = sum(minutes.get(role, 0) for role in ROLES)
    # Include withdrawals in writing effort, and time spent on holds and exclusions in panel effort.
    # Do not describe an incomplete panel as a cheap review.
    complete = not states["pending"] and not states["needs_adjudication"]
    return {
        "states": states, "disagreements": disputes,
        "reasons_across_assessments": reasons, "effort_by_role": effort,
        "person_hours": sum(v["active_seconds"] + v["rework_seconds"] for v in effort.values()) / 3600,
        "first_pass": {
            "withdrawal_percent": 100 * (len(authors) - len(checks)) / len(authors),
            "writing_minutes_per_slot": minutes["author"] / len(authors),
            "panel_minutes_per_submission": panel / len(checks) if complete and checks else None,
            "total_minutes_per_unflagged_proposal": (minutes["author"] + panel) / states["propose"]
            if complete and states["propose"] else None,
        },
    }


def run(directory: Path, action: str, name: str, *, count: int | None = None, route: str | None = None) -> dict:
    if action == "init" and count is not None and route is None:
        return initialise(directory, name, count)
    if action not in {"freeze", "check"} or count is not None or (route is not None and action != "check"):
        raise ValueError("use --count with init only and --route with check only")
    folder = releases.private_folder(directory, name, create=False)
    authors, descriptions, inputs = intake(folder)
    doc = manifest(folder, descriptions, inputs, gaps.load_snapshot("en-GB"))
    data = (json.dumps(doc, indent=2, sort_keys=True) + "\n").encode()
    checksum = hashlib.sha256(data).hexdigest()
    fixed = {role: [{"draft": key, "role": role, "manifest_sha256": checksum}
                    for key in descriptions] for role in ROLES}
    panel = releases.private_folder(folder, "panel", create=action == "freeze")
    if action == "freeze":
        (panel / "manifest.json").write_bytes(data)
        for role, expected in fixed.items():
            forms.write(panel / f"{role}.tsv", FIXED + RESPONSE, expected)
    elif releases.digest(releases.regular(panel / "manifest.json")) != checksum:
        raise ValueError("frozen inputs, OCT snapshot or review manifest changed")
    return {
        "scope": SCOPE, "commissioned": len(authors), "submitted": len(descriptions),
        "withdrawn": len(authors) - len(descriptions),
        "submitted_by_domain": Counter(authors[key][0]["domain"] for key in descriptions),
        "submitted_by_setting": Counter(authors[key][0]["setting"] for key in descriptions),
        "submitted_by_nation": Counter(authors[key][0]["nation"] for key in descriptions),
        "with_possible_oct": sum(bool(item["possible_oct"]) for item in doc["checks"]),
        "with_possible_drafts": sum(bool(item["possible_drafts"]) for item in doc["checks"]),
        **assess(panel, fixed, authors, doc["checks"], route),
    }


def register(commands) -> None:
    cmd = commands.add_parser("authoring", help="Collect original human drafts privately, independently of catalogues")
    cmd.add_argument("action", choices=("init", "freeze", "check"))
    cmd.add_argument("name", help="Private batch directory name")
    cmd.add_argument("--count", type=int, help="Blank slots to create at init, 1 to 500")
    cmd.add_argument("--route", help="New private subdirectory under panel for individual statuses")
    cmd.set_defaults(run=dispatch)


def dispatch(args: argparse.Namespace) -> dict:
    return run(releases.workspace(), args.action, args.name, count=args.count, route=args.route)
