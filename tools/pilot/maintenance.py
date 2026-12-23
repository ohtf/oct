# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Compare annual and cumulative identifier budgets, without exporting any selections."""

from collections.abc import Iterable
from pathlib import Path

from . import releases, settings, usage


def turnover(baseline: settings.Period, current: set[str], last: set[str],
             selected_before: set[str], seen_before: set[str]) -> dict:
    """Use only the ranking files. A return costs a place but no new distinct identifier."""
    universe = baseline.clinical_keys | baseline.product_keys
    first = current - selected_before
    unseen = first - seen_before
    return {
        "entering": len(current - last),
        "returning": len((current - last) & selected_before),
        "first_selected": len(first),
        "first_selected_allocation": baseline.allocation(first),
        "first_seen_and_selected": len(unseen),
        "first_seen_and_selected_allocation": baseline.allocation(unseen),
        "leaving": len(last - current),
        "leaving_absent_from_baseline": len(last - current - universe),
        "ever_selected": len(selected_before | current),
        "earlier_selections_outside_current": len(selected_before - current),
        "earlier_selections_absent_from_baseline": len(selected_before - universe),
    }


def score(target: settings.Period, selected: set[str], current: set[str],
          baseline_keys: set[str], target_keys: set[str]) -> dict:
    result = target.score(selected)
    shares = {
        **result["gp_percent_by_suffix"],
        **{name: row["percent_of_coded"] for name, row in result["emergency"].items()},
        "PCA": result["pca"]["percent"],
        "SCMD": result["scmd"]["percent"],
    }
    weakest = min(shares.values())
    return {
        **result,
        "outside_annual_selection": len(selected - current),
        "absent_from_baseline": len(selected - baseline_keys),
        "absent_from_target": len(selected - target_keys),
        "minimum_coded_percent": weakest,
        "weakest_groups": sorted(name for name, share in shares.items() if share == weakest),
    }


def compare(periods: Iterable[tuple[int, settings.Period, settings.Period]], *,
            k: int = 20000, batch: int = 5000, increments: tuple[int, ...] = (250, 500, 1000, 2000)) -> dict:
    """Freeze each selection on ranking inputs alone. Carry no scoring results into the next round."""
    if (any(type(n) is not int or n <= 0 for n in (k, batch, *increments))
            or len(set(increments)) != len(increments)):
        raise ValueError("expected positive whole budgets and distinct increments")
    results = {}
    initial = []
    last, selected_before, seen_before, staged = set(), set(), set(), set()
    last_year = None
    growing = {rate: set() for rate in increments}
    for step, (year, baseline, target) in enumerate(periods):
        if type(year) is not int or (last_year is not None and year != last_year + 1):
            raise ValueError("expected consecutive years in ascending order")
        last_year = year
        groups = baseline.groups(True)
        baseline_keys = baseline.clinical_keys | baseline.product_keys
        if not step:
            initial = settings.full_order(groups)
        if k + step * max(increments, default=0) > len(initial):
            raise ValueError("budget exceeds the distinct identifiers in the first baseline")
        current = set(usage.balanced_order(groups, k)) if step else set(initial[:k])
        movement = turnover(baseline, current, last, selected_before, seen_before)
        last = current
        selected_before.update(current)
        seen_before.update(baseline_keys)
        staged.update(usage.balanced_order(groups, batch, retained=staged))
        selections = {
            "static": set(initial[:k]),
            "annual": current,
            "retained": selected_before,
            "staged": staged,
        }
        for rate, kept in growing.items():
            kept.update(usage.balanced_order(groups, rate, retained=kept) if step else current)
            selections[f"add_{rate}"] = kept
            selections[f"initial_{rate}"] = set(initial[:len(kept)])
        target_keys = target.clinical_keys | target.product_keys
        results[str(year)] = {
            "turnover": movement,
            "strategies": {
                name: score(target, keys, current, baseline_keys, target_keys)
                for name, keys in selections.items()
            },
        }
    if not results:
        raise ValueError("expected at least one comparison")
    return results


def analyse(directory: Path) -> dict:
    files = {asset: asset.checked(directory) for asset in releases.GROUPS["settings"]}
    periods = ((year, baseline, target) for year, baseline, target, _, _ in settings.holdouts(files))
    return {
        "measure": "Exact identifier turnover and use. No estimate of new meanings or clinical coverage.",
        "periods": "Scored year Y. Rank GP and A&E in Y-2, medicines in October Y-1. Score in Y.",
        "sha256": {asset.filename: asset.sha256 for asset in files},
        "holdouts": compare(periods),
    }
