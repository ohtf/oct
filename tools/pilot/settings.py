# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""How many distinct identifiers would serve several recording tasks at once?

Only count exact appearances of opaque keys. No crosswalk, ranking or
individual key may leave this analysis. Never use it to author descriptions.
"""

from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cached_property
from itertools import accumulate
from math import gcd, lcm
from pathlib import Path

from . import dispensing, emergency, gps, medicines, releases, usage

GOALS = (80, 90, 95, 98, 99)
Groups = dict[str, dict[str, float]]


@dataclass
class Period:
    gp: list[usage.Addition]
    fields: dict[str, emergency.Field]
    pca: Counter
    all_items: int
    stock: medicines.Stock

    @cached_property
    def suffixes(self) -> Groups:
        return usage.by_suffix(self.gp)

    def groups(self, split_gp: bool) -> Groups:
        gp = self.suffixes if split_gp else {"GP": {r.identifier: r.estimate for r in self.gp}}
        return {**gp, **{name: field.counts for name, field in self.fields.items()},
                "PCA": self.pca, "SCMD": self.stock.pairs}

    @cached_property
    def clinical_keys(self) -> set[str]:
        return {r.identifier for r in self.gp}.union(*(f.counts for f in self.fields.values()))

    @cached_property
    def product_keys(self) -> set[str]:
        return self.pca.keys() | self.stock.pairs.keys()

    def allocation(self, selected: set[str]) -> dict:
        clinical = self.clinical_keys & selected
        products = self.product_keys & selected
        return {
            "gp_or_emergency_only": len(clinical - products),
            "medicines_only": len(products - clinical),
            "both": len(clinical & products),
        }

    def summary(self) -> dict:
        gp = {r.identifier for r in self.gp}
        fields = set().union(*(field.counts for field in self.fields.values()))
        products = self.product_keys
        return {
            "distinct_across_settings": len(gp | fields | products),
            "gp": {"identifiers": len(gp), "estimated_additions": usage.Volume.from_rows(self.gp).estimate},
            "emergency": {name: f.profile() for name, f in self.fields.items()},
            "pca": {"products": len(self.pca), "items": self.all_items, "coded_items": self.pca.total()},
            "scmd": self.stock.summary(),
            "shared_gp_emergency": len(gp & fields),
            "shared_gp_medicines": len(gp & products),
            "shared_emergency_medicines": len(fields & products),
            "shared_pca_scmd": len(self.pca.keys() & self.stock.pairs.keys()),
        }

    def score(self, selected: set[str]) -> dict:
        gp = usage.Volume.from_rows(self.gp)
        pca = medicines.subset(self.pca, selected)
        return {
            "places": len(selected),
            "gp": gp.subset(r for r in self.gp if r.identifier in selected),
            "gp_percent_by_suffix": usage.suffix_shares(self.suffixes, selected),
            "emergency": {name: f.subset(selected) for name, f in self.fields.items()},
            "pca": {**pca, "percent_of_all_items": 100 * pca["matched"] / self.all_items},
            **self.stock.score(selected),
        }


def first_rank(weights: list[int], required: int) -> int:
    for rank, total in enumerate(accumulate(weights), 1):
        if total >= required:
            return rank
    raise ValueError("insufficient weight in the full selection")


def lower_bound(groups: Groups, goal: int) -> int:
    """A necessary number of distinct keys, even with knowledge of the scored data.

    Give each group a weight inversely proportional to its last required
    single-group count. Any feasible selection must cover at least the sum of
    the weighted requirements. Rank the *combined* weights to allow overlap.
    Work in half-counts and scale by a common multiple to keep comparisons exact.
    """
    if not groups or type(goal) is not int or not 0 < goal <= 100:
        raise ValueError("expected groups and a whole percentage in (0, 100]")
    boundary, needs = {}, {}
    largest_single = 0
    for name, counts in groups.items():
        units = sorted(map(usage.half_units, counts.values()), reverse=True)
        if not units or not units[-1]:
            raise ValueError("expected positive counts in half units")
        # A sum of these counts can reach only a multiple of their common divisor.
        step = gcd(*units)
        needs[name] = step * ((sum(units) // step * goal + 99) // 100)
        rank = first_rank(units, needs[name])
        largest_single = max(largest_single, rank)
        boundary[name] = units[rank - 1]
    scale = lcm(*boundary.values())
    combined = Counter()
    required = 0
    for name, counts in groups.items():
        factor = scale // boundary[name]
        required += factor * needs[name]
        for key, count in counts.items():
            combined[key] += factor * int(2 * count)
    return max(largest_single, first_rank(sorted(combined.values(), reverse=True), required))


def thresholds(order: list[str], groups: Groups) -> dict:
    """First prefix meeting each goal in every group, or null if any falls short."""
    positions = {key: rank for rank, key in enumerate(order, 1)}
    if len(positions) != len(order):
        raise ValueError("repeated place in ranking")
    if not groups or any(not counts or min(counts.values()) <= 0 for counts in groups.values()):
        raise ValueError("expected positive counts in each group")
    ranks = {goal: 0 for goal in GOALS}
    missing = {goal: [] for goal in GOALS}
    for name, counts in sorted(groups.items()):
        total = sum(map(usage.half_units, counts.values()))
        matched = sorted((positions[k], usage.half_units(n)) for k, n in counts.items() if k in positions)
        i, covered = 0, 0
        for goal in GOALS:
            while i < len(matched) and 100 * covered < goal * total:
                covered += matched[i][1]
                i += 1
            if 100 * covered < goal * total:
                missing[goal].append(name)
            else:
                ranks[goal] = max(ranks[goal], matched[i - 1][0])
    return {str(goal): {"rank": None if missing[goal] else ranks[goal], "unreachable": missing[goal]}
            for goal in GOALS}


def full_order(groups: Groups) -> list[str]:
    return usage.balanced_order(groups, len(set().union(*groups.values())))


def compare(previous: Period, target: Period, cuts: tuple[int, ...] = emergency.CUTS) -> dict:
    if not cuts or min(cuts) < 1 or max(cuts) > len(previous.gp):
        raise ValueError("budgets must fit the earlier GP ranking")
    # Fix each order using only earlier data. A revision to the scoring period
    # cannot affect membership.
    gp = [r.identifier for r in previous.gp]
    orders = {"gp_frequency": gp}
    for split, name in ((False, "all_settings"), (True, "all_settings_by_suffix")):
        groups = previous.groups(split)
        orders[name] = full_order(groups)
        if split:
            clinical = {k: v for k, v in groups.items() if k not in {"PCA", "SCMD"}}
            orders["gp_and_emergency_by_suffix"] = usage.balanced_order(clinical, max(cuts))
    scores = {}
    for k in cuts:
        scores[str(k)] = {}
        for name, order in orders.items():
            selected = set(order[:k])
            scores[str(k)][name] = {
                "earlier_allocation": previous.allocation(selected),
                **target.score(selected),
            }
    sizes = {}
    for split, name in ((False, "all_settings"), (True, "all_settings_by_suffix")):
        groups = target.groups(split)
        # Score the frozen order first. The later order is a hindsight comparison only.
        frozen = thresholds(orders[name], groups)
        hindsight = thresholds(full_order(groups), groups)
        sizes[name] = {
            str(goal): {
                "earlier_order_on_target": frozen[str(goal)],
                "target_lower_bound": lower_bound(groups, goal),
                "target_constructed_upper_bound": hindsight[str(goal)]["rank"],
            } for goal in GOALS
        }
    return {
        "earlier": previous.summary(), "later": target.summary(),
        "all_earlier_keys": target.score(set(orders["all_settings"])),
        "cuts": scores, "thresholds": sizes,
    }


def read_community(path: Path, month: str) -> tuple[Counter, Counter]:
    counts = Counter()
    presentations = Counter()
    for row in dispensing.pca_records(path, month):
        key, n = row["SNOMED_CODE"], int(row["ITEMS"])
        presentations[row["BNF_PRESENTATION_CODE"]] += n
        if key not in {"", "-1"}:
            counts[key] += n
    if not counts:
        raise ValueError("no PCA product identifiers")
    return counts, presentations


@dataclass
class October:
    products: Counter
    presentations: Counter
    provisional: medicines.Stock
    final: medicines.Stock

    def period(self, gp: Path, fields: dict[str, emergency.Field], *, baseline: bool) -> Period:
        period = Period(usage.read_usage(gp), fields, self.products, self.presentations.total(),
                        self.provisional if baseline else self.final)
        for row in period.gp:
            gps.partition(row.identifier)
        if set(period.suffixes) != usage.TAGS | {"other"}:
            raise ValueError("expected all eight GP groups")
        return period

    def changes(self, previous: "October") -> dict:
        # Check each key system separately. BNF codes never enter the joint ranking.
        return {
            "items_with_earlier_bnf": sum(self.presentations[k] for k in previous.presentations),
            "items_with_earlier_product": sum(self.products[k] for k in previous.products),
            "items_partition_00": sum(n for k, n in self.products.items() if gps.partition(k) == "00"),
            "provisional_pairs_partition_00": sum(n for k, n in self.provisional.pairs.items()
                                                  if gps.partition(k) == "00"),
            "final_pairs_partition_00": sum(n for k, n in self.final.pairs.items() if gps.partition(k) == "00"),
            "final_pairs_with_provisional_product": sum(self.final.pairs[k] for k in self.provisional.pairs),
        }


def revisions(previous: Period, target: Period, revised: medicines.Stock,
              provisional: medicines.Stock, k: int = 20000) -> dict:
    groups = previous.groups(True)
    frozen = set(usage.balanced_order(groups, k))
    groups["SCMD"] = revised.pairs
    retrospective = set(usage.balanced_order(groups, k))
    return {
        "places": k,
        "changed_places": len(retrospective - frozen),
        "earlier_final": revised.summary(),
        "later_provisional": provisional.summary(),
        "frozen_on_provisional": provisional.score(frozen),
        "frozen_on_final": target.stock.score(frozen),
        "revised_on_final": target.score(retrospective),
    }


def holdouts(files: dict[releases.Asset, Path]) -> Iterator[tuple[int, Period, Period, October, October]]:
    """Share the same earlier ranking inputs and final scoring periods across tests."""
    fields = emergency.years(files[releases.ECDS_2023], files[releases.ECDS_2025])
    gp = dict(zip(range(2020, 2026), releases.GP_SERIES[1:], strict=True))

    def october(year: int) -> October:
        pca, provisional, final = releases.OCTOBERS[year]
        month = f"{year}10"
        return October(*read_community(files[pca], month),
                       medicines.read_stock(files[provisional], month),
                       medicines.read_stock(files[final], month))

    before = october(2021)
    for year in range(2022, 2026):
        after = october(year)
        previous = before.period(files[gp[year - 2]], fields[year - 2], baseline=True)
        target = after.period(files[gp[year]], fields[year], baseline=False)
        yield year, previous, target, before, after
        before = after


def analyse(directory: Path, gps_file: Path | None = None) -> dict:
    files = {asset: asset.checked(directory) for asset in releases.GROUPS["settings"]}
    result = {
        "measure": "Exact identifier shares only. No OCT meaning, mapping, adoption or clinical claim.",
        "periods": "Scored start year Y. GP and emergency from Y-2 to Y, medicines from October Y-1 to October Y.",
        "sha256": {asset.filename: asset.sha256 for asset in files},
        "holdouts": {},
    }
    for year, previous, target, before, after in holdouts(files):
        result["holdouts"][str(year)] = {
            **compare(previous, target),
            "medicine_changes": after.changes(before),
            "stock_revisions": revisions(previous, target, before.final, after.provisional),
        }
    if gps_file is not None:
        index = gps.checked_index(gps_file.expanduser())
        result["gps"] = {
            "version": gps.VERSION, "sha256": gps.SHA256,
            "present_2025_26": target.score(set(index)),
            "active_2025_26": target.score({key for key, state in index.items() if state == "active"}),
        }
    return result
