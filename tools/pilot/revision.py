# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R9/R12: rehearse independent checks of a committed, integrated namespace. No approval path."""

import os
import re
import subprocess
from collections import Counter, defaultdict
from datetime import UTC, date, datetime
from io import BytesIO
from itertools import batched
from pathlib import Path
from tempfile import TemporaryDirectory

from . import evidence, forms, releases, review

ROLES = ("rights", "clinical")
FIXED = ("manifest_sha256", "role", "identifier", "language")
DECISION = ("person", "reviewed", "decision", "reason", "reference")
RESPONSE = (*DECISION, "review_sha256", "active_seconds", "rework_seconds", "wait_seconds")
HOLDS = {"authorship", "rights", "credit", "meaning", "language", "withdrawal", "safety", "uncertain"}
SCOPE = "Private revision review only. No authorisation to publish, merge, assign or release."
MAX_FILES = 250_000
MAX_BYTES = 256 * 1024 * 1024
MAX_REVIEWS = 10_000
MAX_RECORD = 64 * 1024


def git(repo: Path, *args: str, data: bytes = b"") -> bytes:
    """Read local objects only, ignoring replacement objects and checkout filters."""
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


def commits(repo: Path, base: str, result: str) -> dict:
    def resolve(ref: str) -> str:
        value = git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
        if not re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", value):
            raise ValueError("expected one Git commit")
        return value

    before, after = resolve(base), resolve(result)
    if before == after:
        raise ValueError("use different base and integrated revisions")
    git(repo, "merge-base", "--is-ancestor", before, after)
    stamp, tip, *parents = git(repo, "rev-list", "--timestamp", "--parents", "-1", after).decode().split()
    if tip != after or not parents:
        raise ValueError("expected a complete local history")
    if len(parents) > 2 or (len(parents) == 2 and parents[0] != before):
        raise ValueError("for a merge use the target first parent as the base and one contributor tip")
    return {"base": before, "proposal": parents[1] if len(parents) == 2 else after, "result": after,
            "committed_utc": datetime.fromtimestamp(int(stamp), UTC).date().isoformat()}


def extract(repo: Path, revision: str, dest: Path, reserved: set[str]) -> dict[str, str]:
    """Copy only regular profile files from Git blobs, including raw line endings."""
    listing = git(repo, "ls-tree", "-rltz", "--full-tree", revision, "--", "terms")
    paths = {}
    folders = set()
    size = 0
    for line in listing.removesuffix(b"\0").split(b"\0"):
        info, _, name = line.partition(b"\t")
        path = name.decode("utf-8")
        if info.startswith(b"040000 tree "):
            folders.add(path)
            continue
        if (not re.fullmatch(r"terms/(terms|[A-Za-z0-9-]{2,12}/[a-z0-9]{6}\.(oct|json))", path)
                or path in paths or not info.startswith(b"100644 blob ")):
            raise ValueError("expected regular profile 1 namespace files")
        _, _, blob, length = info.split()
        paths[path] = (blob, int(length))
        size += int(length)
        if len(paths) > MAX_FILES or size > MAX_BYTES:
            raise ValueError("revision exceeds the pilot file or size limit")
    if folders != {path.rpartition("/")[0] for path in paths}:
        raise ValueError("unexpected or empty namespace directory")
    for group in batched(paths.items(), 1024):
        requests = b"".join(blob + b"\n" for _, (blob, _) in group)
        stream = BytesIO(git(repo, "cat-file", "--batch", data=requests))
        for path, (blob, length) in group:
            if stream.readline() != blob + b" blob " + str(length).encode() + b"\n":
                raise ValueError("unexpected Git blob header")
            raw = stream.read(length)
            if len(raw) != length or stream.read(1) != b"\n":
                raise ValueError("incomplete Git blob")
            target = dest / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as output:
                output.write(raw)
            reserved.add(evidence.digest(raw))
            if path.endswith(".oct"):
                reserved.update(evidence.digest(text) for text in raw.splitlines())
        if stream.read(1):
            raise ValueError("unexpected data after the Git blobs")
    return {path: blob.decode() for path, (blob, _) in paths.items()}


def edited(before: dict, after: dict) -> dict[str, list[str]]:
    """Changed profile files by identifier, including added and removed languages."""
    files = defaultdict(list)
    for path in sorted((before.keys() | after.keys()) - {"terms/terms"}):
        if before.get(path) != after.get(path):
            files[path.split("/")[2].split(".")[0]].append(path)
    return dict(files)


