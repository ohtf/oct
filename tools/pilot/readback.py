# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R10 transcription exercise. Only synthetic, qualified references in two test namespaces."""

import hashlib
import json
import random
import re
import secrets
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path
from statistics import median

from ..check_transcription import ALPHABET, BASE, MODULUS
from . import forms, releases

METHODS = ("copy", "spoken", "screen-reader")
LENGTHS = (6, 7)
SHAPES = ("mixed", "leading-zero", "digits", "repeat")
ERRORS = ("substitution", "swap", "length", "namespace")
NAMES = ("test-a", "test-b")
SOURCE = ("trial", "method", "reference")
FIRST = ("trial", "entry", "entry_ms")
RETURN = ("trial", "returned", "lookup", "check")
DECISION = (*RETURN, "decision", "decision_ms", "correction", "correction_ms")
NO_ENTRY = {"abstain", "timeout"}
SCOPE = "Synthetic read-back exercise only. No namespace lookup, assignment or population error estimate."


@dataclass(frozen=True)
class Trial:
    token: str
    method: str
    check: bool
    reference: str
    kind: str
    returned: str | None

    @property
    def source(self) -> dict:
        return {"trial": self.token, "method": self.method, "reference": self.reference}


def example(rng: random.Random, length: int, shape: str) -> tuple[str, str, str, str]:
    """Generate the payload and three neighbours. A zero prefix can escape the check."""
    digits = ALPHABET[:10]
    alphabet = digits if shape == "digits" else ALPHABET
    head = "0" if shape == "leading-zero" else rng.choice(alphabet[1:])
    word = [head, *rng.choices(alphabet, k=length - 1)]
    if shape != "digits":
        word[2], word[3] = rng.choice(ALPHABET[10:]), rng.choice(digits)
    elif len(set(word)) == 1:
        word[-1] = rng.choice(digits.replace(head, ""))
    if shape == "repeat":
        word[4] = word[3]
    # Include visually or phonetically similar symbols in the substitution test.
    if shape == "substitution":
        j = rng.choice([0, 1, *range(4, length)])
        word[j], replacement = rng.sample(rng.choice(("2z", "5s", "8b", "9g", "dt", "mn", "pt", "bv")), 2)
    else:
        j = rng.randrange(length)
        replacement = rng.choice(ALPHABET.replace(word[j], ""))
    text = "".join(word)
    i = rng.choice([i for i in range(length - 1) if text[i] != text[i + 1]])
    swap = text[:i] + text[i + 1] + text[i] + text[i + 2:]
    return text, text[:j] + replacement + text[j + 1:], swap, "0" + text if length == 6 else text[1:]


def schedule(seed: str) -> tuple[list[Trial], list[Trial], set[str]]:
    """Keep presentations disjoint. Each error also has a matched unchanged control."""
    rng = random.Random(seed)
    copies, probes, known = [], [], set()
    groups = list(product(METHODS, (False, True), LENGTHS))
    cases = [("copy", k) for k in SHAPES] + list(product(("clean", "altered"), ERRORS))
    numbers = rng.sample(range(1000, 10000), len(groups) * len(cases))
    for method, check, length in groups:
        for category, kind in cases:
            shape = "leading-zero" if kind == "length" else kind
            for _ in range(1000):
                payloads = example(rng, length, shape)
                if known.isdisjoint(payloads):
                    break
            else:
                raise ValueError("could not prepare distinct synthetic references")
            known.update(payloads)
            name, other = rng.sample(NAMES, 2)
            text, substituted, swapped, resized = payloads
            reference = f"{name}:{text}"
            token = f"t{numbers.pop()}"
            if category == "copy":
                copies.append(Trial(token, method, check, reference, kind, None))
                continue
            changed = {
                "substitution": f"{name}:{substituted}", "swap": f"{name}:{swapped}",
                "length": f"{name}:{resized}", "namespace": f"{other}:{text}",
            }
            clean = category == "clean"
            probes.append(Trial(token, method, check, reference, "unchanged" if clean else kind,
                                reference if clean else changed[kind]))
    rng.shuffle(copies)
    rng.shuffle(probes)
    return copies, probes, {f"{name}:{key}" for name in NAMES for key in known}


