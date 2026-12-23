# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Capacity for adopted and independently written meanings. No terminology inputs."""

import argparse
from dataclasses import asdict, dataclass
from fractions import Fraction
from math import ceil

from .planning import SCENARIOS, Scenario, Team

MINIMUM = {"adoption": 3, "writers": 1, "panel": 3}


@dataclass(frozen=True)
class Commission:
    minutes_per_slot: int = 12
    withdrawal_percent: int = 10
    acceptance_percent_of_submitted: int = 75

    def __post_init__(self):
        if not (1 <= self.minutes_per_slot <= 1440 and 0 <= self.withdrawal_percent < 100
                and 1 <= self.acceptance_percent_of_submitted <= 100):
            raise ValueError("check writing time, withdrawal rate and yield among submitted drafts")


def allocate(hours: dict[str, Fraction], people: int) -> dict[str, int] | None:
    """Minimise the longest team workload per person, with no role sharing across teams."""
    counts = {k: MINIMUM[k] if h else 0 for k, h in hours.items()}
    extra = people - sum(counts.values())
    if extra < 0:
        return None
    active = [k for k, h in hours.items() if h]
    for _ in range(extra):
        # Any strictly faster schedule must increase this team's headcount.
        # A fixed specialist cap can only impose a separate lower bound.
        counts[max(active, key=lambda k: hours[k] / counts[k])] += 1
    return counts


def timing(team: Team, effort: dict, panel_cap: int | None, deadline: int) -> dict:
    """All hours include adjudication. Each cap applies only within its own roster."""
    hours = {k: sum(work.values()) for k, work in effort.items()}
    split = allocate(hours, team.people)
    weekly = Fraction(team.hours_per_week * (100 - team.reserve_percent), 100)
    weeks_available = Fraction((deadline - team.setup_months) * team.weeks_per_year, 12)
    limits = {"adoption": team.adjudication_hours, "panel": panel_cap}
    blocked = []
    floors = {}
    if split is None:
        blocked.append("insufficient_people")
    for k, cap in limits.items():
        dispute = effort[k]["adjudicator"]
        if cap is not None and dispute:
            if not cap:
                blocked.append(f"{k}_adjudication")
            else:
                floors[f"{k}_adjudication"] = dispute / cap
    durations = {}
    if not blocked:
        durations = {k: h / (weekly * split[k]) for k, h in hours.items() if h}
        durations.update(floors)
    weeks = max(durations.values(), default=None)
    # The deadline test asks about recruitment, independently of today's headcount.
    required = {k: max(MINIMUM[k], ceil(h / (weekly * weeks_available))) if h else 0 for k, h in hours.items()}
    too_slow = [k for k, duration in floors.items() if duration > weeks_available]
    too_slow.extend(k for k in blocked if k != "insufficient_people")
    return {
        "person_hours": float(sum(hours.values())),
        "person_hours_by_team": {k: float(v) for k, v in hours.items()},
        "person_hours_by_role": {k: {r: float(h) for r, h in work.items()} for k, work in effort.items()},
        "minimum_people_for_separate_roles": sum(MINIMUM[k] for k, h in hours.items() if h),
        "people_by_team": split,
        "blocked_by": blocked,
        "longest": [k for k, duration in durations.items() if duration == weeks],
        "production_weeks": float(weeks) if weeks is not None else None,
        "months_including_setup": float(team.setup_months + 12 * weeks / team.weeks_per_year)
        if weeks is not None else None,
        "deadline": {
            "months_including_setup": deadline,
            "blocked_by": too_slow,
            "minimum_people": None if too_slow else sum(required.values()),
            "minimum_people_by_team": None if too_slow else required,
            "adjudication_hours_needed_per_week": {
                k: float(effort[k]["adjudicator"] / weeks_available) for k in limits
            },
        },
    }


