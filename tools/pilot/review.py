# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Local evidence capture and timing for two independent reviews. No adoption path."""

import csv
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from . import releases, sources, triage
from .forms import Frozen, alias, write

ROLES = ("author", "reviewer", "adjudicator")
SELECTION = ("manifest.json", "candidates.jsonl", "trace-first.txt")
FORMS = tuple(f"{role}.tsv" for role in ROLES)
FIELDS = (
    "key", "manifest_sha256", "role", "person", "decision", "reason", "related_key",
    "active_seconds", "rework_seconds", "wait_seconds",
    "authorship_url", "rights_url", "meaning_url",
)
REASONS = {
    "propose": {"distinct"},
    "duplicate": {"same_meaning"},
    "exclude": {"out_of_scope", "obsolete", "unsuitable"},
    "hold": {"authorship", "rights", "unsafe", "ambiguity", "language", "needs_specialist"},
}


def verified_trace(folder: Path, rows: list[sources.Candidate]) -> None:
    """Compare the exact ordered selection, including its LF separators."""
    expected = triage.trace_bytes(rows)
    path = releases.regular(folder / "trace-first.txt")
    if path.stat().st_size != len(expected) or path.read_bytes() != expected:
        raise ValueError("stale trace selection")


def selection(folder: Path) -> Frozen:
    """Track every file in a source selection, independently of returned forms."""
    return Frozen(folder, [folder / name for name in SELECTION])


def prepare(folder: Path, rows: list[sources.Candidate]) -> None:
    """Never put externally supplied descriptions into spreadsheet cells."""
    checksum = releases.digest(releases.regular(folder / "manifest.json"))
    for role in ROLES:
        write(folder / f"{role}.tsv", FIELDS, (
            {"key": row.key, "manifest_sha256": checksum, "role": role} for row in rows
        ))


def verified(folder: Path, pool: list[sources.Candidate]) -> list[sources.Candidate]:
    """Verify the entire projection, including neighbour hints, against pinned source bytes."""
    info = releases.regular(folder / "manifest.json")
    queue = releases.regular(folder / "candidates.jsonl")
    if info.stat().st_size > 128 * 1024:
        raise ValueError("oversized review manifest")
    content = info.read_bytes()
    doc = json.loads(content.decode("utf-8"))
    if not isinstance(doc, dict) or not isinstance(doc.get("retrieved"), str) or type(doc.get("rows")) is not int:
        raise ValueError("invalid review manifest")
    n = doc["rows"]
    prefixes = {row.source for row in pool}
    expected_doc = triage.manifest(date.fromisoformat(doc["retrieved"]), n, releases.digest(queue), prefixes)
    if content != triage.manifest_bytes(expected_doc):
        raise ValueError("stale source, manifest or queue; preserve the original review and check the release")
    selected = triage.sample(pool, n)
    with queue.open("rb") as stream:
        for expected in triage.Index(pool).proposals(selected):
            line = triage.json_line(expected)
            if stream.read(len(line)) != line:
                raise ValueError("candidate queue differs from the verified source projection")
        if stream.read(1):
            raise ValueError("unexpected data after the verified source projection")
    verified_trace(folder, selected)
    return selected


def seconds(value: str, *, positive: bool = False) -> int:
    if not re.fullmatch("[0-9]{1,9}", value) or (positive and not int(value)):
        raise ValueError("provide whole seconds, including zero for unused rework and waiting time")
    return int(value)


def evidence(value: str) -> None:
    """Apply the same limited HTTPS syntax as the register. Never fetch the URL."""
    host = re.split(r"[/#?]", value.removeprefix("https://"), maxsplit=1)[0]
    if (not value.startswith("https://") or "." not in host or len(host) > 253 or value.count("#") > 1
            or not re.search(r"[A-Za-z]", host.rsplit(".", 1)[1])
            or not all(re.fullmatch(r"[A-Za-z0-9-]{1,63}", label) and not label.startswith("-")
                       and not label.endswith("-") for label in host.split("."))
            or not re.fullmatch(r"(?:[A-Za-z0-9._~:/?#@!$&'()*+,;=-]|%[0-9A-Fa-f]{2})+", value)):
        raise ValueError("provide an HTTPS reference without credentials for each evidence field")


