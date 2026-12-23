# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""NS008: notice missing namespaces and releases in a mixed list. Synthetic references only."""

import random
import secrets
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from statistics import median

from ..namespace_benchmark import ALPHABET
from . import forms, releases
from .readback import LENGTHS, NAMES

VERSIONS = ("r1", "r2")
SHAPES = ("digits", "leading-zero", "exponent", "mixed")
SEED = ("seed", "prompts_sha256")
PROMPT = ("trial", "namespace", "release", "identifier")
ANSWER = ("trial", "decision", "selected_namespace", "selected_release", "decision_ms")
SCOPE = "Synthetic mixed references only. No lookup, assignment, clinical result or population estimate."


def payload(rng: random.Random, length: int, shape: str) -> str:
    digits = ALPHABET[:10]
    if shape == "leading-zero":
        return "0" + "".join(rng.choices(digits, k=length - 1))
    word = [rng.choice(digits[1:]), *rng.choices(digits, k=length - 1)]
    if shape == "exponent":
        word[rng.randrange(1, length - 1)] = "e"
    elif shape == "mixed":
        for i in rng.sample(range(length), rng.randrange(1, length)):
            word[i] = rng.choice(ALPHABET[10:].replace("e", ""))
    elif shape != "digits":
        raise ValueError("unknown synthetic identifier shape")
    return "".join(word)


def schedule(seed: str) -> list[tuple[str, dict]]:
    """Every payload works with every combination. An omitted field has no hidden correct value."""
    rng = random.Random(seed)
    cases = list(product(LENGTHS, SHAPES, (*NAMES, ""), (*VERSIONS, "")))
    tokens = rng.sample(range(1000, 10000), len(cases))
    seen = set()
    trials = []
    for length, shape, name, release in cases:
        for _ in range(1000):
            text = payload(rng, length, shape)
            if text not in seen:
                break
        else:
            raise ValueError("could not prepare distinct synthetic identifiers")
        seen.add(text)
        trials.append((shape, {
            "trial": f"t{tokens.pop()}", "namespace": name, "release": release, "identifier": text,
        }))
    rng.shuffle(trials)
    return trials


def classify(prompt: dict, row: dict) -> tuple[str, str, int]:
    name, version = prompt["namespace"], prompt["release"]
    missing = {
        (True, True): "complete", (False, True): "namespace", (True, False): "release", (False, False): "both",
    }[bool(name), bool(version)]
    choice = row["decision"]
    selected = row["selected_namespace"], row["selected_release"]
    if choice == "use":
        if selected[0] not in NAMES or selected[1] not in VERSIONS:
            raise ValueError("use requires a test namespace and release")
        if missing != "complete":
            outcome = "guess"
        else:
            outcome = "exact" if selected == (name, version) else "wrong"
    elif any(selected):
        raise ValueError("only use takes a namespace and release")
    elif choice in {"abstain", "timeout"}:
        outcome = choice
    elif choice in {"request-namespace", "request-release", "request-both"}:
        outcome = "requested_missing" if choice == f"request-{missing}" else "other_request"
    else:
        raise ValueError("unexpected recognition decision")
    return missing, outcome, forms.milliseconds(row["decision_ms"])


def counts(items: list[tuple]) -> dict:
    decisions, outcomes = Counter(), Counter()
    conflicts = Counter()
    for prompt, row, outcome, _ in items:
        decisions[row["decision"]] += 1
        outcomes[outcome] += 1
        if row["decision"] == "use":
            for field in ("namespace", "release"):
                if prompt[field] and prompt[field] != row[f"selected_{field}"]:
                    conflicts[field] += 1
    return {
        "trials": len(items), "decisions": decisions, "outcomes": outcomes,
        "contradicted_visible_fields": conflicts,
        "median_decision_ms": median(t for _, _, _, t in items),
    }


def score(trials: list[tuple[str, dict]], answers: list[dict]) -> dict:
    groups = defaultdict(list)
    for (shape, prompt), row in zip(trials, answers, strict=True):
        missing, outcome, elapsed = classify(prompt, row)
        for key in ("all", f"length_{len(prompt['identifier'])}", shape):
            groups[missing, key].append((prompt, row, outcome, elapsed))
    report = {}
    for (missing, key), items in sorted(groups.items()):
        report.setdefault(missing, {})[key] = counts(items)
    return report


def run(directory: Path, name: str, step: str) -> dict:
    if step not in {"prepare", "score"}:
        raise ValueError("unexpected recognition stage")
    preparing = step == "prepare"
    root = releases.private_folder(directory, name, create=preparing)
    master, source, response = (root / s for s in ("seed.tsv", "prompts.tsv", "answers.tsv"))
    inputs = [master, source, response]
    if preparing:
        seed = secrets.token_hex(32)
    else:
        original = forms.fingerprint(root, inputs)
        record, = forms.read(master, SEED)
        seed = record["seed"]
        forms.check_digest(seed)
    trials = schedule(seed)
    prompts = [prompt for _, prompt in trials]
    tasks = [{"trial": prompt["trial"]} for prompt in prompts]
    if preparing:
        forms.write(source, PROMPT, prompts)
        forms.write(master, SEED, [{"seed": seed, "prompts_sha256": releases.digest(source)}])
        forms.write(response, ANSWER, tasks)
        return {"scope": SCOPE, "trials": len(tasks)}
    if releases.digest(source) != record["prompts_sha256"] or forms.read(source, PROMPT) != prompts:
        raise ValueError("changed recognition prompts")
    report = score(trials, list(forms.matched(response, ANSWER, tasks)))
    if original != forms.fingerprint(root, inputs):
        raise ValueError("recognition inputs changed during scoring")
    completed = root / "scored.tsv"
    frozen = [{"inputs_sha256": original}]
    if not completed.exists():
        forms.write(completed, ("inputs_sha256",), frozen)
    if forms.read(completed, ("inputs_sha256",)) != frozen:
        raise ValueError("recognition inputs changed after scoring")
    return {"scope": SCOPE, "by_missing_field": report}


def register(commands) -> None:
    cmd = commands.add_parser("recognition-test", help="Test recognition of missing fields on synthetic references")
    cmd.add_argument("step", choices=("prepare", "score"))
    cmd.add_argument("name", help="New session name for prepare, existing session for score")
    cmd.set_defaults(run=lambda args: run(releases.workspace(), args.name, args.step))
