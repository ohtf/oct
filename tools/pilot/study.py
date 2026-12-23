# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Allocate fictional tasks and collect blinded judgements. No clinical text or codes."""

import argparse
import hashlib
import re
import secrets
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from . import outcomes, releases, review
from .forms import alias, check_digest, fingerprint, matched, read, write

SETTINGS = ("gp", "emergency", "discharge", "community-mental-health", "laboratory", "medicines")
ANSWERABLE, CONTROLS = 16, 4
MAX_SECONDS = 90
DESIGN = ("mode", "protocol_sha256", "oct_sha256", "comparator_sha256", "permission_sha256")
OPERATORS = ("setting", "first", "second")
TASK = ("task", "setting", "kind", "author", "site", "family", "nation", "rare", "high_risk",
        "task_sha256", "rubric_sha256", "author_seconds", "rubric_a", "rubric_a_seconds",
        "rubric_b", "rubric_b_seconds", "rubric_dispute", "rubric_adjudicator", "rubric_adjudicator_seconds")
ATTEMPT = ("attempt", "task", "system", "action", "seconds", "answer_sha256")
GRADE = ("token", "person", "judgement", "severity", "unblinded", "seconds")
EXPERT = ("token", "person", "search", "seconds")
LOCK = ("inputs_sha256", "seed")
KEY = ("packet", "token", "attempt", "task")
GRADING = ("assessor-a", "assessor-b", "expert")


def slots() -> list[dict]:
    return [{"setting": setting, "kind": kind} for setting in SETTINGS
            for kind in ["answerable"] * ANSWERABLE + ["control"] * CONTROLS]


def initialise(directory: Path, name: str, paired: bool) -> dict:
    folder = releases.private_folder(directory, name, create=True)
    write(folder / "design.tsv", DESIGN, [{"mode": "paired" if paired else "oct"}])
    write(folder / "operators.tsv", OPERATORS, ({"setting": s} for s in SETTINGS))
    template = slots()
    write(folder / "tasks.tsv", TASK, ({"task": "t" + secrets.token_hex(8), **t} for t in template))
    return {"directory": str(folder), "tasks": len(template), "next": "Complete the design, operator and task metadata."}


def design(folder: Path) -> tuple[bool, set[str], dict]:
    spec, = read(folder / "design.tsv", DESIGN)
    if spec["mode"] not in {"oct", "paired"}:
        raise ValueError("expected oct or paired design")
    paired = spec["mode"] == "paired"
    digests = set()
    for key in DESIGN[1:]:
        if paired or key in ("protocol_sha256", "oct_sha256"):
            check_digest(spec[key])
            if spec[key] in digests:
                raise ValueError("use distinct protocol, permission and snapshot documents")
            digests.add(spec[key])
        elif spec[key]:
            raise ValueError("unexpected comparator data in OCT-only study")
    operators = set()
    for s, row in zip(SETTINGS, read(folder / "operators.tsv", OPERATORS), strict=True):
        if row["setting"] != s:
            raise ValueError("missing or reordered operator panel")
        operators.update([alias(row["first"]), alias(row["second"])])
    if len(operators) != 2 * len(SETTINGS):
        raise ValueError("use two independent operators per setting")
    tasks = {}
    rosters = {person: "operator" for person in operators}
    for i, row in enumerate(matched(folder / "tasks.tsv", TASK, slots()), 2):
        key = row["task"]
        if (not re.fullmatch("t[0-9a-f]{16}", key) or key in tasks
                or row["nation"] not in {"England", "Scotland", "Wales", "NI"}
                or {row["rare"], row["high_risk"], row["rubric_dispute"]} - {"yes", "no"}):
            raise ValueError(f"tasks.tsv:{i}: inconsistent task")
        alias(row["family"])
        alias(row["site"])
        for column in ("task_sha256", "rubric_sha256"):
            check_digest(row[column])
            if row[column] in digests:
                raise ValueError(f"tasks.tsv:{i}: repeated task or document")
            digests.add(row[column])
        for role in outcomes.PREPARATION:
            seconds = row[role + "_seconds"]
            if role == "rubric_adjudicator" and row["rubric_dispute"] == "no":
                if row[role] or seconds:
                    raise ValueError(f"tasks.tsv:{i}: unexpected rubric adjudication")
                continue
            person = alias(row[role])
            review.seconds(seconds, positive=True)
            if rosters.setdefault(person, role) != role:
                raise ValueError(f"tasks.tsv:{i}: study roles must be independent")
        tasks[key] = row
    for setting in SETTINGS:
        group = [row for row in tasks.values() if row["setting"] == setting]
        for marker in ("rare", "high_risk"):
            if not any(r[marker] == "yes" and r["kind"] == "answerable" for r in group):
                raise ValueError(f"{setting}: missing {marker} answerable task")
    return paired, set(rosters), tasks