@dataclass(frozen=True)
class Assessment:
    person: str
    decision: str
    reason: str
    related_key: str
    active: int
    rework: int
    wait: int
    authorship_url: str = ""
    rights_url: str = ""

    @property
    def disposition(self) -> tuple[str, str, str]:
        return self.decision, self.reason, self.related_key


def timed(row: dict, decision: str, reason: str = "", related_key: str = "") -> Assessment:
    return Assessment(alias(row["person"]), decision, reason, related_key,
                      seconds(row["active_seconds"], positive=True),
                      seconds(row["rework_seconds"]), seconds(row["wait_seconds"]),
                      row.get("authorship_url", ""), row.get("rights_url", ""))


def assessment(row: dict, known: set[str]) -> Assessment | None:
    if not any(row[f] for f in FIELDS[3:]):
        return None
    decision, reason, other = row["decision"], row["reason"], row["related_key"]
    if reason not in REASONS.get(decision, set()):
        raise ValueError("invalid or missing decision and reason")
    if decision == "duplicate":
        if other == row["key"] or other not in known:
            raise ValueError("a duplicate needs another key from the verified pool")
    elif other:
        raise ValueError("only a duplicate can have a related key")
    for field in ("authorship_url", "rights_url", "meaning_url"):
        if decision == "propose" or row[field]:
            evidence(row[field])
    return timed(row, decision, reason, other)


def read_form(path: Path, keys: set[str], checksum: str, known: set[str]) -> dict[str, Assessment]:
    seen = set()
    decisions = {}
    with releases.regular(path).open("r", encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream, delimiter="\t", strict=True)
        if rows.fieldnames != list(FIELDS):
            raise ValueError(f"{path.name}: unexpected review fields")
        for row in rows:
            key = row["key"]
            if (None in row or None in row.values() or key not in keys or key in seen or row["role"] != path.stem
                    or row["manifest_sha256"] != checksum):
                raise ValueError(f"{path.name}:{rows.line_num}: invalid, repeated or stale review row")
            seen.add(key)
            try:
                result = assessment(row, known)
            except ValueError as exc:
                raise ValueError(f"{path.name}:{rows.line_num}: {exc}") from exc
            if result:
                decisions[key] = result
    if seen != keys:
        raise ValueError(f"{path.name}: review rows missing; leave undecided rows blank")
    return decisions


@dataclass(frozen=True)
class Outcome:
    """A hold takes effect immediately. Outstanding work is a separate question."""

    state: str
    disputed: bool
    awaiting: tuple[str, ...] = ()


def resolve(votes: dict[str, Assessment], *, roles: tuple[str, str, str] = ROLES) -> Outcome:
    if len({v.person for v in votes.values()}) != len(votes):
        raise ValueError("the three roles must be filled by different people")
    first, second, third = (votes.get(role) for role in roles)
    paired = first is not None and second is not None
    dispute = bool(paired and first.disposition != second.disposition)
    if third and not dispute:
        raise ValueError("adjudication requires two different initial assessments")
    if not paired:
        outstanding = tuple(role for role in roles[:2] if role not in votes)
        held = any(v.decision == "hold" for v in votes.values())
        return Outcome("hold" if held else "pending", False, outstanding)
    if "hold" in {first.decision, second.decision}:
        if third:
            raise ValueError("a hold requires a new evidence review, not an override")
        return Outcome("hold", dispute)
    if dispute and not third:
        return Outcome("needs_adjudication", True, (roles[2],))
    if third and third.decision == "propose" and "propose" not in (first.decision, second.decision):
        raise ValueError("a single positive assessment cannot support a proposal")
    if third and third.decision == "duplicate" and third.disposition not in (first.disposition, second.disposition):
        raise ValueError("a duplicate target requires two matching assessments")
    return Outcome((third or first).decision, dispute)