def remainder(text: str) -> int:
    """Compare the optional check delivered by an independent channel, never part of identity."""
    result = 0
    for c in text:
        result = (BASE * result + ALPHABET.index(c)) % MODULUS
    return result


def outcome(trial: Trial, entry: str, known: set[str]) -> str:
    if entry in NO_ENTRY:
        return entry
    if entry == trial.reference:
        return "exact"
    if entry not in known:
        return "unresolved"
    if entry.partition(":")[0] != trial.reference.partition(":")[0]:
        return "wrong_namespace"
    return "wrong_identifier"


def feedback(trial: Trial, entry: str, known: set[str]) -> dict:
    # An exact match gets the same feedback as any other resolvable reference.
    lookup = "no-entry" if entry in NO_ENTRY else "found" if entry in known else "unresolved"
    check = "off"
    if trial.check:
        text = entry.partition(":")[2]
        check = "unavailable"
        if len(text) in LENGTHS and set(text) <= set(ALPHABET):
            same = remainder(text) == remainder(trial.reference.partition(":")[2])
            check = "agrees" if same else "differs"
    return {"trial": trial.token, "returned": entry, "lookup": lookup, "check": check}


def entry(value: str) -> str:
    # Keep wrong case, broken separators, missing qualifiers and spaces as entered.
    if not value.strip() or not re.fullmatch(r"[A-Za-z0-9 :?-]{1,20}", value) or value.lstrip().startswith("-"):
        raise ValueError("expected a short synthetic entry, abstain or timeout")
    return value


def ms(value: str) -> int:
    if not re.fullmatch("[1-9][0-9]{0,8}", value):
        raise ValueError("expected positive whole milliseconds")
    return int(value)


def final(row: dict) -> str:
    decision = row["decision"]
    ms(row["decision_ms"])
    if decision == "correct":
        ms(row["correction_ms"])
        corrected = entry(row["correction"])
        if corrected in NO_ENTRY or corrected == row["returned"]:
            raise ValueError("expected a different transcription for a correction")
        return corrected
    if decision not in {"keep", "reject", *NO_ENTRY} or row["correction"] or row["correction_ms"]:
        raise ValueError("expected a decision and a correction only for correct")
    if decision == "keep" and row["returned"] in NO_ENTRY:
        raise ValueError("cannot keep a missing transcription")
    return row["returned"] if decision == "keep" else decision


def counts(items: list[tuple], times: dict[str, int]) -> dict:
    rows = [r for _, _, r in items]
    corrected = [int(r["correction_ms"]) for r in rows if r["decision"] == "correct"]
    errors = [(after, r) for before, after, r in items if before not in {"exact", *NO_ENTRY}]
    detected = [int(r["decision_ms"]) for _, r in errors if r["decision"] in {"correct", "reject"}]
    fixed = [int(r["decision_ms"]) + int(r["correction_ms"]) for after, r in errors if after == "exact"]
    decisions = Counter(r["decision"] for r in rows)
    return {
        "trials": len(rows),
        "returned": Counter(f for f, _, _ in items),
        "final": Counter(f for _, f, _ in items),
        "decisions": decisions,
        "flagged": decisions["correct"] + decisions["reject"],
        "errors": len(errors),
        "detected_errors": len(detected),
        "corrected_errors": len(fixed),
        "false_flags": sum(a == "exact" and r["decision"] in {"correct", "reject"} for a, _, r in items),
        "recovered": sum(a != "exact" and b == "exact" for a, b, _ in items),
        "lost_exact": sum(a == "exact" and b != "exact" for a, b, _ in items),
        "check_warnings": sum(r["check"] == "differs" for r in rows),
        "median_entry_ms": median(times[r["trial"]] for r in rows) if times else None,
        "median_decision_ms": median(int(r["decision_ms"]) for r in rows),
        "median_detection_ms": median(detected) if detected else None,
        "median_correction_ms": median(corrected) if corrected else None,
        "median_time_to_fix_ms": median(fixed) if fixed else None,
    }


