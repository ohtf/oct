# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1: estimate additional spelling matches, including losses of unique matches. Aggregates only."""

from collections import Counter
from pathlib import Path

from . import alternative_sources, alternatives, emergency_wording, laboratories, mesh, releases, sources, triage, wording


def rows(edition: mesh.Edition, keys: set[str]) -> alternatives.Rows:
    if not keys or not keys <= edition.lines.keys() or keys != edition.anchored(keys):
        raise ValueError("expected MeSH lines with their own preferred terms")
    data = {f"MESH:{row.concept}": [row.text] for k, row in edition.lines.items() if k in keys and row.preferred}
    for k, row in edition.lines.items():
        if k in keys and not row.preferred:
            data[f"MESH:{row.concept}"].append(row.text)
    return data


def frequencies(data: alternatives.Rows) -> Counter:
    return Counter(word for lines in data.values() for word in {triage.spelling(text) for text in lines})


class Comparison:
    def __init__(self, baseline: alternatives.Rows, complete: Counter, screened: alternatives.Index,
                 subsets: dict[str, set[str]]):
        self.before = frequencies(baseline)
        self.all = self.before + complete
        self.screened = screened
        self.subsets = subsets

    def matches(self, body: dict[str, str], counts: dict[str, int]) -> dict[str, set[str]]:
        keys = {code: triage.spelling(text) for code, text in body.items()}
        base = {code for code, key in keys.items() if key in self.before}
        gained = {code for code, key in keys.items() if key in self.screened.expanded} - base
        prior = {code for code in base if counts[keys[code]] == self.before[keys[code]] == 1}
        # Test ambiguity against all topical concepts, before restricting the evidence.
        unique = {code for code in base | gained if counts[keys[code]] == self.all[keys[code]] == 1}
        results = {
            "baseline": base, "expanded": base | gained, "additional": gained,
            "baseline_unique_both": prior, "expanded_unique_both": unique,
            "lost_unique": prior - unique, "gained_unique": unique - prior,
            "lost_only_to_excluded": {k for k in prior - unique if keys[k] not in self.screened.expanded},
            "additional_verbatim": {k for k in gained if body[k] in self.screened.raw},
            "additional_first_character": {k for k in gained if wording.first_letter(body[k]) in self.screened.first},
            "additional_preferred": {k for k in gained if keys[k] in self.screened.preferred},
        }
        for rule, words in self.subsets.items():
            ids = {k for k in gained if keys[k] in words}
            results["additional_" + rule] = ids
            results["additional_" + rule + "_unique"] = ids & unique
        return results


def compare(edition: mesh.Edition, screens: dict[str, set[str]], groups: dict) -> tuple[dict, dict]:
    full = rows(edition, set(edition.lines))
    current = rows(edition, screens["screened"])
    selected = alternatives.Index(current)
    subsets = {"heading": {triage.spelling(row.text) for k, row in edition.lines.items()
                           if k in screens["screened"] and row.main and row.preferred}}
    for rule in ("stable_wording", "stable_fields", "category_e"):
        keys = screens[rule]
        if not keys <= screens["screened"] or edition.anchored(keys) != keys:
            raise ValueError("MeSH screen outside current selection")
        subsets[rule] = {triage.spelling(edition.lines[k].text) for k in keys}
    frequencies_all = frequencies(full)
    six = list(sources.ALL_SOURCES)
    nine = six + list(releases.MEASUREMENT_SERIES)
    profiles = {"all_topical": alternatives.profile(full)}
    indices = {}
    for name, prefixes in (("alone", []), ("six", six), ("nine", nine)):
        base = alternatives.pooled(groups, prefixes)
        indices[name] = Comparison(base, frequencies_all, selected, subsets)
        profiles[name] = alternatives.profile(base | current)
    return indices, profiles


def analyse(directory: Path) -> dict:
    paths = {a: a.checked(directory) for a in (*releases.MESH.values(), *releases.ALTERNATIVE_SOURCES)}
    edition, screens, history = mesh.history(paths)
    groups, _, _ = alternative_sources.read(directory, paths)
    comparisons, ambiguity = compare(edition, screens, groups)
    # No comparator records can affect the MeSH or baseline selections.
    for asset in releases.GROUPS["mesh"]:
        if asset not in paths:
            paths[asset] = asset.checked(directory)
    labs = {item.key for phase, asset in releases.LABORATORIES.items()
            for item in laboratories.read_section(phase, paths[asset].read_bytes())}
    fields, displays = emergency_wording.read(paths[releases.ECDS_2025], range(2025, 2026))
    return {
        "scope": "Retrospective spelling only. No clinical equivalence, authorship, permission or adoption inferred.",
        "mesh": "Courtesy of the U.S. National Library of Medicine. English descriptor XML, 2019-2027. "
                "Fixed editions, potentially superseded. No endorsement implied.",
        "periods": "2027 MeSH against expanded 2026 baselines. GP starts August 2024 and 2025. A&E starts April 2025.",
        "sha256": {a.filename: a.sha256 for a in paths},
        "history": history, "ambiguity": ambiguity,
        "scottish_list": {"spellings": len(labs), **{name: {
            "baseline": len(labs & index.before.keys()),
            "expanded": len(labs & (index.before.keys() | index.screened.expanded.keys())),
            "additional_stable_fields": len((labs - index.before.keys()) & index.subsets["stable_fields"]),
        } for name, index in comparisons.items()}},
        "gp": alternatives.gp(paths[releases.GP_2024], paths[releases.GP_2025], comparisons),
        "emergency": alternatives.acute(fields[2025], displays[2025], comparisons),
    }
