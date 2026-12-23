# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1/R12: additional checks before proposing and integrating clinical content."""

import argparse
import json
from collections import Counter
from dataclasses import asdict, dataclass
from fractions import Fraction
from itertools import batched, islice
from pathlib import Path

from . import authoring, draft_review, evidence, forms, reconcile, releases, review, revision, sources, triage


@dataclass(frozen=True)
class Inventory:
    rows: int
    fields: int
    scopes: int
    exceptions: int

    def __post_init__(self):
        if not (1 <= self.fields <= self.scopes <= self.rows <= 1_000_000_000
                and self.rows <= self.scopes * evidence.MAX_ROWS and 0 <= self.exceptions <= self.rows):
            raise ValueError("check field, scope, row and individual evidence counts for this pool")


@dataclass(frozen=True)
class Originals:
    """One independent review round, including batches with only withdrawals."""

    slots: int
    submissions: int
    batches: int
    briefs: int
    pairs: int

    def __post_init__(self):
        if not (1 <= self.briefs <= self.batches <= draft_review.MAX_BATCHES
                and self.batches <= self.slots <= self.batches * authoring.MAX_SLOTS
                and 0 <= self.submissions <= self.slots
                and 0 <= self.pairs <= draft_review.MAX_PAIRS and (self.submissions > 0 or self.pairs == 0)):
            raise ValueError("check slots, submissions, batches, briefs and pairs against the draft review limits")


@dataclass(frozen=True)
class Change:
    concepts: int
    languages: int
    rounds: int

    def __post_init__(self):
        if not (1 <= self.concepts <= 1_000_000_000 and 1 <= self.languages < revision.MAX_REVIEWS
                and 1 <= self.rounds <= 1000):
            raise ValueError("use positive counts and at most 1,000 rounds; one concept must fit a revision")


@dataclass(frozen=True)
class Rates:
    field_minutes: int = 120
    scope_minutes: int = 15
    row_minutes: int = 2
    exception_minutes: int = 30
    pair_minutes: int = 3
    dispute_percent: int = 20
    arbitration_minutes: int = 10
    round_minutes: int = 15
    rights_minutes: int = 2
    clinical_minutes: int = 3
    brief_minutes: int = 60
    batch_minutes: int = 15
    submission_minutes: int = 5

    def __post_init__(self):
        if not (0 <= self.dispute_percent <= 100
                and all(1 <= v <= 1440 for k, v in asdict(self).items() if k.endswith("_minutes"))):
            raise ValueError("use 1 to 1,440 minutes per job and a dispute percentage from 0 to 100")


@dataclass(frozen=True)
class Staff:
    evidence_people: int = 1
    pair_panels: int = 1
    rights_people: int = 1
    clinicians: int = 1
    hours_per_week: int = 20
    total_hours_per_week: int = 80
    weeks_per_year: int = 46

    def __post_init__(self):
        if not (all(1 <= n <= 10000 for n in (self.evidence_people, self.pair_panels, self.rights_people, self.clinicians))
                and 1 <= self.hours_per_week <= 168 and 1 <= self.weeks_per_year <= 52
                and 1 <= self.total_hours_per_week <= 10_000_000):
            raise ValueError("check the separate rosters, individual and total weekly hours and working year")


def workload(directory: Path, queues: list[str], totals: list[int] | None) -> tuple[list[Inventory], int, dict]:
    """Model a continuation of the two draws. Never open the assessment forms or make new queues."""
    folders = [releases.private_folder(directory, name, create=False) for name in queues]
    inputs = [p / f for p in folders for f in review.SELECTION]
    before = forms.fingerprint(directory, inputs)
    inventories, population, selected = [], [], set()
    detail = {}
    for pool, folder, total in zip(("initial", "investigations"), folders, totals or (None, None), strict=True):
        rows = sources.harvest(directory, pool)
        population.extend(rows)
        original = review.verified(folder, rows)
        n = len(original)
        if total is None:
            total = n
        if n > evidence.MAX_ROWS or not n <= total <= len(rows):
            raise ValueError("use a bounded original sample and totals from its size to the size of its pool")
        more = list(islice(triage.sample_order(rows), n, total))
        chosen = original + more
        selected.update(c.key for c in chosen)
        groups = [original, *batched(more, evidence.MAX_ROWS)]
        scopes = sum(len({c.source for c in group}) for group in groups)
        retrieved = json.loads((folder / "manifest.json").read_bytes())["retrieved"]
        counts = Counter(c.source for c in chosen)
        exceptions = 0
        for name in sorted(counts):
            subset = [c for c in chosen if c.source == name]
            _, _, notices = evidence.source_checks(directory, name, subset, retrieved)
            exceptions += sum(bool(notices.get(c.source_id)) for c in subset)
        inventories.append(Inventory(total, len(counts), scopes, exceptions))
        detail[pool] = {"original_rows": n, "additional_rows_modelled": total - n,
                        "batches": len(groups), "by_source": dict(sorted(counts.items()))}
    if len(selected) != sum(p.rows for p in inventories):
        raise ValueError("repeated source keys in the modelled selection")
    pairs, _ = reconcile.screen(population, selected)
    if forms.fingerprint(directory, inputs) != before:
        raise ValueError("review selection changed during calculation")
    return inventories, pairs["pairs_to_check"], {
        "original_queues_sha256": before, "pools": detail, "pairs_across_pools": pairs["pairs_across_pools"],
    }


