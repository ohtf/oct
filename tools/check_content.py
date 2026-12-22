# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Check terminology contributions to a proposed merge, without reading clinical text."""

import argparse
import subprocess
from pathlib import Path


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, check=True, text=True, stdout=subprocess.PIPE,
    ).stdout


def commit(root: Path, ref: str) -> str:
    return git(root, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").strip()


def check(root: Path, base: str, proposed: str, result: str) -> int:
    """Use the contributor's commits for DCO and the integrated tree for content."""
    before, tip, after = (commit(root, ref) for ref in (base, proposed, result))
    commits = git(root, "rev-list", "--full-history", f"{before}..{tip}", "--", "terms").splitlines()
    for revision in commits:
        # Parse the trailer block, not a matching line anywhere in the message.
        fmt = "%an <%ae>%n%(trailers:key=Signed-off-by,valueonly,unfold)"
        author, *trailers = git(root, "show", "-s", f"--format={fmt}", revision).splitlines()
        if author not in trailers:
            raise ValueError(f"{revision[:12]}: missing matching author DCO sign-off (git commit -s)")

    # Temporary R12 hold. The first register can document an existing contribution.
    # No new assignments, changed descriptions, withdrawals or replaced evidence.
    changed = git(root, "diff", "--no-renames", "--name-status", "-z", before, after, "--", "terms")
    fields = changed.split("\0")[:-1]
    for state, path in zip(fields[::2], fields[1::2], strict=True):
        if (state != "A" or not path.startswith("terms/provenance/") or not path.endswith(".json")
                or not commits or git(root, "diff", "--name-only", tip, after, "--", f":(literal){path}")):
            raise ValueError("R12: terminology changes are on hold pending the contribution decision")
    return len(commits)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="Target branch, e.g. origin/main")
    parser.add_argument("proposed", nargs="?", default="HEAD", help="Contributor's tip")
    parser.add_argument("--result", help="Test merge, defaults to the contributor's tip")
    args = parser.parse_args()
    try:
        count = check(Path(__file__).resolve().parents[1], args.base, args.proposed, args.result or args.proposed)
    except (ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print(f"Checked {count} terminology commits. Rights and clinical meaning still require human review.")


if __name__ == "__main__":
    main()
