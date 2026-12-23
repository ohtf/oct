# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Test product identifier transfer between community dispensing and trust stock records.

Keep item counts, organisation-product pairs and their denominators separate.
Never emit product or organisation keys, descriptions, selections or maps.
"""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from statistics import median

from . import dispensing, releases, usage

HEADER = (
    "YEAR_MONTH ODS_CODE VMP_SNOMED_CODE VMP_PRODUCT_NAME VMP_UDFS_UNIT_OF_MEASURE_IDENTIFIER "
    "VMP_UDFS_UNIT_OF_MEASURE_NAME TOTAL_QUANTITY_IN_VMP_UDFS_UNIT_OF_MEASURE "
    "VMP_UNIT_DOSE_UNIT_OF_MEASURE_NAME TOTAL_QUANTITY_IN_VMP_UNIT_DOSE_UNIT_OF_MEASURE INDICATIVE_COST"
).split()
# QUANITY is the published spelling before the June 2026 change of schema.
EARLIER_HEADER = (
    "YEAR_MONTH ODS_CODE VMP_SNOMED_CODE VMP_PRODUCT_NAME UNIT_OF_MEASURE_IDENTIFIER "
    "UNIT_OF_MEASURE_NAME TOTAL_QUANITY_IN_VMP_UNIT INDICATIVE_COST"
).split()
CUTS = (100, 500, 1000, 2000, 5000, 10000, 20000)


@dataclass
class Stock:
    organisations: dict[str, set[str]]
    pairs: Counter
    positive: Counter
    zero_pairs: int = 0

    def summary(self) -> dict:
        return {
            "organisations": len(self.organisations),
            "products": len(self.pairs),
            "pairs": self.pairs.total(),
            "negative_pairs": self.pairs.total() - self.positive.total() - self.zero_pairs,
            "zero_pairs": self.zero_pairs,
        }

    def score(self, selected: set[str]) -> dict:
        # Some ODS codes report just one product. Keep all rows in the national totals.
        shares = [100 * len(products & selected) / len(products)
                  for products in self.organisations.values() if len(products) >= 1000]
        return {
            "scmd": subset(self.pairs, selected),
            "positive_scmd": subset(self.positive, selected),
            "organisations_with_1000_or_more": len(shares),
            "median_organisation_percent": median(shares) if shares else None,
            "lowest_organisation_percent": min(shares, default=None),
        }


def read_stock(path: Path, month: str) -> Stock:
    by_org = defaultdict(set)
    pairs = Counter()
    positive = Counter()
    zero_pairs = 0
    earlier = month in {f"{year}10" for year in releases.OCTOBERS}
    for row in dispensing.records(path, EARLIER_HEADER if earlier else HEADER):
        org, code = row["ODS_CODE"], row["VMP_SNOMED_CODE"]
        if (row["YEAR_MONTH"] != month or not re.fullmatch(r"[A-Z0-9]{3}(?:[A-Z0-9]{2})?", org)
                or not dispensing.product_key(code, month) or code in by_org[org]):
            raise ValueError("unexpected SCMD month, identifier or repeated organisation-product pair")
        # Different units cannot be summed. Use the two signs as a consistency check only.
        quantities = ([row["TOTAL_QUANITY_IN_VMP_UNIT"]] if earlier else
                      [row["TOTAL_QUANTITY_IN_VMP_UDFS_UNIT_OF_MEASURE"],
                       row["TOTAL_QUANTITY_IN_VMP_UNIT_DOSE_UNIT_OF_MEASURE"]])
        # The CSV writes whole quantities with a trailing decimal point.
        if any(not re.fullmatch(r"-?[0-9]+(?:\.[0-9]*)?", x) for x in quantities):
            raise ValueError("invalid SCMD quantity")
        signs = {Decimal(x).compare(0) for x in quantities}
        if len(signs) != 1:
            raise ValueError("SCMD quantity signs disagree")
        if 0 in signs and not earlier:
            raise ValueError("unexpected zero SCMD quantity")
        by_org[org].add(code)
        pairs[code] += 1
        if 1 in signs:
            positive[code] += 1
        elif 0 in signs:
            zero_pairs += 1
    if not positive:
        raise ValueError("no positive SCMD records")
    return Stock(dict(by_org), pairs, positive, zero_pairs)


@dataclass
class Month:
    stock: Stock
    community: dict[str, Counter]
    items: Counter
    unmatched_stock: Counter

    def summary(self) -> dict:
        return {
            "pca_items": self.items.total(),
            "pca_breakdown": dict(sorted(self.items.items())),
            "community": {
                view: {"products": len(counts), "items": counts.total(),
                       "shared_with_scmd": len(counts.keys() & self.stock.pairs.keys())}
                for view, counts in self.community.items()
            },
            "scmd": {
                **self.stock.summary(),
                "products_missing_from_map": len(self.unmatched_stock),
                "pairs_missing_from_map": self.unmatched_stock.total(),
            },
        }


def read_month(month: str, pca: Path, mapping: Path, scmd: Path) -> Month:
    stock = read_stock(scmd, month)
    products = {}
    links = defaultdict(set)
    for row in dispensing.mapping_records(mapping):
        code, kind, bnf = row["SNOMED_CODE"], row["VMP_VMPP_AMP_AMPP"], row["BNF_CODE"]
        products[code] = kind, bnf
        if kind == "VMP" and bnf:
            links[bnf].add(code)
    unmatched = Counter()
    for code, pairs in stock.pairs.items():
        if code not in products:
            unmatched[code] = pairs
        elif products[code][0] != "VMP":
            raise ValueError("SCMD identifier has a conflicting product level")

    # A BNF presentation can have several suppliers, products and even generic keys.
    grouped = Counter()
    generic = defaultdict(set)
    for row in dispensing.pca_records(pca, month):
        bnf = row["BNF_PRESENTATION_CODE"]
        grouped[bnf, row["SNOMED_CODE"]] += int(row["ITEMS"])
        generic[bnf].add(row["GENERIC_BNF_EQUIVALENT_CODE"])
    items, reported, virtual, proxies = Counter(), Counter(), Counter(), Counter()
    for (bnf, code), count in grouped.items():
        if code in {"", "-1"}:
            items["blank" if not code else "sentinel"] += count
            continue
        reported[code] += count
        if code not in products:
            items["unmapped"] += count
            continue
        kind, expected = products[code]
        if kind not in {"VMP", "AMP"}:
            raise ValueError("PCA presentation has a pack identifier")
        if kind == "VMP":
            virtual[code] += count
            items["vmp"] += count
        elif bnf != expected:
            items["amp_inconsistent_bnf"] += count
        elif len(generic[bnf]) != 1:
            items["amp_conflicting_keys"] += count
        else:
            matches = links.get(next(iter(generic[bnf])), set())
            if len(matches) == 1:
                proxies[next(iter(matches))] += count
                items["amp_one_link"] += count
            else:
                items["amp_multiple_links" if matches else "amp_no_link"] += count
    if not virtual or items.total() != grouped.total():
        raise ValueError("missing or inconsistent PCA evidence")
    community = {"reported": reported, "virtual": virtual, "with_generic": virtual + proxies}
    return Month(stock, community, items, unmatched)


def subset(counts: Counter, selected: set[str]) -> dict:
    shared = counts.keys() & selected
    matched = sum(counts[key] for key in shared)
    return {"products": len(shared), "matched": matched, "total": counts.total(),
            "percent": 100 * matched / counts.total()}


def compare(previous: Month, target: Month, cuts: tuple[int, ...] = CUTS) -> dict:
    if not cuts or min(cuts) <= 0:
        raise ValueError("expected positive product budgets")
    results = {}
    for view, community in previous.community.items():
        stock = previous.stock.pairs
        groups = {"community": community, "stock": stock}
        orders = {name: sorted(counts, key=lambda key: (-counts[key], key)) for name, counts in groups.items()}
        union = community.keys() | stock.keys()
        orders["balanced"] = usage.balanced_order(groups, min(max(cuts), len(union)))

        def score(selected: set[str]) -> dict:
            pca = subset(target.community[view], selected)
            return {
                "places": len(selected),
                "absent_from_earlier_community": len(selected - community.keys()),
                "pca": {**pca, "percent_of_all_items": 100 * pca["matched"] / target.items.total()},
                **target.stock.score(selected),
            }

        results[view] = {
            "all_earlier_community": score(set(community)),
            "all_earlier_stock": score(set(stock)),
            "all_earlier_both": score(union),
            "cuts": {str(k): {name: score(set(order[:k])) for name, order in orders.items()} for k in cuts},
        }
    return results


def analyse(directory: Path) -> dict:
    previous = read_month("202606", releases.PCA_JUNE.checked(directory),
                          releases.PRESCRIBING_MAP_JUNE.checked(directory), releases.SCMD_JUNE.checked(directory))
    target = read_month("202610", releases.PCA.checked(directory),
                        releases.PRESCRIBING_MAP.checked(directory), releases.SCMD_OCTOBER.checked(directory))
    return {
        "measure": "England: community items and provisional trust stock pairs; no prescribing equivalence",
        "baseline_202606": previous.summary(),
        "target_202610": target.summary(),
        "organisation_codes_in_both": len(previous.stock.organisations.keys() & target.stock.organisations.keys()),
        "transfer": compare(previous, target),
    }