def projection(population: Counter, sample: Counter, results: dict[str, Counter]) -> dict | None:
    """Reweight a *completed* stratified review to the source mix in the pinned pool."""
    if not population or population.keys() != sample.keys():
        return None
    recommended = 0.0
    role_seconds = dict.fromkeys(ROLES, 0.0)
    for source, total in population.items():
        counts = results[source]
        reviewed = sum(counts[key] for key in ("hold", "exclude", "duplicate", "propose"))
        if reviewed != sample[source] or not reviewed:
            return None
        for role in ROLES:
            role_seconds[role] += total * counts[f"{role}_seconds"] / reviewed
        recommended += total * counts["propose"] / reviewed
    people_seconds = sum(role_seconds.values())
    return {
        "scope": "Projection for this source mix only. Includes holds in the denominator. No acceptance estimate.",
        "pool_rows": population.total(),
        "recommended_rows": recommended,
        "recommended_percent": recommended * 100 / population.total(),
        "person_hours": people_seconds / 3600,
        "person_hours_by_role": {role: seconds / 3600 for role, seconds in role_seconds.items()},
        "person_minutes_per_recommendation": people_seconds / (60 * recommended) if recommended else None,
    }


def assessments(folder: Path, selected: list[sources.Candidate], pool: list[sources.Candidate]) -> dict:
    checksum = releases.digest(folder / "manifest.json")
    keys = {c.key for c in selected}
    known = {c.key for c in pool}
    forms = {r: read_form(folder / f"{r}.tsv", keys, checksum, known) for r in ROLES}
    return {k: {r: form[k] for r, form in forms.items() if k in form} for k in keys}


def summarise(directory: Path, name: str, pool: list[sources.Candidate], route: str | None = None,
              *, expect: str | None = None) -> dict:
    folder = releases.private_folder(directory, name, create=False)
    inputs = Frozen(folder, [folder / f for f in (*SELECTION, *FORMS)], expect)
    selected = verified(folder, pool)
    by_key = assessments(folder, selected, pool)
    totals = Counter()
    by_source = defaultdict(Counter)
    effort = defaultdict(Counter)
    reasons = Counter()
    dispositions = {}
    duplicate_targets = {}
    proposed = Counter()
    for i, candidate in enumerate(selected, 1):
        votes = by_key[candidate.key]
        try:
            outcome = resolve(votes)
        except ValueError as exc:
            raise ValueError(f"candidate {i}: {exc}") from exc
        dispositions[candidate.key] = outcome
        if outcome.state == "duplicate":
            duplicate_targets[candidate.key] = (votes.get("adjudicator") or votes["author"]).related_key
        if outcome.state == "propose":
            proposed[triage.spelling(candidate.description)] += 1
        totals["disagreements"] += int(outcome.disputed)
        totals["paired"] += int("author" in votes and "reviewer" in votes)
        for role, vote in votes.items():
            reasons[vote.reason] += 1
            effort[role].update(assessments=1, active_seconds=vote.active,
                                rework_seconds=vote.rework, wait_seconds=vote.wait)
            by_source[candidate.source]["person_seconds"] += vote.active + vote.rework
            by_source[candidate.source][f"{role}_seconds"] += vote.active + vote.rework
    states = Counter()
    routing = []
    for candidate in selected:
        outcome = dispositions[candidate.key]
        state = outcome.state
        if state == "propose" and proposed[triage.spelling(candidate.description)] > 1:
            state = "reconcile_spelling"
        if state == "duplicate" and duplicate_targets[candidate.key] in duplicate_targets:
            state = "reconcile_chain"
        states[state] += 1
        by_source[candidate.source]["sampled"] += 1
        by_source[candidate.source][state] += 1
        routing.append({"key": candidate.key, "state": state, "awaiting": list(outcome.awaiting)})
    inputs.check()
    if route is not None:
        triage.route(folder, route, inputs, routing)
    return {
        "scope": "Private recommendations only. No rights clearance, approval or namespace writes.",
        "inputs_sha256": inputs.sha256,
        "queued": len(selected),
        "states": states,
        "paired": totals["paired"],
        "disagreements": totals["disagreements"],
        "reasons_across_assessments": reasons,
        "person_hours": sum(c["person_seconds"] for c in by_source.values()) / 3600,
        "effort_by_role": effort,
        "by_source": by_source,
        "source_weighted_projection": None if totals["paired"] != len(selected) else projection(
            Counter(row.source for row in pool), Counter(row.source for row in selected), by_source
        ),
    }
