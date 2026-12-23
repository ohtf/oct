# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""How sensitive is the GP spelling comparison to collisions and changes of wording?

Keep comparison keys in memory only. Return aggregates with no identifiers,
descriptions, ranks, suggested matches or information for clinical authoring.
"""

from collections import Counter, defaultdict
from pathlib import Path

from . import releases, sources, triage, usage


def first_letter(text: str) -> str:
    """Fold only the first character. Do not change the rest of the string, including any unit."""
    return text[:1].casefold() + text[1:]


def eligible_spellings(candidates: list[sources.Candidate], rules: dict[str, set[str]]) -> dict[str, set[str]]:
    """Apply a source screen after measuring ambiguity in the complete candidate population."""
    names = {row.key: triage.spelling(row.description) for row in candidates}
    if len(names) != len(candidates) or any(not keys <= names.keys() for keys in rules.values()):
        raise ValueError("source screen requires unique candidates and known keys")
    return {rule: {names[k] for k in keys} for rule, keys in rules.items()}


def collisions(rows: list[usage.Addition], keys: dict[str, str]) -> dict:
    counts = Counter(keys[r.identifier] for r in rows)
    return {
        "distinct_spellings": len(counts),
        "spellings_with_multiple_identifiers": sum(n > 1 for n in counts.values()),
        "affected": usage.Volume.from_rows(rows).subset(r for r in rows if counts[keys[r.identifier]] > 1),
    }


def screen(rows: list[usage.Addition], full: dict[str, str], body: dict[str, str],
           originals: set[str], spellings: Counter, k: int) -> dict | None:
    """Evaluate uniqueness in the entire chosen population, before taking any subgroup or top set."""
    if not rows:
        return None
    keys = {r.identifier: triage.spelling(body[r.identifier]) for r in rows}
    frequency = Counter(keys.values())
    unique = {key for key, n in frequency.items() if n == 1 and spellings[key] == 1}
    initial = {first_letter(s) for s in originals}
    folded = {s.casefold() for s in originals}
    exact = {r.identifier for r in rows if body[r.identifier] in originals}
    first = {r.identifier for r in rows if first_letter(body[r.identifier]) in initial}
    case = {r.identifier for r in rows if body[r.identifier].casefold() in folded}
    results = {}
    for name, scope in usage.scopes(rows, k).items():
        total = usage.Volume.from_rows(scope)
        results[name] = {
            "identifiers": len(scope), "estimated_additions": total.estimate,
            "verbatim_after_suffix_removal": total.subset(r for r in scope if r.identifier in exact),
            "fold_first_character_only": total.subset(r for r in scope if r.identifier in first),
            "fold_case_only": total.subset(r for r in scope if r.identifier in case),
            "normalised": total.subset(r for r in scope if spellings[keys[r.identifier]]),
            "unique_both": total.subset(r for r in scope if keys[r.identifier] in unique),
            "unique_both_and_verbatim": total.subset(
                r for r in scope if r.identifier in exact and keys[r.identifier] in unique),
        }
    return {
        "full": collisions(rows, full),
        "full_normalised": collisions(rows, {r.identifier: triage.spelling(full[r.identifier]) for r in rows}),
        "suffix_removed": collisions(rows, body),
        "suffix_removed_normalised": collisions(rows, keys),
        "matches": results,
    }


def changes(rows: list[usage.Addition], before: dict[str, tuple[str, str]], full: dict[str, str],
            body: dict[str, str]) -> dict:
    """Partition later additions by the first test that agrees on the same identifier."""
    groups = defaultdict(list)
    for row in rows:
        key = row.identifier
        if key not in before:
            category = "absent_earlier"
        elif full[key] == before[key][0]:
            category = "same_exact"
        elif triage.spelling(full[key]) == triage.spelling(before[key][0]):
            category = "same_after_normalisation"
        elif triage.spelling(body[key]) == triage.spelling(before[key][1]):
            category = "same_after_suffix_removal_and_normalisation"
        else:
            category = "changed"
        groups[category].append(row)
    total = usage.Volume.from_rows(rows)
    return {key: total.subset(groups[key]) for key in (
        "same_exact", "same_after_normalisation", "same_after_suffix_removal_and_normalisation",
        "changed", "absent_earlier",
    )}


def compare(previous: Path, target: Path, candidates: list[sources.Candidate], k: int = 20_000) -> dict:
    if k < 1 or not candidates:
        raise ValueError("expected candidates and a positive rank cut")
    original = {c.description for c in candidates}
    normal = Counter(triage.spelling(c.description) for c in candidates)
    before = {r.identifier: (raw, text) for r, raw, text in usage.records(previous)}
    full, body, rows = {}, {}, []
    for row, raw, text in usage.records(target):
        full[row.identifier], body[row.identifier] = raw, text
        rows.append(row)
    rows.sort(key=lambda r: (-r.estimate, r.identifier))
    if k > len(rows):
        raise ValueError("rank cut exceeds the comparison file")
    revisions = {"all": changes(rows, before, full, body), f"top_{k}": changes(rows[:k], before, full, body)}
    del before
    return {
        "scope": "Aggregate wording only. No clinical equivalence, coverage or change of meaning inferred.",
        "same_identifier_since_previous": revisions,
        "all": screen(rows, full, body, original, normal, k),
        "active_at_end_only": screen([r for r in rows if r.active_at_end], full, body, original, normal, k),
    }


def analyse(directory: Path, candidates: list[sources.Candidate]) -> dict:
    previous, target = releases.GP_2024, releases.GP_2025
    return {
        "sha256": {asset.filename: asset.sha256 for asset in (previous, target)},
        **compare(previous.checked(directory), target.checked(directory), candidates),
    }