def manifest(directory: Path, repo: Path, refs: dict, authors: list[str]) -> tuple[dict, set[str]]:
    try:
        from oct_terminology import changes, validate
    except ImportError as exc:
        raise ValueError("install the checkout's Python bindings first (tools/README.md)") from exc
    if not authors or len({forms.alias(a) for a in authors}) != len(authors):
        raise ValueError("provide every contributor once using a stable alias")
    reserved, integration = set(), {}

    def compare(new: Path, old: Path) -> dict:
        result = changes(new / "terms", old / "terms")
        if (result["schema"], result["status"], result["verification"]) != (1, "research-only", "structural-only"):
            raise ValueError("unexpected namespace comparison profile")
        for side in ("previous", "current"):
            reserved.add(result[side]["build_sha256"])
        return result

    with TemporaryDirectory(dir=directory, prefix="revision-") as tmp:
        previous, current = Path(tmp) / "previous", Path(tmp) / "current"
        before = extract(repo, refs["base"], previous, reserved)
        after = extract(repo, refs["result"], current, reserved)
        report = compare(current, previous)
        files = edited(before, after)
        affected = set(files)
        paths = before.keys() | after.keys()
        if refs["proposal"] != refs["result"]:
            # Check both histories. A clean merge can silently drop an edit or
            # combine an attribution with text the contributor never reviewed.
            bases = git(repo, "merge-base", "--all", refs["base"], refs["proposal"]).decode().split()
            if len(bases) != 1 or bases[0] == refs["proposal"]:
                raise ValueError("expected one common ancestor and a separate proposal")
            ancestor, original = previous, before
            if bases[0] != refs["base"]:
                ancestor = Path(tmp) / "ancestor"
                original = extract(repo, bases[0], ancestor, reserved)
                validate(previous / "terms", baseline_log=ancestor / "terms/terms")
            proposal = Path(tmp) / "proposal"
            proposed = extract(repo, refs["proposal"], proposal, reserved)
            draft = compare(proposal, ancestor)
            start = draft["previous"]["concepts"]
            if min(report["previous"]["concepts"], draft["current"]["concepts"]) > start:
                raise ValueError("both branches added assignments; stop for independent reconciliation")
            validate(current / "terms", baseline_log=proposal / "terms/terms")
            incoming = edited(original, proposed)
            affected.update(incoming)
            paths.update(original, proposed)
            delta = edited(proposed, after)
            integration = {
                "ancestor": bases[0], "proposal_comparison": draft, "proposed_files": incoming,
                "different_from_proposal": {k: v for k, v in delta.items() if k in affected},
                "unchanged_from_target": sorted(affected - files.keys()),
            }

    # Include raw-only differences (e.g. JSON formatting), deleted translations
    # and *all* retained languages even if only the activity or origin changed.
    languages = defaultdict(set)
    for path in paths - {"terms/terms"}:
        _, folder, name = path.split("/")
        key = name.split(".")[0]
        if key in affected and folder != "provenance":
            languages[key].add(folder)
    if not affected or not {r["identifier"] for r in report["changes"]} <= files.keys():
        raise ValueError("expected a change to one or more complete concept records")
    if sum(1 + len(languages[k]) for k in affected) > MAX_REVIEWS:
        raise ValueError("split the proposal into smaller reviews")
    return {
        "schema": 1, "scope": SCOPE, "commits": refs, "contributors": sorted(authors), "comparison": report,
        **({"integration": integration} if integration else {}),
        "affected": [{"identifier": k, "changed_files": files.get(k, []), "languages": sorted(languages[k])}
                     for k in sorted(affected)],
    }, reserved


def assignments(doc: dict, checksum: str) -> dict[str, list[dict]]:
    return {
        role: [{"manifest_sha256": checksum, "role": role, "identifier": item["identifier"], "language": lang}
               for item in doc["affected"] for lang in (item["languages"] if role == "clinical" else [""])]
        for role in ROLES
    }


def check_record(row: dict, archive: evidence.Archive) -> None:
    """Match the original declaration to this assignment. Authentication is a human check."""
    path = archive.check(row["review_sha256"])
    with path.open("rb") as stream:
        raw = stream.read(MAX_RECORD + 1)
    if len(raw) > MAX_RECORD or evidence.digest(raw) != row["review_sha256"]:
        raise ValueError("oversized or changed review record")
    header, _, notes = raw.decode("utf-8").partition("\n")
    if header != "\t".join(row[k] for k in FIXED + DECISION) or not notes.strip():
        raise ValueError("review record needs the exact assignment, decision and supporting notes")


