# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Check terminology contributions to a proposed merge, without reading clinical text."""

import argparse
import re
from pathlib import Path

from .git_objects import commit, git, require_history

HOLD = "R12: terminology changes are on hold pending the contribution decision"


def existing(root: Path, before: str) -> set[str]:
    """Limit the exception to identifiers in the trusted target. Rust validates the log separately."""
    log = git(root, "cat-file", "blob", f"{before}:terms/terms")
    credits = set()
    for line in log.splitlines():
        match = re.fullmatch(rb"\S+ ([0123456789abcdefghjkmnpqrstvwxyz]{6})", line)
        if not match:
            raise ValueError("R12: expected the target assignment log")
        credits.add(f"terms/provenance/{match[1].decode('ascii')}.json")
    return credits


def additions(root: Path, *revisions: str) -> dict[str, str]:
    """Accept only new regular provenance files. Compare blob identities without reading text."""
    raw = git(root, "diff-tree", "--root", "--no-commit-id", "--no-renames", "--no-abbrev",
              "--raw", "-r", "-z", *revisions, "--", "terms")
    fields = raw.decode().split("\0")[:-1]
    blobs = {}
    for change, path in zip(fields[::2], fields[1::2], strict=True):
        _, mode, _, blob, state = change.split()
        if state != "A" or mode != "100644" or not re.fullmatch(r"terms/provenance/[^/]+\.json", path):
            raise ValueError(HOLD)
        blobs[path] = blob
    return blobs


def check(root: Path, base: str, proposed: str, result: str) -> int:
    """Use the contributor's commits for DCO and the integrated tree for content."""
    require_history(root)
    before, tip, after = (commit(root, ref) for ref in (base, proposed, result))
    if after != tip:
        integration = git(root, "rev-list", "--parents", "-1", after).decode().split()
        if integration != [after, before, tip]:
            raise ValueError("R12: expected a test merge of exactly the target and proposal, in that order")
    elif git(root, "merge-base", "--all", before, tip).decode().split() != [before]:
        raise ValueError("R12: target has advanced; supply the test merge with --result")
    commits = git(root, "rev-list", "--full-history", f"{before}..{tip}", "--", "terms").decode().splitlines()
    incoming = {}
    for revision in commits:
        # Ask Git for whole trailer values. Unicode line separators are data within a value.
        fmt = "%P%x00%an <%ae>%x00%(trailers:key=Signed-off-by,valueonly,unfold,separator=%x00)"
        metadata = git(root, "log", "--no-walk", "--no-patch", "--no-renames", "--no-notes",
                       "--no-show-signature", "--no-color", f"--format=format:{fmt}", revision)
        parents, author, *trailers = metadata.decode().split("\0")
        if author not in trailers:
            raise ValueError(f"{revision[:12]}: missing matching author DCO sign-off (git commit -s)")
        # A later deletion does not erase a contribution from Git history. For a
        # merge compare against its actual first parent, not a path-simplified one.
        for path, blob in additions(root, *parents.split()[:1], revision).items():
            if incoming.setdefault(path, blob) != blob:
                raise ValueError(HOLD)

    # The test merge must carry exactly the evidence supplied by signed commits.
    if additions(root, before, after) != incoming or (incoming and not incoming.keys() <= existing(root, before)):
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
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Checked {count} terminology commit{'s' if count != 1 else ''}. "
          "Rights and clinical meaning still require human review.")


if __name__ == "__main__":
    main()