def token(seed: str, purpose: str, key: str) -> str:
    """Order and mask independently in each stage, reproducibly from the custodian's seed."""
    return "x" + hashlib.sha256(f"{seed}:{purpose}:{key}".encode()).hexdigest()[:32]


@dataclass
class Inputs:
    """Fingerprint each group before parsing and recheck the whole chain before writing."""

    folder: Path
    checked: list[tuple[list[Path], str]] = field(default_factory=list)

    def watch(self, paths: list[Path]) -> str:
        digest = fingerprint(self.folder, paths)
        self.checked.append((paths, digest))
        return digest

    def verify(self) -> None:
        if any(fingerprint(self.folder, paths) != digest for paths, digest in self.checked):
            raise ValueError("study inputs changed during the run")

    def stage(self, name: str, digest: str, create: bool) -> tuple[Path, str]:
        if create:
            self.verify()
        dest = releases.private_folder(self.folder, name, create=create)
        path = dest / "lock.tsv"
        if create:
            write(path, LOCK, [{"inputs_sha256": digest, "seed": secrets.token_hex(32)}])
        self.watch([path])
        lock, = read(path, LOCK)
        if lock["inputs_sha256"] != digest:
            raise ValueError(f"{name}: frozen inputs changed")
        check_digest(lock["seed"])
        return dest, digest + lock["seed"]


def allocation(seed: str, paired: bool, tasks: dict) -> dict[str, list[dict]]:
    result = {}
    seen = set()
    for setting in SETTINGS:
        files = [f"{setting}-{i}.tsv" for i in (1, 2)]
        for filename in files:
            result[filename] = []
        for kind in ("answerable", "control"):
            group = [k for k, r in tasks.items() if r["setting"] == setting and r["kind"] == kind]
            for n, key in enumerate(sorted(group, key=lambda k: token(seed, "assign", k))):
                for arm, system in enumerate(("oct", "comparator") if paired else ("oct",)):
                    attempt = token(seed, system, key)
                    if attempt in seen:
                        raise ValueError("repeated attempt token")
                    seen.add(attempt)
                    result[files[(n + arm) % 2]].append({
                        "attempt": attempt, "task": key, "system": system,
                    })
        for filename in files:
            result[filename].sort(key=lambda row: row["attempt"])
    return result


def attempts(folder: Path, assigned: dict[str, list[dict]]) -> dict:
    answers = {}
    for filename, expected in assigned.items():
        for row in matched(folder / filename, ATTEMPT, expected):
            action = row["action"]
            elapsed = review.seconds(row["seconds"], positive=True)
            if (action not in {"selected", "abstained", "timeout"} or elapsed > MAX_SECONDS
                    or (action == "timeout" and elapsed != MAX_SECONDS) or row["attempt"] in answers):
                raise ValueError(f"{filename}: invalid action, time or repeated attempt")
            if action == "selected":
                check_digest(row["answer_sha256"])
            elif row["answer_sha256"]:
                raise ValueError(f"{filename}: unexpected answer without a selection")
            answers[row["attempt"]] = row
    return answers


@dataclass
class Packet:
    role: str
    attempts: dict[str, str] = field(default_factory=dict)

    @property
    def fields(self) -> tuple:
        return EXPERT if self.role == "expert" else GRADE

    @property
    def rows(self) -> list[dict]:
        return [{"token": k} for k in sorted(self.attempts)]


def packets(seed: str, answers: dict, tasks: dict, paired: bool, *,
            disputes: set[str] | None = None, previous: set[str] | None = None) -> dict[str, Packet]:
    """Use a different token per assessment. Never show both arms of a task to the same person."""
    blocks = defaultdict(list)
    for k, row in tasks.items():
        blocks[row["setting"], row["kind"]].append(k)
    systems = ("oct", "comparator") if paired else ("oct",)
    attempts = {(r["task"], r["system"]): k for k, r in answers.items()}
    seen = set(answers).union(previous or ())
    result = {}
    roles = GRADING if disputes is None else ("adjudicator",)
    for role in roles:
        for (_, kind), group in blocks.items():
            if role == "expert" and kind == "control":
                continue
            for n, key in enumerate(sorted(group, key=lambda k: token(seed, "split:" + role, k))):
                for arm, system in enumerate(systems):
                    suffix = system if role == "expert" else str(1 + (n + arm) % 2)
                    filename = f"{role}-{suffix}" if paired else role
                    if filename not in result:
                        result[filename] = Packet(role)
                    attempt = attempts[key, system]
                    if disputes is not None and attempt not in disputes:
                        continue
                    masked = token(seed, "mask:" + role, attempt)
                    if masked in seen:
                        raise ValueError("repeated blind token")
                    seen.add(masked)
                    result[filename].attempts[masked] = attempt
    return dict(sorted(result.items()))