def forecast(team: Team, scenario: Scenario, commission: Commission, target: int, original_percent: int,
             *, source_rows: int | None = None, panel_cap: int | None = None, deadline: int = 12) -> dict:
    if not 1 <= target <= 1_000_000_000 or not 0 <= original_percent <= 100:
        raise ValueError("expected a positive target up to one billion and an original percentage from 0 to 100")
    if source_rows is not None and not 0 <= source_rows <= 1_000_000_000:
        raise ValueError("expected zero to one billion available source rows")
    if panel_cap is not None and not 0 <= panel_cap <= team.weekly_hours:
        raise ValueError("weekly panel adjudication limit must fit the total available hours after reserve")
    if not team.setup_months < deadline <= 1200:
        raise ValueError("deadline must be after setup and within 1200 months")
    minimum = (target * original_percent + 99) // 100
    adopted = target - minimum
    if source_rows is not None:
        adopted = min(adopted, source_rows * scenario.acceptance_percent // 100)
    original = target - adopted
    rows = Fraction(100 * adopted, scenario.acceptance_percent)
    submissions = Fraction(100 * original, commission.acceptance_percent_of_submitted)
    slots = submissions * 100 / (100 - commission.withdrawal_percent)
    dispute = Fraction(scenario.dispute_percent * scenario.extra_minutes_per_dispute, 100)
    work = {
        "adoption": {
            "author": rows * scenario.author_minutes / 60,
            "reviewer": rows * scenario.reviewer_minutes / 60,
            "adjudicator": rows * dispute / 60,
        },
        "writers": {"writer": slots * commission.minutes_per_slot / 60},
        "panel": {
            "reviewer-a": submissions * scenario.reviewer_minutes / 60,
            "reviewer-b": submissions * scenario.reviewer_minutes / 60,
            "adjudicator": submissions * dispute / 60,
        },
    }
    return {
        "target_accepted_meanings": target, "adopted": adopted, "original": original,
        "additional_original_due_to_source_limit": original - minimum,
        "expected_source_rows": float(rows), "expected_slots": float(slots),
        "expected_submissions": float(submissions), "expected_panel_reviews": float(2 * submissions),
        **timing(team, work, panel_cap, deadline),
    }


def run(args: argparse.Namespace) -> dict:
    team = Team(args.people, args.hours_per_week, args.weeks_per_year, args.setup_months,
                args.reserve_percent, args.adoption_adjudication_hours)
    scenario = SCENARIOS[args.scenario]
    commission = Commission(args.minutes_per_slot, args.withdrawal_percent, args.original_yield)
    percentages = args.original_percent or [0, 25, 50, 75, 100]
    if len(set(percentages)) != len(percentages):
        raise ValueError("use distinct original percentages")
    return {
        "scope": "Assumptions only. Distinct rosters with parallel work. Excludes independent evaluation and release.",
        "staff": {**asdict(team), "panel_adjudication_hours": args.panel_adjudication_hours},
        "adoption_and_panel_rates": asdict(scenario), "commission": asdict(commission),
        "source_row_limit": args.source_rows,
        "by_minimum_original_percent": {
            str(p): forecast(team, scenario, commission, args.target, p, source_rows=args.source_rows,
                             panel_cap=args.panel_adjudication_hours, deadline=args.within_months)
            for p in percentages
        },
    }


def register(commands) -> None:
    cmd = commands.add_parser("plan-mix", help="Estimate independent writing, panel and adoption staffing")
    cmd.add_argument("--target", type=int, default=20000, help="Total distinct accepted meanings")
    cmd.add_argument("--scenario", choices=SCENARIOS, default="central", help="Adoption and panel review rates")
    cmd.add_argument("--original-percent", type=int, action="append", help="Minimum original share; repeat to compare")
    cmd.add_argument("--source-rows", type=int, help="Cap adoption inputs; fill any shortfall with original work")
    cmd.add_argument("--minutes-per-slot", type=int, default=Commission.minutes_per_slot,
                     help="Mean writing effort over all slots including withdrawals")
    cmd.add_argument("--withdrawal-percent", type=int, default=Commission.withdrawal_percent)
    cmd.add_argument("--original-yield", type=int, default=Commission.acceptance_percent_of_submitted,
                     help="Assumed percentage of submitted drafts accepted after reconciliation")
    cmd.add_argument("--people", type=int, default=Team.people, help="Total across the separate teams")
    cmd.add_argument("--hours-per-week", type=int, default=Team.hours_per_week, help="Per person before reserve")
    cmd.add_argument("--weeks-per-year", type=int, default=Team.weeks_per_year)
    cmd.add_argument("--setup-months", type=int, default=Team.setup_months)
    cmd.add_argument("--reserve-percent", type=int, default=Team.reserve_percent)
    cmd.add_argument("--adoption-adjudication-hours", type=int, help="Weekly cap within adoption")
    cmd.add_argument("--panel-adjudication-hours", type=int, help="Separate weekly cap within the original panel")
    cmd.add_argument("--within-months", type=int, default=12, help="Also size staffing to finish within this period")
    cmd.set_defaults(run=run)
