# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Read committed objects without local replacements, checkout filters or lazy downloads."""

import os
import re
import subprocess
from pathlib import Path


def git(repo: Path, *args: str, data: bytes = b"") -> bytes:
    repo = repo.resolve(strict=True)
    env = {"PATH": os.environ["PATH"], "GIT_CEILING_DIRECTORIES": str(repo.parent),
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
    result = subprocess.run(
        ["git", "--no-lazy-fetch", "--no-replace-objects", *args], cwd=repo, env=env,
        input=data, capture_output=True,
    )
    if result.returncode:
        raise ValueError(f"git {args[0]} failed: check the local revisions, history and objects")
    return result.stdout


def require_history(repo: Path) -> None:
    if git(repo, "rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("expected a complete local history")


def commit(repo: Path, ref: str) -> str:
    value = git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
    if not re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", value):
        raise ValueError("expected one Git commit")
    return value
