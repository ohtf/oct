# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Check whether identifiers reported at other A&E providers transfer two years later.

Keep each field separate. Return aggregates only, never a local result, key or selection.
"""

from collections import Counter
from itertools import islice
from pathlib import Path

from . import emergency, providers, releases, usage

PLACES = 20_000


def fill(earlier: set[str], ranked: list[str], places: int) -> set[str]:
    """Reserve places for the earlier field, then follow GP frequency, skipping overlaps."""
    if not 0 < places <= len(ranked) or len(earlier) > places:
        raise ValueError("budget must fit the earlier field and GP ranking")
    remaining = (key for key in ranked if key not in earlier)
    chosen = earlier.union(islice(remaining, places - len(earlier)))
    if len(chosen) != places:
        raise ValueError("expected distinct GP identifiers")
    return chosen


def compare(name: str, previous: providers.Providers, target: providers.Providers,
            baseline: emergency.Field, later: emergency.Field, gp: list[str], places: int = PLACES) -> dict:
    """Remove a provider's contribution to membership, keeping keys also observed elsewhere."""
    prior = {org: {key for key in fields.get(name, {}) if key.isdigit()}
             for org, fields in previous.items() if org != "Unknown"}
    frequency = Counter(key for keys in prior.values() for key in keys)
    earlier = set(baseline.counts)
    combined = fill(earlier, gp, places)
    gp_top = set(gp[:places])
    sizes, others, padded, own, other_matched = [], [], [], [], []
    for org, counts, _ in providers.eligible(target, name):
        local = prior.get(org, set())
        elsewhere = {k for k, n in frequency.items() if n > int(k in local)}
        sizes.append(len(elsewhere))
        result = providers.split(counts, elsewhere)
        others.append(result)
        padded.append(providers.split(counts, fill(elsewhere, gp, places)))
        # Compare like with like: a missing history is not a local selection of zero keys.
        if local:
            own.append(providers.split(counts, local))
            other_matched.append(result)
    return {
        "national": {
            "earlier_identifiers": len(earlier), "earlier_known_provider_identifiers": len(frequency),
            "earlier_single_provider_identifiers": sum(n == 1 for n in frequency.values()),
            "absent_later": len(earlier - later.counts.keys()),
            "later": later.profile(), "absent_earlier": later.subset(later.counts.keys() - earlier),
            "earlier_field": later.subset(earlier), "gp": later.subset(gp_top),
            "earlier_field_then_gp": later.subset(combined), "places_changed_from_gp": len(combined - gp_top),
        },
        "other_provider_identifiers_min": min(sizes, default=None),
        "other_provider_identifiers_max": max(sizes, default=None),
        "other_providers": providers.local(others),
        "other_providers_then_gp": providers.local(padded),
        "with_own_field_history": {
            "own": providers.local(own), "other_providers": providers.local(other_matched),
        },
    }


def analyse(directory: Path) -> dict:
    files = {a: a.checked(directory) for a in releases.GROUPS["provider-transfer"]}
    years = emergency.years(files[releases.ECDS_2023], files[releases.ECDS_2025])
    result = {
        "measure": "Exact matches only. The provider hold-out applies to A&E, not national GP data.",
        "periods": "Scored start year Y. Each field separately and GP frequency from Y-2.",
        "places_with_gp": PLACES, "minimum_coded_field_count_lower_bound": providers.MINIMUM,
        "sha256": {asset.filename: asset.sha256 for asset in files},
        "holdouts": {},
    }
    for y in (2024, 2025):
        before = y - 2
        gp = [r.identifier for r in usage.read_usage(files[releases.GP_SERIES[before - 2019]])[:PLACES]]
        previous = providers.read(files[releases.PROVIDERS[before]], before, years[before])
        target = providers.read(files[releases.PROVIDERS[y]], y, years[y])
        result["holdouts"][str(y)] = {
            "baseline": before,
            "later_provider_codes": len(target.keys() - {"Unknown"}),
            "later_codes_absent_earlier": len(target.keys() - previous.keys() - {"Unknown"}),
            "fields": {name: compare(name, previous, target, years[before][name], years[y][name], gp)
                       for name in emergency.FIELDS},
        }
    return result
