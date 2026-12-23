# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1: budget the independent study roles separately from terminology production."""

import argparse
from dataclasses import asdict, dataclass
from fractions import Fraction

from . import study


@dataclass(frozen=True)
class Rates:
    author_minutes: int = 15
    rubric_minutes: int = 5
    rubric_dispute_percent: int = 20
    attempt_seconds: int = study.MAX_SECONDS
    search_minutes: int = 5
    assessment_minutes: int = 3
    grading_dispute_percent: int = 20
    arbitration_minutes: int = 10

    def __post_init__(self):
        if not (1 <= self.attempt_seconds <= study.MAX_SECONDS
                and 0 <= self.rubric_dispute_percent <= 100 and 0 <= self.grading_dispute_percent <= 100
                and all(1 <= m <= 1440 for m in (self.author_minutes, self.rubric_minutes, self.search_minutes,
                                                 self.assessment_minutes, self.arbitration_minutes))):
            raise ValueError("check study minutes, timed attempt seconds and dispute percentages")


@dataclass(frozen=True)
class Staff:
    panels: int = 1
    operator_pairs: int = 1
    hours_per_week: int = 20
    total_hours_per_week: int = 80
    weeks_per_year: int = 46

    def __post_init__(self):
        if (self.panels < 1 or len(study.SETTINGS) % self.panels or self.operator_pairs < 1
                or not 1 <= self.hours_per_week <= 168 or not 1 <= self.weeks_per_year <= 52
                or self.total_hours_per_week < 1):
            raise ValueError("use equal groups of settings, positive operator pairs and valid weekly capacity")


STAGES = {
    "writing": ("author",),
    "rubrics": ("rubric_a", "rubric_b"),
    "rubric_disputes": ("rubric_adjudicator",),
    "timed_selection": ("operators",),
    "assessment_and_search": ("assessor-a", "assessor-b", "expert"),
    "grading_disputes": ("adjudicator",),
}


def forecast(paired: bool, blocks: int, staff: Staff, rates: Rates) -> dict:
    """One block uses the pilot allocation. Extra blocks use fresh material throughout."""
    if not 1 <= blocks <= 100000 or blocks % staff.operator_pairs:
        raise ValueError("use 1 to 100000 blocks split equally among operator pairs in each setting")
    arms = 2 if paired else 1
    answerable = blocks * len(study.SETTINGS) * study.ANSWERABLE
    controls = blocks * len(study.SETTINGS) * study.CONTROLS
    tasks = answerable + controls
    attempts = arms * tasks
    grading = arms * staff.panels
    # (Expected number of checks, seconds each, independent people reserved.)
    # Each masked packet has a different roster. Reserve arbitration even at zero disputes.
    jobs = {
        "author": (tasks, 60 * rates.author_minutes, staff.panels),
        "rubric_a": (tasks, 60 * rates.rubric_minutes, staff.panels),
        "rubric_b": (tasks, 60 * rates.rubric_minutes, staff.panels),
        "rubric_adjudicator": (Fraction(tasks * rates.rubric_dispute_percent, 100),
                               60 * rates.arbitration_minutes, staff.panels),
        "operators": (attempts, rates.attempt_seconds, 2 * len(study.SETTINGS) * staff.operator_pairs),
        "expert": (arms * answerable, 60 * rates.search_minutes, grading),
        "assessor-a": (attempts, 60 * rates.assessment_minutes, grading),
        "assessor-b": (attempts, 60 * rates.assessment_minutes, grading),
        "adjudicator": (Fraction(attempts * rates.grading_dispute_percent, 100),
                        60 * rates.arbitration_minutes, grading),
    }
    hours = {k: Fraction(n * seconds, 3600) for k, (n, seconds, _) in jobs.items()}
    people = {k: size for k, (_, _, size) in jobs.items()}
    # With evenly split work the longest individual load and the total funded
    # hours each impose a lower bound. Packet size bounds a concentrated dispute load.
    weeks = {}
    concentrated = {}
    for stage, roles in STAGES.items():
        funded = sum(hours[r] for r in roles) / staff.total_hours_per_week
        longest = max(hours[r] / people[r] for r in roles)
        weeks[stage] = max(funded, longest / staff.hours_per_week)
        if stage in ("rubric_disputes", "grading_disputes"):
            packet = Fraction(tasks * rates.arbitration_minutes, 60 * staff.panels)
            longest = min(hours[roles[0]], packet)
        concentrated[stage] = max(funded, longest / staff.hours_per_week)

    preparation = weeks["writing"] + weeks["rubrics"] + weeks["rubric_disputes"]
    return {
        "scope": "Workload assumptions only. Excludes custody, recruitment, training, audit and remediation.",
        "mode": "paired" if paired else "oct", "blocks": blocks,
        "settings": len(study.SETTINGS), "tasks": tasks, "answerable": answerable, "controls": controls,
        "attempts": attempts, "rates": asdict(rates), "staff": asdict(staff),
        "expected_jobs_by_role": {k: float(n) for k, (n, _, _) in jobs.items()},
        "people_by_role": people, "people_reserved": sum(people.values()),
        "person_hours_by_role": {k: float(h) for k, h in hours.items()},
        "person_hours": float(sum(hours.values())),
        "pooled_weeks_at_total_cap": float(sum(hours.values()) / staff.total_hours_per_week),
        "weeks_by_stage": {k: float(w) for k, w in weeks.items()},
        "staged_weeks": float(sum(weeks.values())),
        "staged_weeks_after_preparation": float(sum(weeks.values()) - preparation),
        "staged_months": float(12 * sum(weeks.values()) / staff.weeks_per_year),
        "staged_weeks_if_disputes_concentrated": float(sum(concentrated.values())),
    }


def run(args: argparse.Namespace) -> dict:
    staff = Staff(**{k: getattr(args, k) for k in asdict(Staff())})
    rates = Rates(**{k: getattr(args, k) for k in asdict(Rates())})
    return forecast(args.paired, args.blocks, staff, rates)


def register(commands) -> None:
    cmd = commands.add_parser("plan-study", help="Estimate effort and staffing for independent fictional tasks",
                              formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    cmd.add_argument("--paired", action="store_true", help="Model two systems without accessing either")
    cmd.add_argument("--blocks", type=int, default=1, help="Fresh sets of 16 answerable tasks and 4 controls per setting")
    for field, help_text in {
        "panels": "Disjoint preparation and grading teams, each covering an equal number of settings",
        "operator_pairs": "Pairs per setting, sharing the blocks equally",
        "hours_per_week": "Productive hours available per person per working week",
        "total_hours_per_week": "Combined funding cap for the active stage",
        "weeks_per_year": "Working weeks per year",
        "author_minutes": "Writing effort per retained task, including rework and discarded drafts",
        "rubric_minutes": "Time per rubric per independent reviewer",
        "rubric_dispute_percent": "Percentage of tasks requiring a third rubric reviewer",
        "attempt_seconds": "Mean operator time, including timeouts",
        "search_minutes": "Expert time per answerable task per system",
        "assessment_minutes": "Time per attempt per masked assessor",
        "grading_dispute_percent": "Percentage of attempts requiring adjudication",
        "arbitration_minutes": "Time per rubric or assessment dispute",
    }.items():
        cmd.add_argument("--" + field.replace("_", "-"), type=int, help=help_text)
    cmd.set_defaults(run=run, **asdict(Staff()), **asdict(Rates()))
