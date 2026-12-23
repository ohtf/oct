# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Allocate fictional tasks and collect blinded judgements. No clinical text or codes."""

import argparse
import csv
import hashlib
import re
import secrets
from collections import Counter
from pathlib import Path

from . import outcomes, releases, review

SETTINGS = ("gp", "emergency", "discharge", "community-mental-health", "laboratory", "medicines")
DESIGN = ("mode", "protocol_sha256", "oct_sha256", "comparator_sha256", "permission_sha256")
OPERATORS = ("setting", "first", "second")
TASK = ("task", "setting", "kind", "author", "site", "family", "nation", "rare", "high_risk", "rubric_sha256")
ATTEMPT = ("attempt", "task", "system", "action", "seconds", "answer_sha256")
GRADE = ("token", "person", "judgement", "severity", "unblinded", "seconds")
EXPERT = ("token", "person", "search", "seconds")
LOCK = ("inputs_sha256", "seed")


def write(path: Path, fields: tuple, rows) -> None:
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read(path: Path, fields: tuple) -> list[dict]:
    if releases.regular(path).stat().st_size > 128 * 1024:
        raise ValueError(f"{path.name}: oversized form")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", strict=True)
        if reader.fieldnames != list(fields):
            raise ValueError(f"{path.name}: unexpected columns")
        rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise ValueError(f"{path.name}: incomplete or extra columns")
    return rows


def alias(value: str) -> str:
    if not re.fullmatch("[a-z][a-z0-9-]{1,31}", value):
        raise ValueError("use a stable alias, starting with a letter")
    return value


def check_digest(value: str) -> None:
    if not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("missing or invalid SHA-256")


def initialise(directory: Path, name: str, paired: bool) -> dict:
    folder = releases.private_folder(directory, name, create=True)
    write(folder / "design.tsv", DESIGN, [{"mode": "paired" if paired else "oct"}])
    write(folder / "operators.tsv", OPERATORS, ({"setting": s} for s in SETTINGS))
    write(folder / "tasks.tsv", TASK, (
        {"task": "t" + secrets.token_hex(8), "setting": s, "kind": kind}
        for s in SETTINGS for kind in ["answerable"] * 16 + ["control"] * 4
    ))
    return {"directory": str(folder), "tasks": 120, "next": "Complete the design, operator and task metadata."}


def design(folder: Path) -> tuple[bool, dict, dict]:
    spec, = read(folder / "design.tsv", DESIGN)
    if spec["mode"] not in {"oct", "paired"}:
        raise ValueError("expected oct or paired design")
    paired = spec["mode"] == "paired"
    for key in DESIGN[1:]:
        if paired or key in ("protocol_sha256", "oct_sha256"):
            check_digest(spec[key])
        elif spec[key]:
            raise ValueError("unexpected comparator data in OCT-only study")
    if spec["oct_sha256"] == spec["comparator_sha256"]:
        raise ValueError("systems require distinct snapshot manifests")
    teams = {}
    for s, row in zip(SETTINGS, read(folder / "operators.tsv", OPERATORS), strict=True):
        if row["setting"] != s:
            raise ValueError("missing or reordered operator panel")
        teams[s] = (alias(row["first"]), alias(row["second"]))
    operators = {person for pair in teams.values() for person in pair}
    if len(operators) != 2 * len(SETTINGS):
        raise ValueError("use two independent operators per setting")
    tasks = {}
    digests = set()
    for i, row in enumerate(read(folder / "tasks.tsv", TASK), 2):
        key = row["task"]
        if (not re.fullmatch("t[0-9a-f]{16}", key) or key in tasks
                or row["setting"] not in SETTINGS or row["kind"] not in {"answerable", "control"}
                or row["nation"] not in {"England", "Scotland", "Wales", "NI"}
                or {row["rare"], row["high_risk"]} - {"yes", "no"}
                or alias(row["author"]) in operators or row["rubric_sha256"] in digests):
            raise ValueError(f"tasks.tsv:{i}: inconsistent task, repeated rubric or operator conflict")
        alias(row["family"])
        alias(row["site"])
        check_digest(row["rubric_sha256"])
        digests.add(row["rubric_sha256"])
        tasks[key] = row
    for setting in SETTINGS:
        group = [row for row in tasks.values() if row["setting"] == setting]
        if Counter(row["kind"] for row in group) != {"answerable": 16, "control": 4}:
            raise ValueError(f"{setting}: need 16 answerable tasks and four controls")
        for marker in ("rare", "high_risk"):
            if not any(r[marker] == "yes" and r["kind"] == "answerable" for r in group):
                raise ValueError(f"{setting}: missing {marker} answerable task")
    return paired, teams, tasks