def forecast(pools: list[Inventory], pairs: int, changes: list[Change], staff: Staff, rates: Rates,
             *, batch_concepts: int | None = None, originals: Originals | None = None) -> dict:
    """Serial stages. For parallel roles, constrain each roster and their combined funding."""
    if not 0 <= pairs <= 1_000_000_000 or not (pools or pairs or changes or originals):
        raise ValueError("supply evidence, pairs, originals or a revision; use zero to one billion source pairs")
    if batch_concepts is not None and (not changes or not 1 <= batch_concepts <= revision.MAX_REVIEWS // 2):
        raise ValueError("use a positive revision batch limit within the maximum number of single-language concepts")
    jobs, hours, weeks = Counter(), Counter(), Counter()
    people = {}

    def stage(name, *work, repeats=1, percent=100):
        cost = longest = 0
        for role, count, minutes, team, size in work:
            # Assign whole tasks per roster. For arbitration apply the expected
            # dispute rate to the actual pair count allocated to each panel.
            load = Fraction(count * minutes * percent, 6000)
            each = (count + size - 1) // size
            longest = max(longest, Fraction(each * minutes * percent, 6000))
            cost += load
            jobs[role] += repeats * Fraction(count * percent, 100)
            hours[role] += repeats * load
            people[team] = size
        weeks[name] += repeats * max(cost / staff.total_hours_per_week, longest / staff.hours_per_week)

    if pools:
        for role, key, minutes in (
            ("statements", "fields", rates.field_minutes), ("scope_checks", "scopes", rates.scope_minutes),
            ("row_checks", "rows", rates.row_minutes), ("individual_statements", "exceptions", rates.exception_minutes),
        ):
            stage(role, (role, sum(getattr(p, key) for p in pools), minutes, "evidence", staff.evidence_people))
    if originals:
        for role, count, minutes in (
            ("brief_checks", originals.briefs, rates.brief_minutes),
            ("batch_checks", originals.batches, rates.batch_minutes),
            ("submission_checks", originals.submissions, rates.submission_minutes),
        ):
            stage(role, (role, count, minutes, "evidence", staff.evidence_people))
    # Reuse the independent rosters, but assign each kind of pair in a separate round.
    for prefix, n in (("", pairs), ("draft_", originals.pairs if originals else 0)):
        if n:
            stage(prefix + "pair_reviews", (prefix + "pair_a", n, rates.pair_minutes, "pair_a", staff.pair_panels),
                  (prefix + "pair_b", n, rates.pair_minutes, "pair_b", staff.pair_panels))
            stage(prefix + "pair_disputes",
                  (prefix + "adjudication", n, rates.arbitration_minutes, "adjudication", staff.pair_panels),
                  percent=rates.dispute_percent)

    batches = []
    for change in changes:
        # Rights once per affected concept, clinical once per affected language.
        # A new integrated commit invalidates every check for the previous one.
        capacity = revision.MAX_REVIEWS // (1 + change.languages)
        limit = min(capacity, batch_concepts) if batch_concepts is not None else capacity
        full, tail = divmod(change.concepts, limit)
        count = full + bool(tail)
        batches.append({**asdict(change), "concept_limit": limit, "batches": count,
                        "integrated_commits": count * change.rounds})
        for size, copies in ((limit, full), (tail, int(bool(tail)))):
            if not copies:
                continue
            repeats = copies * change.rounds
            stage("round_preparation", ("custody", 1, rates.round_minutes, "custody", 1), repeats=repeats)
            stage("revision_checks", ("rights", size, rates.rights_minutes, "rights", staff.rights_people),
                  ("clinical", size * change.languages, rates.clinical_minutes, "clinical", staff.clinicians),
                  repeats=repeats)

    total = sum(hours.values())
    duration = sum(weeks.values())
    assumptions = asdict(rates)
    if originals is None:
        # Keep source-only reports reproducible, including the set of applicable rates.
        for field in ("brief_minutes", "batch_minutes", "submission_minutes"):
            if assumptions.pop(field) != getattr(Rates, field):
                raise ValueError("supply --originals when changing brief, batch or submission times")
    return {
        "scope": "Additional work only. Assumptions, no acceptance, rights or clinical decision. Waiting excluded.",
        "evidence_pools": [asdict(p) for p in pools], "pairs": pairs, "revisions": batches,
        **({"originals": asdict(originals)} if originals else {}),
        "rates": assumptions, "staff": asdict(staff),
        "expected_jobs": {k: float(v) for k, v in jobs.items()},
        "people_by_team": people, "people_reserved": sum(people.values()),
        "person_hours_by_activity": {k: float(v) for k, v in hours.items()}, "person_hours": float(total),
        "pooled_weeks_at_total_cap": float(total / staff.total_hours_per_week),
        "weeks_by_stage": {k: float(v) for k, v in weeks.items()},
        "staged_weeks": float(duration), "staged_months": float(12 * duration / staff.weeks_per_year),
    }


def run(args: argparse.Namespace) -> dict:
    changes = [Change(*group) for group in args.revision]
    if len(args.originals) > 1:
        raise ValueError("supply one --originals round covering all batches and cross-batch pairs")
    originals = Originals(*args.originals[0]) if args.originals else None
    staff = Staff(**{k: getattr(args, k) for k in asdict(Staff())})
    rates = Rates(**{k: getattr(args, k) for k in asdict(Rates())})
    if args.queues:
        if args.evidence or args.pairs is not None:
            raise ValueError("--queues calculates both --evidence and --pairs; do not supply either count")
        pools, pairs, detail = workload(releases.workspace(), args.queues, args.rows)
    else:
        if args.rows:
            raise ValueError("--rows requires --queues")
        pools = [Inventory(*group) for group in args.evidence]
        pairs = args.pairs or 0
    result = forecast(pools, pairs, changes, staff, rates, batch_concepts=args.batch_concepts, originals=originals)
    if args.queues:
        result["selection"] = detail
    return result


def register(commands) -> None:
    cmd = commands.add_parser("plan-checks", help="Budget extra evidence, pair and integrated revision checks",
                              formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    cmd.add_argument("--evidence", nargs=4, type=int, action="append", default=[],
                     metavar=("ROWS", "FIELDS", "SCOPES", "EXCEPTIONS"),
                     help="One pool: rows, distinct release fields, field appearances in batches, individual cases")
    cmd.add_argument("--pairs", type=int, help="Distinct pairs between source candidates only")
    cmd.add_argument("--originals", nargs=5, type=int, action="append", default=[],
                     metavar=("SLOTS", "SUBMISSIONS", "BATCHES", "BRIEFS", "PAIRS"),
                     help="One completed writing round: include withdrawn slots and all pairs involving a submission")
    cmd.add_argument("--queues", nargs=2, metavar=("INITIAL", "INVESTIGATIONS"),
                     help="Calculate evidence and pair counts from two verified reviews")
    cmd.add_argument("--rows", nargs=2, type=int, metavar=("INITIAL", "INVESTIGATIONS"),
                     help="Model larger totals in sample order, including the original reviews")
    cmd.add_argument("--revision", nargs=3, type=int, action="append", default=[],
                     metavar=("CONCEPTS", "LANGUAGES", "ROUNDS"),
                     help="One group: affected concepts, languages per concept, commits per batch including the first")
    cmd.add_argument("--batch-concepts", type=int, help="Further limit on concepts per integrated revision")
    for field, description in {
        "evidence_people": "Independent reviewers for source evidence and original records",
        "pair_panels": "Disjoint panels of two reviewers and one adjudicator",
        "rights_people": "Rights reviewers for the integrated revision",
        "clinicians": "Independent clinical reviewers able to cover the required languages",
        "hours_per_week": "Productive hours per person",
        "total_hours_per_week": "Total funded hours across the active stage",
        "weeks_per_year": "Productive working weeks per year",
        "field_minutes": "Obtain and assess authorship and rights per distinct release field and language",
        "scope_minutes": "Recheck the scope for one field in one evidence batch",
        "row_minutes": "Check and record applicability per candidate, including holds",
        "exception_minutes": "Extra work per candidate needing individual statements",
        "brief_minutes": "Check one distinct brief for original writing",
        "batch_minutes": "Check roster, slots and withdrawals per writing batch",
        "submission_minutes": "Authenticate the writer and panel records per submitted draft, including holds",
        "pair_minutes": "Time per pair per reviewer",
        "dispute_percent": "Percentage of pairs needing adjudication",
        "arbitration_minutes": "Time per disputed pair",
        "round_minutes": "Custodian's time per integrated commit",
        "rights_minutes": "Final rights review per affected concept per round",
        "clinical_minutes": "Final clinical review per affected language per concept per round",
    }.items():
        cmd.add_argument("--" + field.replace("_", "-"), type=int, help=description)
    cmd.set_defaults(run=run, **asdict(Staff()), **asdict(Rates()))
