# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Test OCT identifier round trips in Calc using only synthetic strings (R10, OCT-H7)."""

import argparse
import csv
import json
import math
import shutil
import subprocess
import tempfile
from collections.abc import Iterable, Iterator
from pathlib import Path

from .namespace_benchmark import ALPHABET


def examples() -> Iterator[str]:
    """Enumerate all leading-zero decimals and all digits-e-digits of length six."""
    for position in range(5):
        for n in range(100_000):
            digits = f"{n:05d}"
            yield "0" + digits if not position else digits[:position] + "e" + digits[position:]


def exposure(n: int, shapes: int, capacity: int = len(ALPHABET) ** 6) -> dict:
    """Draw n distinct identifiers from a uniform space, without replacement."""
    if not 0 <= n <= capacity or not 0 <= shapes <= capacity or capacity < 1:
        raise ValueError("invalid sample size or population")
    probability = 1.0
    if not n or not shapes:
        probability = 0.0
    elif n <= capacity - shapes:
        probability = -math.expm1(math.fsum(math.log1p(-shapes / (capacity - j)) for j in range(n)))
    return {"expected": n * shapes / capacity, "probability_at_least_one": probability}


def compare(originals: Iterable[str], rows: Iterable[list[str]]) -> dict:
    """Count changes, including conversions to a *different* well-formed identifier."""
    counts = {name: 0 for name in ("rows", "bare_changed", "quoted_changed", "qualified_changed",
                                   "bare_became_other_valid_identifier")}
    for original, (bare, quoted, qualified) in zip(originals, rows, strict=True):
        counts["rows"] += 1
        counts["bare_changed"] += bare != original
        counts["quoted_changed"] += quoted != original
        counts["qualified_changed"] += qualified != f"oct:{original}"
        if bare != original and len(bare) == 6 and all(c in ALPHABET for c in bare):
            counts["bare_became_other_valid_identifier"] += 1
    return counts


def trial(binary: Path, root: Path) -> dict:
    # Use an isolated Calc profile. Never open a live spreadsheet or namespace.
    base = [binary, "--headless", f"-env:UserInstallation={(root / 'profile').as_uri()}"]
    version = subprocess.check_output([*base, "--version"], text=True, timeout=20).strip()
    path = root / "synthetic.csv"
    with path.open("x", encoding="ascii", newline="") as stream:
        stream.writelines(f'{key},"{key}",oct:{key}\n' for key in examples())
    result = {"version": version}
    for name, columns, shown in (("automatic_display", "", "true"), ("automatic_value", "", "false"),
                                 ("explicit_text", "1/2/2/2/3/2", "false")):
        dest = root / name
        dest.mkdir()
        subprocess.run([
            *base, f"--infilter=Text - txt - csv (StarCalc):44,34,76,1,{columns},1033,false,true",
            "--convert-to", f"csv:Text - txt - csv (StarCalc):44,34,76,1,,1033,false,true,{shown},false",
            "--outdir", dest, path,
        ], capture_output=True, timeout=180, check=True)
        with (dest / path.name).open(encoding="utf-8-sig", newline="") as stream:
            result[name] = compare(examples(), csv.reader(stream, strict=True))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--libreoffice", action="store_true", help="Also run all 500,000 examples through Calc")
    args = parser.parse_args()
    result = {
        "scope": "Identifier shapes in 20,000 uniform distinct draws. No assignment or measured error rate.",
        "leading_zero_decimal": exposure(20_000, 10**5),
        "digits_e_digits": exposure(20_000, 4 * 10**5),
        "either": exposure(20_000, 5 * 10**5),
    }
    if args.libreoffice:
        binary = shutil.which("libreoffice")
        if binary is None:
            parser.error("install LibreOffice Calc to run the optional trial")
        with tempfile.TemporaryDirectory(prefix="oct-interchange-") as tmp:
            result["calc"] = trial(Path(binary).absolute(), Path(tmp).resolve())
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