def token(seed: str, purpose: str, key: str) -> str:
    """Order and mask independently in each stage, reproducibly from the custodian's seed."""
    return "x" + hashlib.sha256(f"{seed}:{purpose}:{key}".encode()).hexdigest()[:32]


def fingerprint(folder: Path, inputs: list[Path]) -> str:
    hashes = "".join(f"{path.relative_to(folder)}:{releases.digest(releases.regular(path))}\n" for path in inputs)
    return hashlib.sha256(hashes.encode()).hexdigest()


def stage(folder: Path, name: str, inputs: list[Path], create: bool) -> tuple[Path, str]:
    digest = fingerprint(folder, inputs)
    dest = releases.private_folder(folder, name, create=create)
    path = dest / "lock.tsv"
    if create:
        write(path, LOCK, [{"inputs_sha256": digest, "seed": secrets.token_hex(32)}])
    lock, = read(path, LOCK)
    if lock["inputs_sha256"] != digest:
        raise ValueError(f"{name}: frozen inputs changed")
    check_digest(lock["seed"])
    return dest, digest + lock["seed"]


def allocation(seed: str, paired: bool, tasks: dict) -> dict[str, list[dict]]:
    result = {}
    for setting in SETTINGS:
        files = [f"{setting}-{i}.tsv" for i in (1, 2)]
        for filename in files:
            result[filename] = []
        for kind in ("answerable", "control"):
            group = [k for k, r in tasks.items() if r["setting"] == setting and r["kind"] == kind]
            for n, key in enumerate(sorted(group, key=lambda k: token(seed, "assign", k))):
                for arm, system in enumerate(("oct", "comparator") if paired else ("oct",)):
                    result[files[(n + arm) % 2]].append({
                        "attempt": token(seed, system, key), "task": key, "system": system,
                    })
        for filename in files:
            result[filename].sort(key=lambda row: row["attempt"])
    return result


def matched(path: Path, fields: tuple, expected: list[dict]):
    rows = read(path, fields)
    if len(rows) != len(expected):
        raise ValueError(f"{path.name}: wrong number of rows")
    for i, (row, fixed) in enumerate(zip(rows, expected, strict=True), 2):
        if any(row[k] != v for k, v in fixed.items()):
            raise ValueError(f"{path.name}:{i}: changed or reordered assignment")
        yield row


def attempts(folder: Path, assigned: dict[str, list[dict]]) -> dict:
    answers = {}
    for filename, expected in assigned.items():
        for row in matched(folder / filename, ATTEMPT, expected):
            action = row["action"]
            elapsed = review.seconds(row["seconds"], positive=True)
            if (action not in {"selected", "abstained", "timeout"} or elapsed > 90
                    or (action == "timeout" and elapsed != 90) or row["attempt"] in answers):
                raise ValueError(f"{filename}: invalid action, time or repeated attempt")
            if action == "selected":
                check_digest(row["answer_sha256"])
            elif row["answer_sha256"]:
                raise ValueError(f"{filename}: unexpected answer without a selection")
            answers[row["attempt"]] = row
    return answers


def forms(seed: str, answers: dict, tasks: dict) -> tuple[dict, dict]:
    key = {token(seed, "blind", a): row for a, row in answers.items()}
    if len(key) != len(answers):
        raise ValueError("repeated blind token")
    order = {}
    for role in ("assessor-a", "assessor-b", "expert"):
        order[role] = [
            {"token": k} for k in sorted(key, key=lambda k: token(seed, role, k))
            if role != "expert" or tasks[key[k]["task"]]["kind"] == "answerable"
        ]
    return key, order


