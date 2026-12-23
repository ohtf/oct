# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Check terminology contributions to a proposed merge, without reading clinical text."""

import argparse
import re
import subprocess
from pathlib import Path


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, check=True, text=True, stdout=subprocess.PIPE,
    ).stdout


def commit(root: Path, ref: str) -> str:
    return git(root, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").strip()


HOLD = "R12: terminology changes are on hold pending the contribution decision"


def additions(root: Path, *revisions: str) -> dict[str, str]:
    """Accept only new regular provenance files. Compare blob identities without reading text."""
    raw = git(root, "diff-tree", "--root", "--no-commit-id", "--no-renames", "--no-abbrev",
              "--raw", "-r", "-z", *revisions, "--", "terms")
    fields = raw.split("\0")[:-1]
    blobs = {}
    for change, path in zip(fields[::2], fields[1::2], strict=True):
        _, mode, _, blob, state = change.split()
        if state != "A" or mode != "100644" or not re.fullmatch(r"terms/provenance/[^/]+\.json", path):
            raise ValueError(HOLD)
        blobs[path] = blob
    return blobs


def check(root: Path, base: str, proposed: str, result: str) -> int:
    """Use the contributor's commits for DCO and the integrated tree for content."""
    before, tip, after = (commit(root, ref) for ref in (base, proposed, result))
    commits = git(root, "rev-list", "--full-history", f"{before}..{tip}", "--", "terms").splitlines()
    incoming = {}
    for revision in commits:
        # Parse the trailer block, not a matching line anywhere in the message.
        fmt = "%P%n%an <%ae>%n%(trailers:key=Signed-off-by,valueonly,unfold)"
        parents, author, *trailers = git(root, "show", "-s", f"--format={fmt}", revision).splitlines()
        if author not in trailers:
            raise ValueError(f"{revision[:12]}: missing matching author DCO sign-off (git commit -s)")
        # A later deletion does not erase a contribution from Git history. For a
        # merge compare against its actual first parent, not a path-simplified one.
        for path, blob in additions(root, *parents.split()[:1], revision).items():
            if incoming.setdefault(path, blob) != blob:
                raise ValueError(HOLD)

    # The test merge must carry exactly the evidence supplied by signed commits.
    if additions(root, before, after) != incoming:
        raise ValueError(HOLD)
    for path in incoming:
        if git(root, "diff", "--name-only", tip, after, "--", f":(literal){path}"):
            raise ValueError(HOLD)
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
