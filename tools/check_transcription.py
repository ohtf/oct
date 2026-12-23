# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Test R10 with synthetic strings only. No namespace reads, assignments or human error estimates."""

import argparse
import json
import shutil
import subprocess
from collections import Counter
from collections.abc import Iterable
from itertools import combinations, permutations, product
from math import comb

from .namespace_benchmark import ALPHABET

BASE = len(ALPHABET)
MODULUS = 37
WORDS = dict(zip(ALPHABET, (
    "zero one two three four five six seven eight nine "
    "Alfa Bravo Charlie Delta Echo Foxtrot Golf Hotel Juliett Kilo Mike November Papa "
    "Quebec Romeo Sierra Tango Victor Whiskey X-ray Yankee Zulu"
).split(), strict=True))


def neighbours(length: int, count: int, base: int = BASE) -> dict:
    """Expected unordered pairs in one uniform set sampled without replacement."""
    if length < 1 or base < 2 or not 0 <= count <= base**length:
        raise ValueError("invalid length, alphabet or set size")
    scale = comb(count, 2) / (base**length - 1)
    return {
        "length": length, "strings": count, "capacity": base**length,
        "one_substitution": scale * length * (base - 1),
        "adjacent_transposition": scale * (length - 1) * (base - 1) / base,
    }


def mixed(length: int, short: int, long: int, base: int = BASE) -> dict:
    """Distinct pairs across two independent sets. Repeated insertions can give the same string."""
    if length < 1 or base < 2 or not 0 <= short <= base**length or not 0 <= long <= base**(length + 1):
        raise ValueError("invalid length, alphabet or set size")
    # Keep only the leftmost possible insertion in each run of identical symbols.
    distinct = base + length * (base - 1)
    return {
        "shorter_length": length, "shorter_strings": short, "longer_strings": long,
        "distinct_insertions_per_string": distinct,
        "one_insertion": short * long * distinct / base**(length + 1),
    }


def insertion_checks(length: int) -> dict:
    """Count distinct length-changing pairs with the same separate modulo-37 check."""
    if not 1 <= length <= 7:
        raise ValueError("expected length 1 to 7")
    # For prefix p, inserted symbol c and suffix of length r the change is
    # (31*p+c)*32**r. At the start only a leading zero preserves the check.
    total = BASE**length * (BASE + length * (BASE - 1))
    missed = BASE**length
    for position in range(1, length + 1):
        # p = 32*q + d. Count q by remainder; skip c == d to avoid duplicate pairs.
        cycles, tail = divmod(BASE**(position - 1), MODULUS)
        for q, d in product(range(MODULUS), range(BASE)):
            prefix = BASE * q + d
            c = (1 - BASE) * prefix % MODULUS
            if c < BASE and c != d:
                missed += (cycles + (q < tail)) * BASE**(length - position)
    return {"pairs": total, "unchanged_check": missed, "leading_zero_pairs": BASE**length}


def check_symbol(length: int) -> dict:
    """Crockford's optional check, held fixed outside the identifier. Count edit patterns."""
    if not 2 <= length <= 7:
        raise ValueError("expected length 2 to 7")
    # Other positions do not affect whether the two check symbols agree.
    weights = [pow(BASE, i, MODULUS) for i in range(length)]
    differences = Counter(a - b for a, b in permutations(range(BASE), 2))
    residues = [Counter() for _ in weights]
    for weight, counts in zip(weights, residues, strict=True):
        for difference, frequency in differences.items():
            counts[weight * difference % MODULUS] += frequency
    swapped = sum(n for a, b in combinations(weights, 2) for d, n in differences.items()
                  if (a - b) * d % MODULUS == 0)
    two = sum(n * right[-r % MODULUS] for left, right in combinations(residues, 2)
              for r, n in left.items())
    cycles, tail = divmod(BASE**length, MODULUS)
    changes = differences.total()
    return {
        "length": length, "modulus": MODULUS,
        "outside_identifier_alphabet": cycles * (MODULUS - BASE) + max(0, tail - BASE),
        "substitution": {"patterns": length * changes, "unchanged_check": sum(c[0] for c in residues)},
        "transposition": {"patterns": comb(length, 2) * changes, "unchanged_check": swapped},
        "two_substitutions": {"patterns": comb(length, 2) * changes**2, "unchanged_check": two},
        "one_insertion": insertion_checks(length),
    }


def shared_readings(readings: Iterable[str], expected: int) -> dict:
    """Compare exact IPA strings, retaining stress, spaces and all other phonetic detail."""
    counts = Counter(readings)
    if expected <= 0 or counts.total() != expected or any(not text.strip() for text in counts):
        raise ValueError("expected one non-empty phonetic transcription per input")
    return {
        "strings": expected, "distinct_readings": len(counts),
        "strings_sharing_a_reading": sum(n for n in counts.values() if n > 1),
        "pairs_sharing_a_reading": sum(comb(n, 2) for n in counts.values()),
        "largest_group": max(counts.values()),
    }


def speech(binary: str) -> dict:
    """Use local eSpeak NG to obtain phonetic strings without playing or recording audio."""
    version = subprocess.check_output([binary, "--version"], text=True, timeout=10).partition("  Data at:")[0]
    result = {}
    for voice in ("en-gb", "en-us"):
        result[voice] = {}
        for prefix in ("000", "a1b", "xyz"):
            keys = [prefix + "".join(end) for end in product(ALPHABET, repeat=3)]
            group = result[voice][prefix] = {}
            for name, render in (("bare", str), ("spaced", " ".join),
                                 ("spelling_words", lambda key: " ".join(WORDS[c] for c in key))):
                text = "".join(render(key) + "\n" for key in keys)
                output = subprocess.run([binary, "-q", "-v", voice, "--ipa"], input=text, encoding="utf-8",
                                        capture_output=True, timeout=120, check=True)
                if output.stderr:
                    raise ValueError("speech engine reported a diagnostic")
                group[name] = shared_readings(output.stdout.splitlines(), len(keys))
    return {"engine": version.strip(), "by_voice_and_prefix": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--espeak", action="store_true", help="Also compare local eSpeak NG phonetic output")
    args = parser.parse_args()
    result = {
        "scope": __doc__,
        "expected_pairs": [neighbours(k, n) for k in (6, 7) for n in (20_000, 100_000, 1_000_000)],
        "expected_mixed_pairs": mixed(6, 20_000, 20_000),
        "expected_all_digit_strings_at_20000": 20_000 * 10**6 / BASE**6,
        "separate_check": [check_symbol(k) for k in (6, 7)],
    }
    if args.espeak:
        binary = shutil.which("espeak-ng")
        if not binary:
            parser.error("install eSpeak NG for the optional phonetic comparison")
        try:
            result["speech"] = speech(binary)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            parser.error(f"phonetic comparison failed: {error}")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
