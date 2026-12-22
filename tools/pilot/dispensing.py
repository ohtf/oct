# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Aggregate NHSBSA dispensing before checking possible virtual presentations."""

import csv
from collections import Counter, defaultdict
from pathlib import Path

from . import releases, sources, triage


def totals(path: Path) -> tuple[Counter, dict, int]:
    items = Counter()
    generic = defaultdict(set)
    chemical = set()
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        records = csv.DictReader(stream, strict=True)
        for row in records:
            code = row["BNF_PRESENTATION_CODE"]
            if (not code or row["YEAR_MONTH"] != "202610" or not row["ITEMS"].isascii()
                    or not row["ITEMS"].isdigit() or not row["BNF_CHEMICAL_SUBSTANCE_CODE"]):
                raise ValueError(f"bad PCA record at line {records.line_num}")
            items[code] += int(row["ITEMS"])
            generic[code].add(row["GENERIC_BNF_EQUIVALENT_CODE"])
            chemical.add(row["BNF_CHEMICAL_SUBSTANCE_CODE"])
    if not items.total():
        raise ValueError("no dispensing activity")
    return items, generic, len(chemical)


def virtual_products(path: Path) -> dict:
    links = defaultdict(set)
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream, strict=True):
            if (row["PRESENTATION_PACK_LEVEL"] == "Presentation" and
                    row["VMP_VMPP_AMP_AMPP"] == "VMP" and row["BNF_CODE"] and row["SNOMED_CODE"]):
                links[row["BNF_CODE"]].add((row["SNOMED_CODE"], row["VTM"], row["VTM_NAME"]))
    return links


def classify(keys: set[str], products: dict, ingredients: set[str]) -> str:
    if len(keys) != 1 or "" in keys:
        return "missing_or_conflicting_key"
    matches = products.get(next(iter(keys)), set())
    if not matches:
        return "no_virtual_product"
    if len(matches) != 1:
        return "multiple_virtual_products"
    _, vtm, name = next(iter(matches))
    if not vtm or not name:
        return "one_product_no_moiety"
    if triage.spelling(name) in ingredients:
        return "one_product_moiety_spelling_in_rxnorm"
    return "one_product_other_moiety"


def breakdown(items: Counter, keys: dict, products: dict, ingredients: set[str]) -> dict:
    """Use each original presentation exactly once, even on ambiguous joins."""
    codes = Counter()
    weights = Counter()
    for code, count in items.items():
        group = classify(keys[code], products, ingredients)
        codes[group] += 1
        weights[group] += count
    return {
        group: {
            "presentations": codes[group],
            "items": weights[group],
            "percent": 100 * weights[group] / items.total(),
        }
        for group in sorted(codes)
    }


def analyse(directory: Path) -> dict:
    items, generic, chemical = totals(releases.PCA.checked(directory))
    products = virtual_products(releases.PRESCRIBING_MAP.checked(directory))
    ingredients = {
        triage.spelling(row.description)
        for row in sources.rxnorm(releases.RXNORM.checked(directory))
        if row.kind in {"IN", "MIN", "PIN"}
    }
    return {
        "measure": "October 2026 PCA dispensing items; catalogue links and wording only",
        "presentations": len(items),
        "chemical_codes": chemical,
        "items": items.total(),
        "direct": breakdown(items, {c: {c} for c in items}, products, ingredients),
        "generic_equivalent": breakdown(items, generic, products, ingredients),
    }
