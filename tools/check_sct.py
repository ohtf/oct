# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Compare offline, synthetic .codelist membership with an installed legacy sct."""

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import oct_terminology


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", default="sct", help="sct executable (default: sct on PATH)")
    args = parser.parse_args()
    binary = shutil.which(args.binary)
    if not binary:
        parser.error("install sct or set --binary")
    binary = Path(binary).resolve()
    fixture = Path(__file__).resolve().parents[1] / "tests/conformance/codelists"
    with tempfile.TemporaryDirectory() as tmp:
        root = shutil.copytree(fixture, Path(tmp) / "lists")

        def resolve(file):
            return subprocess.run([binary, "codelist", "resolve", file, "--codelists", root],
                                  cwd=tmp, capture_output=True, timeout=20)

        classic = root / "classic.codelist"
        original = classic.read_bytes()
        flat = resolve(classic)
        if flat.returncode or classic.read_bytes() != original:
            parser.error("sct did not resolve the classic file read-only")
        standalone = Path(tmp) / "classic.codelist"
        standalone.write_bytes(flat.stdout)
        expected = json.loads((root / "expected.json").read_text())["classic"]
        for path in (classic, standalone):
            members = oct_terminology.codelist(path)["members"]
            if [[m["reference"], m["display"]] for m in members] != [row[:2] for row in expected]:
                parser.error(f"effective member order or displays changed in {path}")
        rejected = resolve(root / "qualified.codelist")
        if not rejected.returncode or rejected.stdout or b"terminology" not in rejected.stderr:
            parser.error("expected an explicit legacy reader error on the qualified terminology mapping")
        version = subprocess.check_output([binary, "--version"], cwd=tmp, text=True, timeout=10).strip()
        print(f"{version}: {len(expected)} classic members agree; qualified input rejected without partial output")


if __name__ == "__main__":
    main()
