# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Repeat the English GP hold-out test without exporting the ranked identifiers."""

from collections.abc import Iterable
from pathlib import Path

from . import releases, usage
from .usage import Addition, Volume


def tie_range(previous: list[Addition], counts: dict[str, float], k: int) -> dict:
    """Vary only the choice at the earlier rank boundary, keeping the target fixed."""
    boundary = previous[k - 1].estimate
    fixed = [r for r in previous[:k] if r.estimate > boundary]
    tied = sorted(counts.get(r.identifier, 0) for r in previous if r.estimate == boundary)
    places = k - len(fixed)
    included = sum(counts.get(r.identifier, 0) for r in fixed)
    total = sum(counts.values())
    return {
        "boundary_size": len(tied),
        "places": places,
        "lowest_percent": 100 * (included + sum(tied[:places])) / total,
        "highest_percent": 100 * (included + sum(tied[-places:])) / total,
    }


def entry_rank(previous: list[Addition], counts: dict[str, float]) -> dict:
    """Retrospective cut required at each target. A missing rank is unattainable."""
    thresholds = {str(p): None for p in usage.TARGETS}
    total = sum(counts.values())
    covered = 0
    goals = iter(usage.TARGETS)
    goal = next(goals)
    for rank, row in enumerate(previous, 1):
        covered += counts.get(row.identifier, 0)
        while covered * 100 >= total * goal:
            thresholds[str(goal)] = rank
            goal = next(goals, None)
            if goal is None:
                return thresholds
    return thresholds


def compare(years: Iterable[tuple[str, list[Addition]]], k: int) -> dict:
    """Read in chronological order. Keep at most two years of rows at a time."""
    series = iter(years)
    first, previous = next(series, ("", []))
    if not 0 < k <= len(previous):
        raise ValueError("rank cut must be within the initial dataset")
    initial = {r.identifier for r in previous[:k]}
    ever = initial.copy()
    results = {}
    baseline = first
    for year, target in series:
        if not year > baseline:
            raise ValueError("expected distinct periods in chronological order")
        comparison = usage.compare(previous, target, k)
        counts = {row.identifier: row.estimate for row in target}
        prior = {row.identifier for row in previous}
        current = {row.identifier for row in target[:k]}
        volume = Volume.from_rows(target)
        new_entries = current - ever
        # All selection rules below are frozen before updating the cumulative set.
        results[year] = {
            "previous": baseline,
            "initial_top_on_target": volume.subset(r for r in target if r.identifier in initial),
            "all_prior_top_sets_on_target": volume.subset(r for r in target if r.identifier in ever),
            "prior_top_union_size": len(ever),
            "entering_top_since_previous": k - comparison["common_identifiers_in_top_sets"],
            "first_time_in_any_top_set": len(new_entries),
            "entering_top_absent_from_previous_file": len(current - prior),
            "absent_from_previous_file": volume.subset(r for r in target if r.identifier not in prior),
            "frozen_boundary_sensitivity": tie_range(previous, counts, k),
            "first_previous_rank_by_target_percent": entry_rank(previous, counts),
            "comparison": comparison,
        }
        ever.update(current)
        baseline, previous = year, target
    if not results:
        raise ValueError("expected at least two periods")
    return {
        "measure": "record additions only; no OCT concepts or clinical equivalence inferred",
        "initial": first,
        "cut": k,
        "distinct_in_any_top_set": len(ever),
        "holdouts": results,
    }


def analyse(directory: Path, k: int) -> dict:
    years = ((asset.filename, usage.read_usage(asset.checked(directory))) for asset in releases.GP_SERIES)
    return {
        "sha256": {asset.filename: asset.sha256 for asset in releases.GP_SERIES},
        **compare(years, k),
    }
