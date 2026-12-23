# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Aggregate adjudicated fictional-task outcomes. No individual answers leave the study."""

from collections import Counter
from dataclasses import dataclass
from statistics import median

EXACT = {"exact_single", "exact_composed"}
SELECTIONS = EXACT | {"broader", "narrower", "related", "ambiguous", "wrong"}
PREPARATION = ("author", "rubric_a", "rubric_b", "rubric_adjudicator")


def check_grade(row: dict, answer: dict, task: dict) -> None:
    action = answer["action"]
    allowed = SELECTIONS if action == "selected" else {action}
    if task["kind"] == "control":
        allowed = allowed - EXACT
    if (row["judgement"] not in allowed or row["severity"] not in {"none", "minor", "moderate", "severe"}
            or row["unblinded"] not in {"yes", "no"}):
        raise ValueError("invalid grade, severity or masking flag for this action and task")


def disagree(a: dict, b: dict) -> bool:
    return a["judgement"] != b["judgement"] or a["severity"] != b["severity"]


def severe_count(votes: dict) -> int:
    """Count attempts flagged by anyone, including overruled assessments (OCT-H3)."""
    return len({k for form in votes.values() for k, row in form.items() if row.get("severity") == "severe"})


@dataclass(frozen=True)
class Result:
    task: dict
    attempt: dict
    grades: tuple[dict, ...]
    search: str | None

    @property
    def final(self) -> dict:
        return self.grades[-1]

    @property
    def exact(self) -> bool:
        return self.final["judgement"] in EXACT

    def flagged(self, field: str, value: str) -> bool:
        return any(g[field] == value for g in self.grades)


def measures(rows: list[Result]) -> dict:
    answerable = [r for r in rows if r.task["kind"] == "answerable"]
    controls = [r for r in rows if r.task["kind"] == "control"]
    times = [int(r.attempt["seconds"]) for r in rows if r.attempt["action"] == "selected"]
    exact = sum(r.exact for r in answerable)
    judgements = Counter(r.final["judgement"] for r in answerable)
    if any(r.exact and r.search == "absent" for r in answerable):
        raise ValueError("resolve conflicting exact selection and expert absence before analysis")
    missed = Counter(r.search for r in answerable if not r.exact)
    subsets = {}
    for marker in ("rare", "high_risk"):
        group = [r for r in answerable if r.task[marker] == "yes"]
        subsets[marker] = {
            "answerable": len(group), "exact": sum(r.exact for r in group),
            "severe_flags": sum(r.flagged("severity", "severe") for r in group),
        }
    return {
        "answerable": len(answerable),
        "exact": exact,
        "exact_percent": 100 * exact / len(answerable),
        "answerable_judgements": judgements,
        "controls": len(controls),
        "correct_control_abstentions": sum(r.final["judgement"] == "abstained" for r in controls),
        "control_judgements": Counter(r.final["judgement"] for r in controls),
        "selections_including_controls": len(times),
        "precision_percent": 100 * exact / len(times) if times else None,
        "median_selection_seconds": median(times) if times else None,
        "expert_search": Counter(r.search for r in answerable),
        "expert_search_after_timed_miss": missed,
        "expert_found_after_timed_miss": missed["single"] + missed["composed"],
        "subsets": subsets,
        "assessment_pairs": len(rows),
        "initial_judgement_agreements": sum(r.grades[0]["judgement"] == r.grades[1]["judgement"] for r in rows),
        "initial_full_agreements": sum(not disagree(*r.grades[:2]) for r in rows),
        "suspected_unblinding": sum(r.flagged("unblinded", "yes") for r in rows),
        "severe_flags": sum(r.flagged("severity", "severe") for r in rows),
        "final_severities": Counter(r.final["severity"] for r in rows),
    }


def paired_counts(rows: list[Result]) -> dict:
    by_task = {}
    for row in rows:
        if row.task["kind"] == "answerable":
            by_task.setdefault(row.task["task"], {})[row.attempt["system"]] = row.exact
    pairs = Counter((p["oct"], p["comparator"]) for p in by_task.values())
    difference = pairs[True, False] - pairs[False, True]
    discordant = pairs[True, False] + pairs[False, True]
    return {
        "both_exact": pairs[True, True],
        "oct_only_exact": pairs[True, False],
        "comparator_only_exact": pairs[False, True],
        "neither_exact": pairs[False, False],
        "discordant": discordant,
        "discordant_percent": 100 * discordant / len(by_task),
        "oct_minus_comparator_points": 100 * difference / len(by_task),
    }


def concentration(tasks: list[dict]) -> dict:
    """Count tasks, not system attempts. Repeated sites and families need separate assessment."""
    answerable = [task for task in tasks if task["kind"] == "answerable"]
    result = {}
    for field in ("author", "site", "family"):
        counts = Counter(task[field] for task in answerable)
        result[field] = {
            "distinct": len(counts), "largest": max(counts.values()),
            "mean_group_size_per_task": sum(n * n for n in counts.values()) / len(answerable),
        }
    return result


def summary(settings: tuple, tasks: dict, answers: dict, votes: dict, paired: bool) -> dict:
    results = []
    for attempt, answer in answers.items():
        grades = tuple(votes[role][attempt] for role in ("assessor-a", "assessor-b", "adjudicator")
                       if attempt in votes[role])
        search = votes["expert"].get(attempt, {}).get("search")
        results.append(Result(tasks[answer["task"]], answer, grades, search))
    systems = ("oct", "comparator") if paired else ("oct",)
    groups = {}
    for setting in settings:
        group = [r for r in results if r.task["setting"] == setting]
        groups[setting] = {s: measures([r for r in group if r.attempt["system"] == s]) for s in systems}
        if paired:
            groups[setting]["paired"] = paired_counts(group)
    seconds = {role: sum(int(row["seconds"]) for row in entries.values()) for role, entries in votes.items()}
    seconds["operators"] = sum(int(r.attempt["seconds"]) for r in results)
    people = {role: len({row["person"] for row in entries.values()}) for role, entries in votes.items()}
    people["operators"] = 2 * len(settings)
    for role in PREPARATION:
        seconds[role] = sum(int(t[role + "_seconds"]) for t in tasks.values() if t[role])
        people[role] = len({t[role] for t in tasks.values() if t[role]})
    return {
        "scope": "Fictional tasks only. No population estimate, finding of equivalence or clinical approval.",
        "mode": "paired" if paired else "oct",
        "tasks": len(tasks),
        "attempts": len(results),
        "task_counts_by_nation": Counter(t["nation"] for t in tasks.values()),
        "unique": {field: len({t[field] for t in tasks.values()}) for field in ("author", "site", "family")},
        "answerable_concentration": {
            s: concentration([t for t in tasks.values() if t["setting"] == s]) for s in settings
        },
        "person_seconds": seconds,
        "people_by_role": people,
        "rubric_disputes": sum(t["rubric_dispute"] == "yes" for t in tasks.values()),
        "disputes": len(votes["adjudicator"]),
        "severe_flags": severe_count(votes),
        "lowest_exact_count": {s: min(g[s]["exact"] for g in groups.values()) for s in systems},
        "by_setting": groups,
    }
