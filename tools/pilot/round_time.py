# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1/R12: one complete commissioning round, with no overlap between writing and panel work."""

import argparse
from dataclasses import asdict, dataclass
from fractions import Fraction

from . import authoring, commission, draft_review, mix, planning

LIMIT = min(commission.MAX_BATCHES, draft_review.MAX_BATCHES)


@dataclass(frozen=True)
class Administration:
    """Unmeasured minutes. Record later brief and submission checks separately in plan-checks."""

    boundary: int = 30
    disclosure: int = 10
    brief: int = 60
    packet: int = 5
    approval: int = 10
    handover: int = 15
    return_record: int = 10
    access: int = 20
    audit: int = 30
    audit_per_slot: int = 1
    register: int = 15

    def __post_init__(self):
        if not all(1 <= value <= 1440 for value in asdict(self).values()):
            raise ValueError("use 1 to 1,440 minutes for each commissioning activity")


def divide(n: int, people: int) -> list[int]:
    whole, extra = divmod(n, people)
    return [whole + (i < extra) for i in range(people)]


def layouts(n: int, capacity: int):
    """Every useful commission count for one brief, each with its fewest batches."""
    batch = authoring.MAX_SLOTS
    if capacity <= batch:
        count = (n + capacity - 1) // capacity
        if count <= LIMIT:
            yield count, divide(n, count)
        return
    # A commission fits at most two full batches. Open a second batch only
    # in the rooms needed for the excess over one full batch per room.
    for count in range((n + capacity - 1) // capacity, (n + batch - 1) // batch + 1):
        extra = n - batch * count
        if extra <= 0:
            yield count, divide(n, count)
        else:
            doubles = (extra + capacity - batch - 1) // (capacity - batch)
            yield count + doubles, [batch + x for x in divide(extra, doubles)] + [batch] * (count - doubles)


def pack(slots: int, briefs: int, writers: int) -> list[list[int]]:
    """Minimise commissions, then batches, across equally sized briefs (within one slot)."""
    if not (1 <= briefs <= min(slots, LIMIT) and slots <= LIMIT * authoring.MAX_SLOTS
            and 1 <= writers <= min(slots, commission.MAX_SLOTS)):
        raise ValueError("check briefs, writers and slots against the joint round limits")
    capacity = min(commission.MAX_SLOTS, commission.MAX_PER_WRITER * writers)
    # Retain the least commissions for each possible running batch count.
    best = {0: (0, [])}
    for size in divide(slots, briefs):
        next_best = {}
        for batches, rooms in layouts(size, capacity):
            for used, (count, chosen) in best.items():
                total = used + batches
                if total <= LIMIT and (total not in next_best or count + len(rooms) < next_best[total][0]):
                    next_best[total] = count + len(rooms), [*chosen, rooms]
        if not next_best:
            raise ValueError("cannot fit the briefs in one joint review; check writers, slots and batch limits")
        best = next_best
    return min((count, used, chosen) for used, (count, chosen) in best.items())[2]


def allocation(layout: list[list[int]], writers: int) -> tuple[list[int], list[int]]:
    """Rotate the starting writer. One packet per active writer in each commission."""
    slots, packets = [0] * writers, [0] * writers
    start = 0
    for brief in layout:
        for size in brief:
            for i, count in enumerate(divide(size, writers)):
                who = (start + i) % writers
                slots[who] += count
                packets[who] += bool(count)
            start = (start + size) % writers
    return slots, packets


def forecast(slots: int, submissions: int, briefs: int, writers: int, panel_people: int,
             *, adoption_rows: int = 0, adoption_people: int = 0, scenario: str = "central",
             minutes_per_slot: int = mix.Commission.minutes_per_slot, administration: Administration = Administration(),
             administration_percent: int = 100, hours_per_week: int = 10, weeks_per_year: int = 46,
             setup_months: int = 3) -> dict:
    if not (0 <= submissions <= slots and 3 <= panel_people <= 10000 and 1 <= minutes_per_slot <= 1440
            and 1 <= administration_percent <= 1000 and 1 <= hours_per_week <= 168
            and 1 <= weeks_per_year <= 52 and 0 <= setup_months <= 120 and scenario in planning.SCENARIOS):
        raise ValueError("check submissions, panel size, scenario, working time and commissioning rates")
    if not ((adoption_rows == 0 and adoption_people == 0)
            or (1 <= adoption_rows <= 1_000_000_000 and 3 <= adoption_people <= commission.MAX_OUTSIDE)):
        raise ValueError("for parallel adoption supply both rows and a separate roster of 3 to 1,000 people")
    layout = pack(slots, briefs, writers)
    assigned, sessions = allocation(layout, writers)
    rooms, packets = sum(map(len, layout)), sum(sessions)
    batches = sum((n + authoring.MAX_SLOTS - 1) // authoring.MAX_SLOTS for brief in layout for n in brief)
    rates = planning.SCENARIOS[scenario]
    admin = administration
    hours, weeks = {}, {}
    extra = 0

    def stage(name, minutes, busiest=None, *, overhead=True):
        nonlocal extra
        factor = Fraction(administration_percent if overhead else 100, 6000)
        hours[name] = minutes * factor
        weeks[name] = (minutes if busiest is None else busiest) * factor / hours_per_week
        if overhead:
            extra += hours[name]

    def reviews(name, n, people, first):
        # For item i the reviewers are i and i+1; the adjudicator is i+2 (modulo people).
        # Each full rotation adds the same load to everyone. Account for the tail exactly.
        second = rates.reviewer_minutes
        turns, tail = divmod(n, people)
        peak = turns * (first + second)
        if tail:
            peak += max(first, second) if tail == 1 else first + second
        stage(name + "_reviews", n * (first + second), peak, overhead=False)
        dispute = Fraction(rates.dispute_percent * rates.extra_minutes_per_dispute, 100)
        stage(name + "_disputes", n * dispute, (turns + bool(tail)) * dispute, overhead=False)

    stage("boundaries", rooms * admin.boundary)
    stage("lead_disclosures", rooms * len(commission.LEADS) * admin.disclosure, rooms * admin.disclosure)
    stage("writer_disclosures", packets * admin.disclosure, max(sessions) * admin.disclosure)
    stage("briefs", briefs * admin.brief)
    stage("packets", packets * admin.packet)
    for lead in commission.LEADS:
        stage(lead + "_approval", rooms * admin.approval)
    stage("handovers", packets * admin.handover)
    stage("writing", slots * minutes_per_slot, max(assigned) * minutes_per_slot, overhead=False)
    stage("returns", packets * admin.return_record, max(sessions) * admin.return_record)
    stage("access_reviews", packets * admin.access)
    stage("closing_audits", rooms * admin.audit + slots * admin.audit_per_slot)
    stage("joint_register", admin.register)
    before_panel = sum(weeks.values())
    reviews("panel", submissions, panel_people, rates.reviewer_minutes)
    original = sum(weeks.values())
    if adoption_rows:
        reviews("adoption", adoption_rows, adoption_people, rates.author_minutes)
    adoption = sum(weeks.values()) - original
    duration = max(original, adoption)
    staff = {**dict.fromkeys(commission.LEADS, 1), "writers": writers, "panel": panel_people,
             "adoption": adoption_people}
    return {
        "scope": "Assumptions only. One joint round through first reviews. No yield, eligibility or release decision.",
        "slots": slots, "submissions": submissions, "adoption_rows": adoption_rows, "briefs": briefs,
        "commissions": rooms, "batches": batches, "packets": packets,
        "slots_per_commission_by_brief": layout,
        "max_slots_per_writer": max(assigned), "max_packets_per_writer": max(sessions),
        "people_by_team": staff, "people_reserved": sum(staff.values()),
        "weekly_hours_upper_bound": hours_per_week * (adoption_people + max(len(commission.LEADS), writers, panel_people)),
        "hours_per_week": hours_per_week, "weeks_per_year": weeks_per_year, "setup_months": setup_months,
        "minutes_per_slot": minutes_per_slot, "review_rates": asdict(rates),
        "administration_minutes": asdict(admin), "administration_percent": administration_percent,
        "person_hours_by_stage": {k: float(v) for k, v in hours.items()},
        "commission_person_hours": float(extra), "person_hours": float(sum(hours.values())),
        "weeks_by_stage": {k: float(v) for k, v in weeks.items()},
        "weeks_before_panel": float(before_panel), "original_weeks": float(original),
        "adoption_weeks": float(adoption), "production_weeks": float(duration),
        "months_including_setup": float(setup_months + 12 * duration / weeks_per_year),
    }


def run(args: argparse.Namespace) -> dict:
    admin = Administration(**{key: getattr(args, key) for key in asdict(Administration())})
    return forecast(
        args.slots, args.submissions, args.briefs, args.writers, args.panel_people,
        adoption_rows=args.adoption_rows, adoption_people=args.adoption_people, scenario=args.scenario,
        minutes_per_slot=args.minutes_per_slot, administration=admin, administration_percent=args.administration_percent,
        hours_per_week=args.hours_per_week, weeks_per_year=args.weeks_per_year, setup_months=args.setup_months,
    )


def register(commands) -> None:
    cmd = commands.add_parser("plan-round", help="Budget a complete clean-room round before any panel work",
                              formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    cmd.add_argument("--slots", type=int, required=True, help="Whole slots, including withdrawals")
    cmd.add_argument("--submissions", type=int, required=True, help="Whole submissions going to both reviewers")
    cmd.add_argument("--briefs", type=int, default=1, help="Distinct briefs splitting the slots evenly")
    cmd.add_argument("--writers", type=int, required=True, help="Writers available across all briefs")
    cmd.add_argument("--panel-people", type=int, default=3, help="Separate panel including adjudication")
    cmd.add_argument("--adoption-rows", type=int, default=0, help="Source candidates assessed in parallel")
    cmd.add_argument("--adoption-people", type=int, default=0, help="Separate people for source assessments")
    cmd.add_argument("--scenario", choices=planning.SCENARIOS, default="central", help="First reviews and disputes")
    cmd.add_argument("--minutes-per-slot", type=int, default=mix.Commission.minutes_per_slot, help="Writing time")
    cmd.add_argument("--hours-per-week", type=int, default=10, help="Productive time per person")
    cmd.add_argument("--weeks-per-year", type=int, default=46, help="Working weeks")
    cmd.add_argument("--setup-months", type=int, default=3, help="Once for both routes")
    cmd.add_argument("--administration-percent", type=int, default=100, help="Scale all commissioning time only")
    for key, default in asdict(Administration()).items():
        cmd.add_argument("--" + key.replace("_", "-") + "-minutes", dest=key, type=int, default=default,
                         help=f"Minutes for {key.replace('_', ' ')} before scaling")
    cmd.set_defaults(run=run)
