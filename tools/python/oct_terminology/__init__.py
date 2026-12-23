# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Local OCT research tools. No subprocess, network or implicit language fallback."""

import json
from os import fsdecode

from ._native import description_key, execute as _execute


def run(*args):
    """Run a command in-process. Return its JSON result as native Python values."""
    return json.loads(_execute([fsdecode(arg) for arg in args]))


def validate(terms, *, baseline_log=None):
    """Check all files, optionally enforcing an existing creation history."""
    options = () if baseline_log is None else ("--baseline-log", baseline_log)
    return run("--terms", terms, "validate", *options)


def build(terms, *, baseline_log=None):
    """Return a validated, deterministic snapshot, including inactive concepts."""
    options = () if baseline_log is None else ("--baseline-log", baseline_log)
    return run("--terms", terms, "build", *options)


def changes(terms, previous):
    """Return changes since a separate, validated namespace for independent review."""
    return run("--terms", terms, "changes", "--", previous)


def codelist(path):
    """Compose local draft files. No release, clinical or rights checks."""
    return run("codelist", "--", path)


def find(terms, query, *, lang="en-GB", include_inactive=False):
    """Find concepts in exactly one language."""
    options = ("--include-inactive",) if include_inactive else ()
    return run("--terms", terms, "find", "--lang", lang, *options, "--", query)


def missing(terms, lang):
    """List active identifiers without a description in this language."""
    return run("--terms", terms, "missing", "--lang", lang)


def new(terms, *, lang="en-GB", directory=None, baseline_log=None, dry_run=False):
    """Reserve an identifier after optional history checks, or preview with dry_run."""
    options = () if directory is None else ("--directory", directory)
    if baseline_log is not None:
        options += ("--baseline-log", baseline_log)
    if dry_run:
        options += ("--dry-run",)
    return run("--terms", terms, "new", "--lang", lang, *options)


def resolve(terms, identifier):
    """Resolve an exact canonical identifier, including inactive entries and all credits."""
    return run("--terms", terms, "resolve", "--", identifier)


def search(terms, query, *, lang="en-GB"):
    """Search UTF-8 .oct drafts recursively."""
    return run("--terms", terms, "search", "--lang", lang, "--", query)


def similar(terms, query, *, lang="en-GB", threshold=0.2):
    """Rank wording overlap in one directory. Scores do not imply equivalence."""
    return run("--terms", terms, "similar", "--lang", lang, "--threshold", str(threshold), "--", query)
