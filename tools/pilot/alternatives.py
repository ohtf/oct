# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1/R9: measure extra spelling matches and ambiguity without exporting words or identifiers."""

import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Protocol

from . import alternative_sources, emergency, emergency_wording, laboratories, releases, sources, triage, usage, wording
from .alternative_sources import Names, Rows

CUT = 20_000


def case_sensitive(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def collisions(rows: Rows, normalise: Callable[[str], str]) -> dict:
    """Separate repetition on one identifier from the same spelling on different identifiers."""
    preferred = Counter()
    owners = defaultdict(set)
    local = set()
    repeats = 0
    for code, descriptions in rows.items():
        preferred[normalise(descriptions[0])] += 1
        for text in descriptions:
            ids = owners[normalise(text)]
            if code in ids:
                local.add(code)
                repeats += 1
            ids.add(code)
    shared = {word for word, ids in owners.items() if len(ids) > 1}
    affected = {code for word in shared for code in owners[word]}
    return {
        "preferred_spellings": len(preferred),
        "preferred_shared": sum(n > 1 for n in preferred.values()),
        "expanded_spellings": len(owners),
        "expanded_shared": len(shared),
        "shared_with_one_preferred": sum(preferred[word] == 1 for word in shared),
        "shared_only_by_alternatives": sum(preferred[word] == 0 for word in shared),
        "most_identifiers_per_spelling": max(map(len, owners.values())),
        "identifiers_sharing_spelling": len(affected),
        "repeated_lines_after_first": repeats,
        "identifiers_with_repeated_lines": len(local),
        "identifiers_with_either_problem": len(local | affected),
    }


def profile(rows: Rows) -> dict:
    try:
        from oct_terminology import description_key
    except ImportError as exc:
        raise ValueError("install this checkout's Python bindings first (tools/README.md)") from exc
    return {name: collisions(rows, rule) for name, rule in (
        ("verbatim", str), ("case_sensitive", case_sensitive),
        ("profile_1", description_key), ("comparison", triage.spelling),
    )}


def pooled(groups: dict[str, Names], prefixes: list[str]) -> Rows:
    return {f"{prefix}:{code}": lines for prefix in prefixes for code, lines in groups[prefix].rows.items()}


class Index:
    """A repeated occurrence on the same source identifier is still one possible referent."""

    def __init__(self, rows: Rows):
        self.preferred = Counter()
        self.expanded = Counter()
        self.by_source = defaultdict(set)
        self.raw = set()
        self.first = set()
        for code, lines in rows.items():
            self.preferred[triage.spelling(lines[0])] += 1
            words = {triage.spelling(text) for text in lines}
            self.expanded.update(words)
            self.by_source[code.partition(":")[0]].update(words)
            for text in lines:
                self.raw.add(text)
                self.first.add(wording.first_letter(text))

    @classmethod
    def selected(cls, groups: dict[str, Names], prefixes: list[str]) -> "Index":
        index = cls(pooled(groups, prefixes))
        for prefix in prefixes:
            source = groups[prefix]
            pairs = source.pairs()
            for name, selected in source.screens.items():
                if not selected <= pairs:
                    raise ValueError("evidence outside selected alternatives")
                index.by_source[f"{prefix}_{name}"] = {triage.spelling(text) for _, text in selected}
        return index

    def matches(self, body: dict[str, str], counts: dict[str, int]) -> dict[str, set[str]]:
        """Apply the same full comparator frequencies to both source selections."""
        keys = {code: triage.spelling(text) for code, text in body.items()}
        before = {code for code, word in keys.items() if word in self.preferred}
        after = {code for code, word in keys.items() if word in self.expanded}
        gained = after - before
        old_unique = {code for code in before if counts[keys[code]] == self.preferred[keys[code]] == 1}
        unique = {code for code in after if counts[keys[code]] == self.expanded[keys[code]] == 1}
        results = {
            "preferred": before, "expanded": after, "additional": gained,
            "additional_verbatim": {code for code in gained if body[code] in self.raw},
            "additional_first_character": {code for code in gained if wording.first_letter(body[code]) in self.first},
            "preferred_unique_both": old_unique, "expanded_unique_both": unique,
            "gained_unique": unique - old_unique, "lost_unique": old_unique - unique,
        }
        for name, words in sorted(self.by_source.items()):
            results[f"additional_from_{name}"] = {code for code in gained if keys[code] in words}
        return results


class Matcher(Protocol):
    def matches(self, body: dict[str, str], counts: dict[str, int]) -> dict[str, set[str]]: ...


def gp(previous: Path, target: Path, indices: Mapping[str, Matcher], cut: int = CUT) -> dict:
    earlier = {r.identifier for r in usage.read_usage(previous)[:cut]}
    rows, texts = [], {}
    for row, _, body in usage.records(target):
        rows.append(row)
        texts[row.identifier] = body
    rows.sort(key=lambda r: (-r.estimate, r.identifier))
    kept = [r for r in rows if r.identifier in earlier]
    if not kept or not 0 < cut <= len(rows) or len(earlier) != cut:
        raise ValueError("expected a complete rank cut with later observations")
    counts = Counter(triage.spelling(text) for text in texts.values())
    groups = usage.scopes(rows, cut)
    groups[f"previous_top_{cut}_seen_again"] = kept
    results = {}
    for name, index in indices.items():
        matches = index.matches(texts, counts)
        results[name] = {}
        for group, scope in groups.items():
            total = usage.Volume.from_rows(scope)
            results[name][group] = {
                "identifiers": len(scope), "estimated_additions": total.estimate,
                **{rule: total.subset(r for r in scope if r.identifier in ids) for rule, ids in matches.items()},
                "largest_ten_additional": total.subset([r for r in scope if r.identifier in matches["additional"]][:10]),
            }
    return results


def acute(fields: dict[str, emergency.Field], displays: emergency_wording.Displays,
          indices: Mapping[str, Matcher]) -> dict:
    bodies, observed, _ = emergency_wording.population(fields, displays)
    counts = {word: len(ids) for word, ids in observed.items()}
    return {source: {name: {
        "identifiers": len(field.counts), "coded": field.coded,
        "missing_display": field.subset(field.counts.keys() - bodies[name].keys()),
        **{rule: field.subset(ids) for rule, ids in index.matches(bodies[name], counts).items()},
    } for name, field in fields.items()} for source, index in indices.items()}


def analyse(directory: Path) -> dict:
    paths = {asset: asset.checked(directory) for asset in releases.ALTERNATIVE_SOURCES}
    groups, other, evidence = alternative_sources.read(directory, paths)
    six = list(sources.ALL_SOURCES)
    nine = six + list(releases.MEASUREMENT_SERIES)
    selections = {"six": six, "nine": nine, "CMO": ["CMO"]}
    reports = {source: {**names.counts(), **profile(names.rows)} for source, names in groups.items()}
    languages = {lang: {**names.counts(), **profile(names.rows)} for lang, names in other.items()}
    combined = {k: profile(pooled(groups, v)) for k, v in selections.items() if k != "CMO"}
    indices = {name: Index.selected(groups, prefixes) for name, prefixes in selections.items()}
    # No comparator contributes to source selection, rights screening or ambiguity counts.
    for asset in releases.GROUPS["alternatives"]:
        if asset not in paths:
            paths[asset] = asset.checked(directory)
    labs = {item.key for phase, asset in releases.LABORATORIES.items()
            for item in laboratories.read_section(phase, paths[asset].read_bytes())}
    fields, displays = emergency_wording.read(paths[releases.ECDS_2025], range(2025, 2026))
    return {
        "scope": "Retrospective aggregate spelling only. No clinical, translation, authorship or rights assessment.",
        "periods": "2026 sources. GP years start August 2024 and 2025. A&E starts April 2025.",
        "sha256": {a.filename: a.sha256 for a in paths},
        "sources": reports, "ncit_annotations": evidence, "other_orpha_languages": languages,
        "pooled_english": combined,
        "scottish_list": {"spellings": len(labs), **{name: {
            "preferred": len(labs & index.preferred.keys()), "expanded": len(labs & index.expanded.keys()),
        } for name, index in indices.items()}},
        "gp": gp(paths[releases.GP_2024], paths[releases.GP_2025], indices),
        "emergency": acute(fields[2025], displays[2025], indices),
    }