def distribute(folder: Path, work: dict[str, Packet], answers: dict, *, create: bool) -> None:
    master = [
        {"packet": name, "token": k, "attempt": attempt, "task": answers[attempt]["task"]}
        for name, packet in work.items() for k, attempt in sorted(packet.attempts.items())
    ]
    path = folder / "private-key.tsv"
    if create:
        write(path, KEY, master)
        for name, packet in work.items():
            write(folder / f"{name}.tsv", packet.fields, packet.rows)
    elif read(path, KEY) != master:
        raise ValueError("changed private key")


def assessments(folder: Path, work: dict[str, Packet], answers: dict, tasks: dict, busy: set) -> dict:
    results = {packet.role: {} for packet in work.values()}
    for name, packet in work.items():
        people = set()
        for row in matched(folder / f"{name}.tsv", packet.fields, packet.rows):
            person = alias(row["person"])
            if person in busy:
                raise ValueError(f"{name}: study roles must be independent")
            people.add(person)
            attempt = packet.attempts[row["token"]]
            answer = answers[attempt]
            review.seconds(row["seconds"], positive=True)
            if packet.role == "expert":
                if row["search"] not in {"single", "composed", "absent", "uncertain"}:
                    raise ValueError("expected an expert search result")
            else:
                outcomes.check_grade(row, answer, tasks[answer["task"]])
            results[packet.role][attempt] = row
        busy.update(people)
    return results


def packet_files(folder: Path, work: dict[str, Packet]) -> list[Path]:
    return [folder / f"{n}.tsv" for n in ("lock", "private-key", *work)]


def run(directory: Path, name: str, step: str, paired: bool = False, *, expect: str | None = None) -> dict:
    if paired and step != "init" or expect is not None and step != "score":
        raise ValueError("use --paired with init only and --expect with score only")
    if step == "init":
        return initialise(directory, name, paired)
    if step not in {"allocate", "blind", "adjudicate", "score"}:
        raise ValueError("unexpected study stage")
    folder = releases.private_folder(directory, name, create=False)
    inputs = Inputs(folder)
    digest = inputs.watch([folder / f"{n}.tsv" for n in ("design", "operators", "tasks")])
    paired, busy, tasks = design(folder)
    schedules, seed = inputs.stage("allocation", digest, step == "allocate")
    assigned = allocation(seed, paired, tasks)
    if step == "allocate":
        for filename, rows in assigned.items():
            write(schedules / filename, ATTEMPT, rows)
        return {"operators": len(assigned), "attempts": sum(map(len, assigned.values()))}

    digest = inputs.watch([schedules / n for n in ("lock.tsv", *assigned)])
    answers = attempts(schedules, assigned)
    grading, seed = inputs.stage("grading", digest, step == "blind")
    work = packets(seed, answers, tasks, paired)
    if step == "blind":
        distribute(grading, work, answers, create=True)
        return {"attempts_to_grade": len(answers), "expert_searches": sum(
            len(p.attempts) for p in work.values() if p.role == "expert"
        )}

    digest = inputs.watch(packet_files(grading, work))
    distribute(grading, work, answers, create=False)
    votes = assessments(grading, work, answers, tasks, busy)
    disputed = {k for k in answers if outcomes.disagree(votes["assessor-a"][k], votes["assessor-b"][k])}
    disputes, seed = inputs.stage("disputes", digest, step == "adjudicate")
    masked = {key for packet in work.values() for key in packet.attempts}
    work = packets(seed, answers, tasks, paired, disputes=disputed, previous=masked)
    if step == "adjudicate":
        distribute(disputes, work, answers, create=True)
        return {"disputes": len(disputed), "severe_flags": outcomes.severe_count(votes)}
    digest = inputs.watch(packet_files(disputes, work))
    if expect is not None and digest != expect:
        raise ValueError("study differs from retained fingerprint")
    distribute(disputes, work, answers, create=False)
    votes.update(assessments(disputes, work, answers, tasks, busy))
    report = outcomes.summary(SETTINGS, tasks, answers, votes, paired)
    inputs.verify()
    # Earlier lock files form a chain to the frozen design. Preserve the last
    # link only on successful scoring, including when there are no disputes.
    completed = disputes / "scored.tsv"
    final = [{"inputs_sha256": digest}]
    if not completed.exists():
        write(completed, ("inputs_sha256",), final)
    if read(completed, ("inputs_sha256",)) != final:
        raise ValueError("final inputs changed after scoring")
    return {**report, "inputs_sha256": digest}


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
        if step == "score":
            cmd.add_argument("--expect", help="Recheck against a previously retained inputs_sha256")
        cmd.set_defaults(run=dispatch)


def dispatch(args: argparse.Namespace) -> dict:
    return run(releases.workspace(), args.name, args.step, getattr(args, "paired", False),
               expect=getattr(args, "expect", None))
