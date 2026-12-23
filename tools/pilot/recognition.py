# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R10 / NS008: count exact bare strings that could be mistaken for OCT identifiers."""

from collections import Counter
from pathlib import Path

from ..check_interchange import exposure
from ..namespace_benchmark import ALPHABET
from . import emergency, gps, releases, sources, usage

DRAWS = 20_000
SYMBOLS = frozenset(ALPHABET)


def model(strings: set[str], length: int, draws: int) -> dict:
    """Hold foreign keys fixed and sample OCT strings without replacement."""
    capacity = len(ALPHABET) ** length
    digits = sum(key.isdigit() for key in strings)
    return {
        "distinct": len(strings), "digits_only": digits,
        "uniform": exposure(draws, len(strings), capacity),
        "if_oct_required_a_letter": exposure(draws, len(strings) - digits, capacity - 10**length),
    }


def compare(pools: dict[str, set[str]], additions: list[usage.Addition], fields: dict[str, emergency.Field],
            index: dict[str, str] | None = None, *, draws: int = DRAWS) -> dict:
    """Keep one SNOMED CT namespace across GPS and both NHS publications."""
    if set(pools) != sources.ALL_SOURCES.keys() or not all(pools.values()):
        raise ValueError("expected all six candidate sources")
    gp = {r.identifier for r in additions}
    if not gp or len(gp) != len(additions) or set(fields) != set(emergency.FIELDS):
        raise ValueError("expected distinct GP identifiers and all five emergency fields")
    for key in gp:
        gps.partition(key)
    volume = usage.Volume.from_rows(additions)
    acute = set().union(*(row.counts for row in fields.values()))
    recorded = gp | acute
    systems = {**pools, "sct": recorded.union(index or {})}

    def profile(length: int) -> dict:
        bare = {system: {k for k in keys if len(k) == length} for system, keys in systems.items()}
        exact = {s: {k for k in keys if SYMBOLS.issuperset(k)} for s, keys in bare.items()}
        # A separate sensitivity for a defective client, never an accepted conversion.
        lower = {s: {k.lower() for k in keys if k.isascii() and SYMBOLS.issuperset(k.lower())}
                 for s, keys in bare.items()}
        local = exact["sct"]

        def combined(matches):
            frequencies = Counter(k for keys in matches.values() for k in keys)
            return {**model(set(frequencies), length, draws),
                    "in_multiple_namespaces": sum(v > 1 for v in frequencies.values())}

        return {
            "capacity": len(ALPHABET) ** length,
            "digits_only": exposure(draws, 10**length, len(ALPHABET) ** length),
            "by_namespace": {
                s: {"total": len(keys), "exact": len(exact[s]), "extra_after_ascii_lower": len(lower[s] - exact[s])}
                for s, keys in systems.items()
            },
            "gp": volume.subset(r for r in additions if r.identifier in local),
            "emergency": {name: field.subset(local) for name, field in fields.items()},
            "recorded": model(recorded & local, length, draws),
            "gps": None if index is None else {
                **model(index.keys() & local, length, draws),
                "active": sum(index.get(k) == "active" for k in local),
                "also_recorded": len(recorded.intersection(index, local)),
            },
            "exact": combined(exact),
            "after_ascii_lower": combined(lower),
        }

    return {
        "draws_per_length": draws,
        "estimated_gp_additions": volume.estimate,
        "coded_by_field": {name: field.coded for name, field in fields.items()},
        "lengths": {str(n): profile(n) for n in (6, 7)},
    }


def analyse(directory: Path, gps_path: Path | None = None) -> dict:
    pools = {s: set() for s in sources.ALL_SOURCES}
    for pool in sources.POOLS:
        for row in sources.harvest(directory, pool):
            pools[row.source].add(row.source_id)
    additions = usage.read_usage(releases.GP_2025.checked(directory))
    fields = emergency.read_annual(releases.ECDS_2025.checked(directory), range(2025, 2026))[2025]
    index = None if gps_path is None else gps.checked_index(gps_path.expanduser())
    return {
        "scope": "Unqualified string overlap only. No actual OCT assignments, human errors or equivalence inferred.",
        "sha256": {asset.filename: asset.sha256 for asset in releases.GROUPS["recognition"]},
        "gps_release": None if index is None else {"version": gps.VERSION, "sha256": gps.SHA256},
        **compare(pools, additions, fields, index),
    }