def assessments(folder: Path, order: dict, key: dict, tasks: dict, busy: set) -> dict:
    results = {}
    for role, expected in order.items():
        fields = EXPERT if role == "expert" else GRADE
        people = set()
        entries = {}
        for row in matched(folder / f"{role}.tsv", fields, expected):
            person = alias(row["person"])
            if person in busy:
                raise ValueError(f"{role}: study roles must be independent")
            people.add(person)
            answer = key[row["token"]]
            review.seconds(row["seconds"], positive=True)
            if role == "expert":
                if row["search"] not in {"single", "composed", "absent", "uncertain"}:
                    raise ValueError("expected an expert search result")
            else:
                outcomes.check_grade(row, answer, tasks[answer["task"]])
            entries[row["token"]] = row
        results[role] = entries
        busy.update(people)
    return results


def run(directory: Path, name: str, step: str, paired: bool = False) -> dict:
    if step == "init":
        return initialise(directory, name, paired)
    if step not in {"allocate", "blind", "adjudicate", "score"}:
        raise ValueError("unexpected study stage")
    folder = releases.private_folder(directory, name, create=False)
    paired, teams, tasks = design(folder)
    inputs = [folder / f"{n}.tsv" for n in ("design", "operators", "tasks")]
    schedules, seed = stage(folder, "allocation", inputs, step == "allocate")
    assigned = allocation(seed, paired, tasks)
    if step == "allocate":
        for filename, rows in assigned.items():
            write(schedules / filename, ATTEMPT, rows)
        return {"operators": len(assigned), "attempts": sum(map(len, assigned.values()))}

    answers = attempts(schedules, assigned)
    inputs = [schedules / n for n in ("lock.tsv", *assigned)]
    grading, seed = stage(folder, "grading", inputs, step == "blind")
    key, order = forms(seed, answers, tasks)
    master = [{"token": k, "attempt": r["attempt"], "task": r["task"]} for k, r in sorted(key.items())]
    columns = ("token", "attempt", "task")
    if step == "blind":
        write(grading / "private-key.tsv", columns, master)
        for role, rows in order.items():
            write(grading / f"{role}.tsv", EXPERT if role == "expert" else GRADE, rows)
        return {"attempts_to_grade": len(key), "expert_searches": len(order["expert"])}

    if read(grading / "private-key.tsv", columns) != master:
        raise ValueError("changed private key")
    busy = {person for pair in teams.values() for person in pair} | {r["author"] for r in tasks.values()}
    votes = assessments(grading, order, key, tasks, busy)
    inputs = [grading / f"{n}.tsv" for n in ("lock", "private-key", *order)]
    disputes, seed = stage(folder, "disputes", inputs, step == "adjudicate")
    disputed = [k for k in key if outcomes.disagree(votes["assessor-a"][k], votes["assessor-b"][k])]
    work = [{"token": k} for k in sorted(disputed, key=lambda k: token(seed, "third", k))]
    if step == "adjudicate":
        write(disputes / "adjudicator.tsv", GRADE, work)
        return {"disputes": len(work), "severe_flags": outcomes.severe_count(votes)}
    votes.update(assessments(disputes, {"adjudicator": work}, key, tasks, busy))
    report = outcomes.summary(SETTINGS, tasks, key, votes, paired)
    # Earlier lock files form a chain to the frozen design. Preserve the last
    # link only on successful scoring, including when there are no disputes.
    completed = disputes / "scored.tsv"
    final = [{"inputs_sha256": fingerprint(folder, [disputes / "lock.tsv", disputes / "adjudicator.tsv"])}]
    if not completed.exists():
        write(completed, ("inputs_sha256",), final)
    if read(completed, ("inputs_sha256",)) != final:
        raise ValueError("final inputs changed after scoring")
    return report


def register(commands) -> None:
    study = commands.add_parser("study", help="Run the independent fictional-task pilot using metadata only")
    steps = study.add_subparsers(dest="step", required=True)
    for step, description in (
        ("init", "Create blank study forms"), ("allocate", "Freeze the plan and allocate tasks"),
        ("blind", "Freeze timed responses and mask assignments"),
        ("adjudicate", "Freeze both assessments and identify disagreements"),
        ("score", "Summarise completed assessments by setting"),
    ):
        cmd = steps.add_parser(step, help=description)
        cmd.add_argument("name", help="Study directory name under .private/pilot")
        if step == "init":
            cmd.add_argument("--paired", action="store_true", help="Two systems, authorised evaluators only")
        cmd.set_defaults(run=dispatch)


def dispatch(args: argparse.Namespace) -> dict:
    return run(releases.workspace(), args.name, args.step, getattr(args, "paired", False))
