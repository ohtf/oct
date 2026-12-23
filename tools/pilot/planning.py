# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Capacity scenarios for R1. Keep observed recommendations separate from assumed acceptance."""

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
from math import sqrt
from pathlib import Path

from . import history, releases, review, rxnorm_history, sources, study, trends, triage


@dataclass(frozen=True)
class Team:
    people: int = 4
    hours_per_week: int = 20
    weeks_per_year: int = 46
    setup_months: int = 3
    reserve_percent: int = 0
    adjudication_hours: int | None = None

    def __post_init__(self):
        if not (3 <= self.people <= 10000 and 1 <= self.hours_per_week <= 168
                and 1 <= self.weeks_per_year <= 52 and 0 <= self.setup_months <= 120
                and 0 <= self.reserve_percent < 100):
            raise ValueError("check staffing, time and reserve; at least three independent people are required")
        if self.adjudication_hours is not None and not 0 <= self.adjudication_hours <= self.weekly_hours:
            raise ValueError("weekly adjudication hours must be within the available team hours after reserve")

    @property
    def weekly_hours(self) -> float:
        return self.people * self.hours_per_week * (100 - self.reserve_percent) / 100

    @property
    def reserved_annual_hours(self) -> float:
        return self.people * self.hours_per_week * self.weeks_per_year * self.reserve_percent / 100

    def schedule(self, hours: dict[str, float]) -> dict:
        """Parallel work at full utilisation, with adjudication inside the same pool."""
        total = sum(hours.values())
        specialist = hours["adjudicator"]
        pooled = total / self.weekly_hours
        cap = self.adjudication_hours
        constraint, weeks = "team", pooled
        if cap is not None and specialist > cap * pooled:
            constraint = "adjudication"
            weeks = specialist / cap if cap else None
        return {
            "person_hours_by_role": hours,
            "person_hours": total,
            "weekly_adjudication_hours_at_pooled_pace": specialist / pooled if pooled else 0,
            "constraint": constraint,
            "production_weeks": weeks,
            "months_including_setup": None if weeks is None else self.setup_months + 12 * weeks / self.weeks_per_year,
        }


@dataclass(frozen=True)
class Scenario:
    author_minutes: int
    reviewer_minutes: int
    dispute_percent: int
    extra_minutes_per_dispute: int
    acceptance_percent: int

    @property
    def arbitration_minutes(self) -> float:
        return self.dispute_percent * self.extra_minutes_per_dispute / 100

    def required_rows(self, target: int) -> int:
        return (target * 100 + self.acceptance_percent - 1) // self.acceptance_percent

    def workload(self, candidates: float) -> dict[str, float]:
        return {
            "author": candidates * self.author_minutes / 60,
            "reviewer": candidates * self.reviewer_minutes / 60,
            "adjudicator": candidates * self.arbitration_minutes / 60,
        }

    def forecast(self, team: Team, target: int) -> dict:
        if not 1 <= target <= 1_000_000_000:
            raise ValueError("target must be a positive whole number up to one billion")
        expected = target * 100 / self.acceptance_percent
        schedule = team.schedule(self.workload(expected))
        # Illustrative later study, separate from the 120-task pilot.
        assessment = len(study.SETTINGS) * 1000 * 2 * 2 * 3 / 60
        audit = target * (0.10 + 0.90 * 0.10) * 5 / 60
        months = schedule["months_including_setup"]
        return {
            "target_accepted_meanings": target,
            "expected_candidate_rows": expected,
            **schedule,
            "illustrative_later_assessment_hours": assessment,
            "illustrative_audit_hours": audit,
            "months_with_sequential_assessment_and_audit": (
                None if months is None else months + 12 * (assessment + audit) / team.weekly_hours / team.weeks_per_year
            ),
        }


SCENARIOS = {
    "clear_evidence": Scenario(2, 2, 10, 5, 90),
    "central": Scenario(4, 3, 20, 10, 75),
    "specialist": Scenario(8, 6, 30, 20, 60),
}


