# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Aggregate NHSBSA dispensing before checking possible virtual presentations."""

import csv
import re
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path

from . import gps, releases, sources, triage

PCA_HEADER = (
    "YEAR_MONTH REGION_NAME REGION_CODE ICB_NAME ICB_CODE DISPENSER_ACCOUNT_TYPE "
    "BNF_PRESENTATION_CODE BNF_PRESENTATION_NAME SNOMED_CODE SUPPLIER_NAME UNIT_OF_MEASURE "
    "GENERIC_BNF_EQUIVALENT_CODE GENERIC_BNF_EQUIVALENT_NAME BNF_CHEMICAL_SUBSTANCE_CODE "
    "BNF_CHEMICAL_SUBSTANCE BNF_PARAGRAPH_CODE BNF_PARAGRAPH BNF_SECTION_CODE BNF_SECTION "
    "BNF_CHAPTER_CODE BNF_CHAPTER PREP_CLASS PRESCRIBED_PREP_CLASS ITEMS TOTAL_QUANTITY NIC "
    "PHARMACY_ADVANCED_SERVICE"
).split()
PCA_2022_23_HEADER = PCA_HEADER[:-1]
PCA_2021_HEADER = PCA_HEADER[:3] + ["STP_NAME", "STP_CODE"] + PCA_HEADER[5:-1]
MAP_HEADER = (
    "PRESENTATION_PACK_LEVEL VMP_VMPP_AMP_AMPP BNF_CODE BNF_NAME SNOMED_CODE DMD_PRODUCT_DESC "
    "STRENGTH UNIT_OF_MEASURE DMD_PRODUCT_PACK_DESC PACK SUB_PACK VTM VTM_NAME"
).split()
BNF = re.compile(r"[A-Z0-9]{11}(?:[A-Z0-9]{4})?")


def records(path: Path, header: list[str]) -> Iterator[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        if next(rows, None) != header:
            raise ValueError(f"{path.name}: unexpected NHSBSA header")
        for row in rows:
            if len(row) != len(header):
                raise ValueError(f"{path.name}: malformed row at line {rows.line_num}")
            yield dict(zip(header, row))


def product_key(identifier: str, month: str) -> bool:
    # The older files predate migration of core VMP identifiers to the UK extension.
    return gps.partition(identifier) == "10" or month in {"202110", "202210"}


def pca_records(path: Path, month: str) -> Iterator[dict[str, str]]:
    header = {"202110": PCA_2021_HEADER, "202210": PCA_2022_23_HEADER, "202310": PCA_2022_23_HEADER}
    for row in records(path, header.get(month, PCA_HEADER)):
        product = row["SNOMED_CODE"]
        if (row["YEAR_MONTH"] != month or not BNF.fullmatch(row["BNF_PRESENTATION_CODE"])
                or not BNF.fullmatch(row["GENERIC_BNF_EQUIVALENT_CODE"])
                or not re.fullmatch(r"[1-9][0-9]*", row["ITEMS"]) or not row["BNF_CHEMICAL_SUBSTANCE_CODE"]
                or (product not in {"", "-1"} and not product_key(product, month))):
            raise ValueError("unexpected PCA month, identifier or item count")
        yield row


def mapping_records(path: Path) -> Iterator[dict[str, str]]:
    levels = {"VMP": "Presentation", "AMP": "Presentation", "VMPP": "Pack", "AMPP": "Pack"}
    seen = set()
    for row in records(path, MAP_HEADER):
        product = row["SNOMED_CODE"]
        if (product in seen or gps.partition(product) != "10"
                or levels.get(row["VMP_VMPP_AMP_AMPP"]) != row["PRESENTATION_PACK_LEVEL"]
                or (row["BNF_CODE"] and not BNF.fullmatch(row["BNF_CODE"]))):
            raise ValueError("unexpected NHSBSA mapping level or identifier")
        seen.add(product)
        yield row


def totals(path: Path) -> tuple[Counter, dict, int]:
    items = Counter()
    generic = defaultdict(set)
    chemical = set()
    for row in pca_records(path, "202610"):
        code = row["BNF_PRESENTATION_CODE"]
        items[code] += int(row["ITEMS"])
        generic[code].add(row["GENERIC_BNF_EQUIVALENT_CODE"])
        chemical.add(row["BNF_CHEMICAL_SUBSTANCE_CODE"])
    if not items.total():
        raise ValueError("no dispensing activity")
    return items, generic, len(chemical)


def virtual_products(path: Path) -> dict:
    links = defaultdict(set)
    for row in mapping_records(path):
        if row["VMP_VMPP_AMP_AMPP"] == "VMP" and row["BNF_CODE"]:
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