def score(trials: list[Trial], responses: list[dict], known: set[str], times: dict[str, int]) -> dict:
    groups = defaultdict(list)
    for trial, row in zip(trials, responses, strict=True):
        arm = "check" if trial.check else "no_check"
        first = outcome(trial, row["returned"], known)
        last = final(row)
        last_state = "reject" if row["decision"] == "reject" else outcome(trial, last, known)
        for key in ("all", f"length_{len(trial.reference.partition(':')[2])}", trial.kind):
            groups[(trial.method, arm, key)].append((first, last_state, row))
    result = {}
    for (method, arm, kind), items in sorted(groups.items()):
        result.setdefault(method, {}).setdefault(arm, {})[kind] = counts(items, times)
    return result


def run(directory: Path, name: str, step: str) -> dict:
    preparing = step == "prepare"
    if step not in {"prepare", "feedback", "score"}:
        raise ValueError("unknown read-back stage")
    root = releases.private_folder(directory, name, create=preparing)
    seed_path = root / "seed.tsv"
    fields = ("seed", "schedule_sha256")
    if preparing:
        seed = secrets.token_hex(32)
    else:
        record, = forms.read(seed_path, fields)
        seed = record["seed"]
        forms.check_digest(seed)
    copies, probes, known = schedule(seed)
    # A change in randomisation or hidden test neighbours must stop the session too.
    payload = json.dumps([[asdict(t) for t in copies + probes], sorted(known)], sort_keys=True)
    checksum = hashlib.sha256(payload.encode()).hexdigest()
    source = root / "sources.tsv"
    first = root / "first.tsv"
    if preparing:
        forms.write(seed_path, fields, [{"seed": seed, "schedule_sha256": checksum}])
        forms.write(source, SOURCE, (t.source for t in copies))
        forms.write(first, FIRST, ({"trial": t.token} for t in copies))
        return {"scope": SCOPE, "copies": len(copies), "comparisons": len(probes)}
    if record["schedule_sha256"] != checksum:
        raise ValueError("read-back schedule changed")
    if forms.read(source, SOURCE) != [t.source for t in copies]:
        raise ValueError("changed read-back sources")
    answers = list(forms.matched(first, FIRST, [{"trial": t.token} for t in copies]))
    times = {row["trial"]: ms(row["entry_ms"]) for row in answers}
    returns = [feedback(t, entry(r["entry"]), known) for t, r in zip(copies, answers, strict=True)]
    challenges = [feedback(t, t.returned, known) for t in probes]
    inputs = [seed_path, source, first]
    freeze = [{"inputs_sha256": forms.fingerprint(root, inputs)}]
    folder = releases.private_folder(root, "feedback", create=step == "feedback")
    lock = folder / "lock.tsv"
    second = folder / "review.tsv"
    prompts = folder / "comparison-sources.tsv"
    compare = folder / "compare.tsv"
    if step == "feedback":
        forms.write(lock, ("inputs_sha256",), freeze)
        forms.write(second, DECISION, returns)
        forms.write(prompts, SOURCE, (t.source for t in probes))
        forms.write(compare, DECISION, challenges)
        return {"scope": SCOPE, "review": len(returns), "compare": len(challenges)}
    if forms.read(lock, ("inputs_sha256",)) != freeze or forms.read(prompts, SOURCE) != [t.source for t in probes]:
        raise ValueError("frozen read-back inputs changed")
    report = {
        "scope": SCOPE,
        "transcription": score(copies, list(forms.matched(second, DECISION, returns)), known, times),
        "comparison": score(probes, list(forms.matched(compare, DECISION, challenges)), known, {}),
    }
    completed = folder / "scored.tsv"
    digest = [{"inputs_sha256": forms.fingerprint(root, [lock, second, prompts, compare])}]
    if not completed.exists():
        forms.write(completed, ("inputs_sha256",), digest)
    if forms.read(completed, ("inputs_sha256",)) != digest:
        raise ValueError("read-back decisions changed after scoring")
    return report


def register(commands) -> None:
    cmd = commands.add_parser("readback", help="Prepare and score a synthetic identifier transcription exercise")
    cmd.add_argument("step", choices=("prepare", "feedback", "score"))
    cmd.add_argument("name", help="Session directory name under .private/pilot")
    cmd.set_defaults(run=lambda args: run(releases.workspace(), args.name, args.step))