def scenarios(team: Team, targets: list[int]) -> dict:
    if not targets or len(targets) != len(set(targets)):
        raise ValueError("provide distinct targets")
    return {
        "scope": "Assumptions only. No clinical coverage, evidence clearance, measured acceptance or release date.",
        "team": {**asdict(team), "available_hours_per_week": team.weekly_hours,
                 "reserved_hours_per_year": team.reserved_annual_hours},
        "scenarios": {
            name: {
                "assumptions": asdict(case),
                "sample_500_person_hours": sum(case.workload(500).values()),
                "sample_500_assumed_acceptances": 500 * case.acceptance_percent / 100,
                "targets": {str(n): case.forecast(team, n) for n in targets},
            }
            for name, case in SCENARIOS.items()
        },
    }


def measured(team: Team, report: dict) -> dict:
    projection = report["source_weighted_projection"]
    return {
        "scope": "One pass over this pool, including the sample. Recommendations only; no acceptance forecast.",
        "queued": report["queued"],
        "paired": report["paired"],
        "states": report["states"],
        "observed_person_hours": report["person_hours"],
        "projected_full_pool": None if projection is None else {
            "pool_rows": projection["pool_rows"],
            "recommended_rows": projection["recommended_rows"],
            **team.schedule(projection["person_hours_by_role"]),
        },
    }


def sampling(population: Counter, sample: Counter) -> dict:
    """Sensitivity of a source-weighted projection. The actual queue is deterministic."""
    if not population or sample.keys() - population.keys() or any(
            total < 1 or not 0 <= sample[source] <= total for source, total in population.items()):
        raise ValueError("expected a sample from each known population or zero for an omitted source")
    size = population.total()

    def max_variance(total: int, n: int) -> float:
        # Binary outcome, simple random sampling without replacement within one source.
        if total == n:
            return 0.0
        half = total // 2
        return half * (total - half) * (total - n) / (size ** 2 * n * (total - 1))

    return {
        "scope": "Fixed queue. Hypothetical independent random samples by source only, no confidence interval.",
        "unsampled_rows": size - sample.total(),
        "by_source": {
            source: {
                "pool_rows": total, "sampled": sample[source],
                "projected_rows_per_changed_recommendation": total / sample[source] if sample[source] else None,
            } for source, total in sorted(population.items())
        },
        "hypothetical_max_standard_error_percentage_points": 100 * sqrt(sum(
            max_variance(total, sample[source]) for source, total in population.items()
        )) if all(sample[s] for s in population) else None,
    }


def describe_supply(selected: list[sources.Candidate], targets: list[int]) -> dict:
    total = len(selected)
    return {
        "rows": total,
        "distinct_normalised_spellings": len({triage.spelling(r.description) for r in selected}),
        "targets": {
            str(n): {
                "required_percent_of_rows": 100 * n / total if total else None,
                "additional_rows_at_assumed_yield": {
                    name: max(0, scenario.required_rows(n) - total) for name, scenario in SCENARIOS.items()
                },
            } for n in targets
        },
    }


def supply(rows: list[sources.Candidate], targets: list[int], rx_2019: rxnorm_history.Snapshot | None = None) -> dict:
    """Count possible inputs under alternative exclusions. No use of sample decisions or comparator ranks."""
    def describe(selected: list[sources.Candidate]) -> dict:
        return describe_supply(selected, targets)

    historical = [r for r in rows if r.source != "RXNORM" and r.same_in_2019]
    result = {
        "scope": "Overlapping alternatives. At most one new meaning per row. No evidence or rights decisions.",
        "all": describe(rows),
        "without_rxnorm_scd": describe([r for r in rows if r.source != "RXNORM" or r.kind != "SCD"]),
        "without_rxnorm_scd_min": describe([
            r for r in rows if r.source != "RXNORM" or r.kind in {"IN", "PIN", "DF"}
        ]),
        "without_rxnorm": describe([r for r in rows if r.source != "RXNORM"]),
        "without_us_english": describe([r for r in rows if sources.ALL_SOURCES[r.source].language != "en-US"]),
        "same_key_and_wording_in_2019": describe(historical),
        "cc0_only": describe([r for r in rows if sources.ALL_SOURCES[r.source].licence == "CC0-1.0"]),
    }
    if rx_2019 is not None:
        medicines = [r for r in rows if r.source == "RXNORM" and r.source_id in rx_2019
                     and rx_2019[r.source_id].name == r.description]
        result["same_key_and_wording_in_2019_including_rxnorm"] = describe(historical + medicines)
    return result


