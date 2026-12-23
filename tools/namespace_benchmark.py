# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Measure R9 with disposable non-clinical fixtures and calculate R10 redraw costs."""

import argparse
import hashlib
import json
import math
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

ALPHABET = "0123456789abcdefghjkmnpqrstvwxyz"
LANGUAGES = ("en-GB", "cs", "de", "es", "fr", "it", "nl", "pl", "pt")


def redraws(capacity: int, count: int) -> dict:
    """Independent uniform proposals with replacement, rejecting assigned identifiers."""
    if capacity < 1 or not 0 <= count <= capacity:
        raise ValueError("assignments exceed the available space")
    log_probability = math.fsum(math.log1p(-k / capacity) for k in range(count))
    return {
        "capacity": capacity, "assignments": count,
        "probability_any_redraw": -math.expm1(log_probability),
        "expected_redraws": math.fsum(k / (capacity - k) for k in range(count)),
        "next_draw_taken": count / capacity,
    }


def synthetic_id(number: int) -> str:
    # Odd stride permutes the power-of-two space so file order differs from log order.
    value = number * 1_000_003
    return "".join(ALPHABET[value >> shift & 31] for shift in range(25, -1, -5))


def populate(root: Path, count: int, languages: tuple[str, ...]) -> int:
    """Make fixture files only in a new directory. Count payload bytes before filesystem overhead."""
    root.mkdir()
    (root / "provenance").mkdir()
    for language in languages:
        (root / language).mkdir()
    payload = 0
    with (root / "terms").open("xb") as log:
        for number in range(count):
            key = synthetic_id(number)
            payload += log.write(f"2026-01-01T00:00:00Z {key}\n".encode())
            credits = []
            for language in languages:
                text = f"Fixture {number} {language}".encode()
                payload += (root / language / f"{key}.oct").write_bytes(text + b"\n")
                credits.append({"language": language, "position": 1, "sha256": hashlib.sha256(text).hexdigest()})
            record = {
                "active": True,
                "origin": {"kind": "crowdsourced", "contributor": "Test fixture", "evidence": "https://example.org/fixture"},
                "credits": credits,
            }
            payload += (root / "provenance" / f"{key}.json").write_bytes(json.dumps(record).encode())
    return payload


def measure(binary: Path, count: int, languages: tuple[str, ...], repeats: int) -> dict:
    with tempfile.TemporaryDirectory(prefix="oct-fixture-") as tmp:
        root = Path(tmp) / "fixture"
        payload = populate(root, count, languages)
        result = {
            "synthetic": True, "concepts": count, "languages": len(languages),
            "files": count * (len(languages) + 1) + 1, "payload_bytes": payload,
        }
        for command in ("validate", "build"):
            seconds = []
            digest = None
            for run in range(repeats + 1):
                start = time.perf_counter()
                output = subprocess.check_output([binary, "--terms", root, command, "--format", "json"])
                seconds.append(time.perf_counter() - start)
                current = hashlib.sha256(output).hexdigest()
                if run == 0:
                    digest = current
                    if command == "validate":
                        if json.loads(output) != {"valid": True, "active": count, "concepts": count}:
                            raise ValueError("incorrect namespace counts")
                    else:
                        result["snapshot_bytes"] = len(output)
                        check_snapshot(output, count, languages)
                elif current != digest:
                    raise ValueError(f"non-reproducible {command}")
            result[command] = {"warm_seconds": seconds[1:], "median_seconds": statistics.median(seconds[1:])}
        return result


def check_snapshot(output: bytes, count: int, languages: tuple[str, ...]) -> None:
    snapshot = json.loads(output)
    concepts = snapshot["concepts"]
    keys = [c["identifier"] for c in concepts]
    if (snapshot["status"] != "research-only" or len(keys) != count or keys != sorted(set(keys))
            or any(c["descriptions"].keys() != set(languages) or len(c["credits"]) != len(languages)
                   for c in concepts)):
        raise ValueError("unexpected snapshot contents")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, help="Also benchmark this built oct executable in a temporary directory")
    parser.add_argument("--count", type=int, default=20_000, help="Synthetic concepts per run (1-20000)")
    parser.add_argument("--repeats", type=int, default=3, help="Timed runs per condition, after one warm-up")
    args = parser.parse_args()
    if not 1 <= args.count <= 20_000 or not 1 <= args.repeats <= 10:
        parser.error("use 1-20000 fixtures and 1-10 repetitions")
    results = {"draws": [redraws(32**6, n) for n in (5_000, 20_000, 50_000, 100_000, 1_000_000)]}
    if args.binary:
        binary = args.binary.expanduser().resolve(strict=True)
        results["measurements"] = [measure(binary, args.count, tags, args.repeats)
                                   for tags in (LANGUAGES[:1], LANGUAGES)]
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