def assess(folder: Path, expected: dict, doc: dict, archive: evidence.Archive) -> dict:
    busy = set(doc["contributors"])
    earliest = date.fromisoformat(doc["commits"]["committed_utc"])
    by_role, reasons, effort = {}, Counter(), Counter()
    by_concept = defaultdict(set)
    for role, tasks in expected.items():
        counts, people = Counter(), set()
        path = folder / f"{role}.tsv"
        for i, row in enumerate(forms.matched(path, FIXED + RESPONSE, tasks, limit=evidence.LIMIT), 2):
            key = row["identifier"]
            if not any(row[f] for f in RESPONSE):
                counts["pending"] += 1
                by_concept[key].add("pending")
                continue
            decision, reason = row["decision"], row["reason"]
            try:
                if not ((decision == "recorded" and reason == "checked") or (decision == "hold" and reason in HOLDS)):
                    raise ValueError("expected recorded/checked or a hold reason")
                person = review.timed(row, decision, reason)
                if person.person in busy:
                    raise ValueError("contributors and the two review teams must be separate")
                people.add(person.person)
                reviewed = date.fromisoformat(row["reviewed"])
                if row["reviewed"] != reviewed.isoformat() or not earliest <= reviewed <= datetime.now(UTC).date():
                    raise ValueError("use YYYY-MM-DD, from the integrated commit date to today in UTC")
                if row["reference"] or (role == "rights" and decision == "recorded"):
                    review.evidence(row["reference"])
                check_record(row, archive)
            except ValueError as exc:
                raise ValueError(f"{path.name}:{i}: {exc}") from exc
            counts[decision] += 1
            reasons[reason] += 1
            by_concept[key].add(decision)
            effort.update(active_seconds=person.active, rework_seconds=person.rework, wait_seconds=person.wait)
        busy.update(people)
        by_role[role] = counts
    return {
        "by_role": by_role, "reasons": reasons, "additional_effort": effort,
        "additional_person_hours": (effort["active_seconds"] + effort["rework_seconds"]) / 3600,
        "by_concept": Counter("hold" if "hold" in states else "pending" if "pending" in states else "recorded"
                              for states in by_concept.values()),
    }


def run(directory: Path, repo: Path, action: str, name: str, base: str, result: str, authors: list[str], *,
        archive: Path | None = None, expect: str | None = None) -> dict:
    prepare = action == "prepare"
    if action not in {"prepare", "check"} or (prepare and (archive is not None or expect is not None)):
        raise ValueError("use --archive and --expect only with check")
    refs = commits(repo, base, result)
    doc, reserved = manifest(directory, repo, refs, authors)
    raw = evidence.encode(doc)
    checksum = evidence.digest(raw)
    tasks = assignments(doc, checksum)
    if refs != commits(repo, base, result):
        raise ValueError("revision changed while reading the namespace")
    folder = releases.private_folder(directory, name, create=prepare)
    path = folder / "manifest.json"
    summary = {
        "scope": SCOPE, "manifest_sha256": checksum, "affected_concepts": len(doc["affected"]),
        "structurally_changed": len(doc["comparison"]["changes"]),
        "checks": {r: len(t) for r, t in tasks.items()},
    }
    if "integration" in doc:
        summary["integration"] = {k: len(doc["integration"][k]) for k in (
            "different_from_proposal", "unchanged_from_target",
        )}
    if prepare:
        with path.open("xb") as stream:
            stream.write(raw)
        for role, rows in tasks.items():
            forms.write(folder / f"{role}.tsv", FIXED + RESPONSE, rows)
        return summary
    inputs = [path, *(folder / f"{role}.tsv" for role in ROLES)]
    fingerprint = forms.fingerprint(folder, inputs)
    if releases.digest(path) != checksum or (expect is not None and expect != fingerprint):
        raise ValueError("revision, contributors, manifest or frozen review changed")
    reserved.update(releases.digest(p) for p in inputs)
    assessments = assess(folder, tasks, doc, evidence.Archive(archive, reserved))
    if fingerprint != forms.fingerprint(folder, inputs) or refs != commits(repo, base, result):
        raise ValueError("inputs changed during review")
    return {**summary, "inputs_sha256": fingerprint, **assessments}


def register(commands) -> None:
    cmd = commands.add_parser("revision", help="Rehearse independent checks of a final Git revision")
    cmd.add_argument("action", choices=("prepare", "check"))
    cmd.add_argument("name", help="Private review directory name")
    cmd.add_argument("base", help="Earlier profile 1 commit, first parent for a merge")
    cmd.add_argument("result", help="Exact integrated Git revision, usually HEAD")
    cmd.add_argument("--author", action="append", required=True, help="Contributor alias, repeat for each person")
    cmd.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2], help="Local Git repository")
    cmd.add_argument("--archive", type=Path, help="Private read-only directory of signed reviews named by SHA-256")
    cmd.add_argument("--expect", help="Independently retained inputs_sha256 for a frozen round")
    cmd.set_defaults(run=lambda a: run(releases.workspace(), a.repo.expanduser(), a.action, a.name, a.base, a.result,
                                       a.author, archive=a.archive.expanduser() if a.archive else None, expect=a.expect))