def burden(team: Team, count: int) -> dict:
    return {
        "checks": count,
        "hours_at_minutes_per_check": {str(t): count * t / 60 for t in (5, 10, 20)},
        "minutes_available_per_check_if_only_work": 60 * team.reserved_annual_hours / count if count else None,
    }


def maintenance(directory: Path, team: Team) -> dict:
    """Apply a sensitivity grid to observed counts without linking or adding the two series."""
    changes = history.analyse(directory, None, None, None)["changes_from_previous"]
    gp = trends.analyse(directory, 20000)["holdouts"]

    return {
        "scope": "Separate workloads. Only the counts are observed. GP rank changes cannot direct OCT authoring.",
        "orphanet_selection_changes": {
            str(y): burden(team, sum(row[key] for key in (
                "entered_selection", "left_selection", "retained_renamed", "retained_type_only"
            ))) for y, row in changes.items()
        },
        "gp_rank_entrants": {name: burden(team, row["entering_top_since_previous"]) for name, row in gp.items()},
    }


def run(args: argparse.Namespace) -> dict:
    team = Team(args.people, args.hours_per_week, args.weeks_per_year, args.setup_months,
                args.reserve_percent, args.adjudication_hours)
    targets = args.target or [1000, 5000, 20000, 50000]
    result = scenarios(team, targets)
    if args.pool and not args.queue:
        raise ValueError("--pool requires a review queue")
    pool = args.pool or "initial"
    pools = {}
    if args.supply or args.queue is not None:
        directory = releases.workspace()
        for name in sources.POOLS if args.supply else [pool]:
            pools[name] = sources.harvest(directory, name)
    series = rxnorm_history.read_series(releases.workspace()) if args.rxnorm_history else None
    if args.supply:
        old = series["2019-12-02"] if series is not None else None
        result["supply"] = supply([row for rows in pools.values() for row in rows], targets, old)
    if args.queue is not None:
        report = review.summarise(directory, args.queue, pools[pool])
        population = Counter(r.source for r in pools[pool])
        sample = Counter({key: counts["sampled"] for key, counts in report["by_source"].items()})
        result["review"] = {"pool": pool, **measured(team, report), "sampling": sampling(population, sample)}
    if args.history:
        result["maintenance"] = maintenance(releases.workspace(), team)
    if series is not None:
        changes = rxnorm_history.turnover(series)
        result["rxnorm_maintenance"] = {
            "scope": "Alternative workloads. Do not add the annual and monthly comparisons.",
            "december_to_december": {
                day: burden(team, values["checks"]) for day, values in changes["december_to_december"].items()
            },
            "monthly_checks_in_2026": burden(team, changes["monthly_checks"]),
        }
    return result


def register(commands) -> None:
    plan = commands.add_parser("plan", help="Estimate review time and test staffing and maintenance assumptions")
    plan.add_argument("queue", nargs="?", help="Also measure this private review (never assumes acceptance)")
    plan.add_argument("--pool", choices=sources.POOLS, help="Queue source pool, default: initial")
    plan.add_argument("--target", type=int, action="append", help="Assumed accepted meanings; repeat for more sizes")
    plan.add_argument("--people", type=int, default=Team.people)
    plan.add_argument("--hours-per-week", type=int, default=Team.hours_per_week, help="Per person before reserve")
    plan.add_argument("--weeks-per-year", type=int, default=Team.weeks_per_year)
    plan.add_argument("--setup-months", type=int, default=Team.setup_months)
    plan.add_argument("--reserve-percent", type=int, default=Team.reserve_percent, help="Set aside for maintenance")
    plan.add_argument("--adjudication-hours", type=int, help="Weekly cap within remaining team hours")
    plan.add_argument("--history", action="store_true", help="Use pinned annual GP and Orphanet counts")
    plan.add_argument("--rxnorm-history", action="store_true",
                      help="Compare annual and monthly RxNorm checks and add a six-source 2019 test to --supply")
    plan.add_argument("--supply", action="store_true", help="Check target sizes against both pinned candidate pools")
    plan.set_defaults(run=run)
