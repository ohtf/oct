# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Run isolated experiments with local aggregate data."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from . import usage


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def gp(args: argparse.Namespace) -> dict:
    checksums = {"baseline": digest(args.baseline), "target": digest(args.target)}
    if checksums["baseline"] == checksums["target"]:
        raise ValueError("choose a different year for the hold-out")
    return {
        "sha256": checksums,
        **usage.compare(usage.read_usage(args.baseline), usage.read_usage(args.target), args.cut),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    compare = commands.add_parser("gp", help="Compare two NHS England annual GP usage files")
    compare.add_argument("baseline", type=Path)
    compare.add_argument("target", type=Path)
    compare.add_argument("--cut", type=int, default=20000)
    compare.set_defaults(run=gp)
    args = parser.parse_args()
    try:
        print(json.dumps(args.run(args), indent=2, allow_nan=False))
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
