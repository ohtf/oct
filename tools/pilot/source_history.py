# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1: locate changes hidden between a few published snapshots. No adoption path."""

import json
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict
from datetime import date
from pathlib import Path

from . import doid_editor, evidence, forms, investigations, releases, review, source_files, source_git, sources, triage

SCOPE = "First-parent observations only. No finding of human authorship, rights, clinical continuity or approval."
Names = dict[str, str]
Editors = dict[str, tuple[str, ...]]


def observations(repo: Path, series: source_git.Series):
    for info, raw in source_git.snapshots(repo, series):
        if series.source == "DOID" and info["path"].endswith(".owl"):
            yield info, doid_editor.read(info, raw)
        else:
            yield info, source_files.read(repo, series.source, info, raw)


def status(row: source_files.Entry | None, name: str) -> str:
    if row is None:
        return "absent"
    if row.state != "active":
        return row.state
    return "match" if row.name == name else "different"


def locate(record: list, ordinal: int, row: source_files.Entry | None, state: str,
           conflicts: list[int], editors: tuple[str, ...] | None) -> None:
    """Store the endpoints of each run, ignoring position changes within it."""
    position = {"snapshot": ordinal, "position": row.position if row else None,
                "creator_line": row.creator_line if row else None, "conflict_lines": conflicts}
    signature = (state, row.name if row else None, row.editors if row else None,
                 bool(position["creator_line"]), bool(conflicts))
    if record and record[-1][0] == signature:
        record[-1][1]["last"] = position
        return
    run = {"state": state, "first": position, "last": position}
    if row and row.name is not None:
        run["name_sha256"] = evidence.digest(row.name.encode())
        if editors is not None:
            run.update(editor_literals=len(row.editors), same_editor_text=row.editors == editors)
    record.append((signature, run))


def compare(series: source_git.Series, files: Iterable[tuple[dict, source_files.File | None]], names: Names,
            editors: Editors, sample: set[str]) -> tuple[dict, list[dict], list[dict]]:
    if (not names or not sample <= names.keys()
            or (series.source == "OBI" and editors.keys() != names.keys())):
        raise ValueError("missing current source names, editor evidence or sample keys")
    ledger, traces = [], {k: [] for k in sorted(sample)}
    first, previous, lost = {}, {}, Counter()
    ever_inactive, conflicts, creators, anchored_creators = set(), set(), set(), set()
    affected_matches, earlier_editors = set(), set()
    throughout, with_editors = set(names), set(names)
    anchored, between, between_editors = set(names), set(names), set(names)
    count_from_anchor = 0
    gaps = 0
    breaks = []
    disease_editor = series.source == "DOID" and series.paths == ("src/ontology/doid-edit.owl",)
    for ordinal, (info, file) in enumerate(files, 1):
        anchor = info["sha256"] in series.anchors
        if file is None:
            if not disease_editor or anchor or not ledger or not info.get("conflict_blocks"):
                raise ValueError("unexpected unreadable source snapshot")
            gaps += 1
            for trace in traces.values():
                locate(trace, ordinal, None, "unreadable", [], None)
            ledger.append({**info, "anchor": False, "matches": None, "creator_markers_on_matches": None,
                           "conflicting_lines": None, "licence": None, "version": None})
            continue
        entries = file.entries
        after_gap = bool(ledger and ledger[-1]["matches"] is None)
        matching, unchanged, marked = set(), set(), set()
        conflicts.update(file.conflicts)
        for code, name in names.items():
            row = entries.get(code)
            state = status(row, name)
            if code in traces:
                locate(traces[code], ordinal, row, state, file.conflicts.get(code, []), editors.get(code))
            if state == "inactive":
                ever_inactive.add(code)
            if state == "match":
                matching.add(code)
                if code in file.conflicts:
                    affected_matches.add(code)
                if code not in first:
                    first[code] = (ordinal, "unreadable" if after_gap else previous.get(code, "start"))
                if row.creator_line is not None:
                    marked.add(code)
                if editors:
                    if row.editors == editors[code]:
                        unchanged.add(code)
                    else:
                        earlier_editors.add(code)
            elif previous.get(code) == "match":
                lost[code] += 1
                breaks.append((code, state))
            previous[code] = state
        creators.update(marked)
        throughout &= matching
        with_editors &= unchanged
        if anchor:
            anchored &= matching
            anchored_creators.update(marked)
        if count_from_anchor or anchor:
            count_from_anchor += 1
            between &= matching
            between_editors &= unchanged
        ledger.append({**info, "licence": file.licence, "version": file.version, "anchor": anchor,
                       "matches": len(matching), "creator_markers_on_matches": len(marked),
                       "conflicting_lines": len({n for lines in file.conflicts.values() for n in lines})})
    if (not ledger or file is None or matching != names.keys() or (editors and unchanged != names.keys())
            or (not editors and {k for k, r in entries.items() if r.state == "active"} != names.keys())
            or file.conflicts):
        raise ValueError("final file differs from the current selection")

    def counts(keys: set[str]) -> dict:
        later = [ledger[first[k][0] - 1] for k in sorted(keys) if first[k][0] > 1]
        prs = [x["pull_request_number"] for x in later if "pull_request_number" in x and x["same_as_proposal"]]
        result = {
            "current": len(keys),
            "first_match_by_previous_state": dict(sorted(Counter(first[k][1] for k in keys).items())),
            "first_match_by_licence": dict(sorted(Counter(ledger[first[k][0] - 1]["licence"] for k in keys).items())),
            "later_first_matches": len(later),
            "later_first_with_matching_proposal_and_number": len(prs),
            "distinct_proposal_numbers": len(set(prs)),
            "later_first_with_other_message_number": sum(bool(x["other_message_numbers"]) for x in later),
            "matched_throughout": len(keys & throughout), "ever_inactive": len(keys & ever_inactive),
            "lost_and_returned": len(keys & lost.keys()), "interruptions": sum(lost[k] for k in keys),
            "affected_by_identifier_conflict": len(keys & conflicts),
            "matched_despite_another_conflicting_assertion": len(keys & affected_matches),
        }
        if editors:
            result["matched_throughout_with_same_editor_text"] = len(keys & with_editors)
            result["different_editor_text_on_matching_name"] = len(keys & earlier_editors)
        else:
            result.update(creator_on_matching_name=len(keys & creators), creator_on_current_name_now=len(keys & marked))
        if len(series.anchors) > 1:
            result.update(matched_at_anchors=len(keys & anchored), matched_from_first_anchor=len(keys & between),
                          interrupted_between_anchors=len(keys & (anchored - between)))
            if editors:
                result["same_editor_text_from_first_anchor"] = len(keys & between_editors)
            else:
                result["creator_outside_anchors_only"] = len(keys & (creators - anchored_creators))
        if disease_editor:
            result["matched_across_readable_files"] = result.pop("matched_throughout")
            result["interrupted_identifiers"] = result.pop("lost_and_returned")
            result["interruptions_by_state"] = dict(sorted(Counter(s for k, s in breaks if k in keys).items()))
            result["flagged_assertions_or_references"] = result.pop("affected_by_identifier_conflict")
        return result

    result = {
        "snapshots": len(ledger), "bytes": sum(x["bytes"] for x in ledger),
        "distinct_files": len({x["sha256"] for x in ledger}),
        "licences": Counter(x["licence"] for x in ledger if x["licence"]),
        "versions": len({x["version"] for x in ledger if x["version"]}),
        "merges": sum("proposal" in x for x in ledger),
        "same_file_as_proposed": sum(x.get("same_as_proposal", False) for x in ledger),
        "snapshots_with_identifier_conflicts": sum(bool(x["conflicting_lines"]) for x in ledger),
        "conflicting_lines": sum(x["conflicting_lines"] or 0 for x in ledger),
        "anchors": len(series.anchors), "snapshots_from_first_anchor": count_from_anchor,
        "population": counts(set(names)),
    }
    if disease_editor:
        issues = Counter()
        for item in ledger:
            issues.update(item.get("issues", {}))
        result.update(quarantined=gaps, compared=len(ledger) - gaps,
                      syntax=Counter(x["syntax"] for x in ledger if x.get("syntax")),
                      issues=dict(sorted(issues.items())),
                      snapshots_with_flags=result.pop("snapshots_with_identifier_conflicts"),
                      flagged_locations=result.pop("conflicting_lines"))
    if sample:
        result["sample"] = counts(sample)
    rows = [{"key": series.source + ":" + code, "state": "needs_human_review",
             "current_sha256": evidence.digest(names[code].encode()), "first_match": first[code][0],
             "runs": [run for _, run in trace]} for code, trace in traces.items()]
    return result, ledger, rows


def analyse(directory: Path, name: str, repo: Path, queue: str | None = None, *, route: str | None = None,
            check: str | None = None, retrieved: date | None = None, expect: str | None = None) -> dict:
    series = source_git.SERIES[name]
    prefix = series.source
    source = sources.ALL_SOURCES[prefix]
    saving = route is not None or check is not None
    if ((route is not None and check is not None) or saving != (retrieved is not None)
            or (saving and not queue) or (expect is not None and check is None)):
        raise ValueError("use --route or --check with a review and --retrieved; --expect requires --check")
    released = date.fromisoformat(source.release.removeprefix("v"))
    committed = date.fromisoformat(source_git.metadata(repo, series.release)[0])
    if retrieved and not max(released, committed) <= retrieved <= date.today():
        raise ValueError("use an actual download date on or after the release")
    editors = {}
    if prefix == "OBI":
        records = investigations.obi_records(source.asset.checked(directory), source.edits.checked(directory))
        names = {k: v.name for k, v in records.items()}
        editors = {k: v.editors for k, v in records.items()}
    else:
        names = sources.obo_names(source.asset.checked(directory), prefix)
    sample = set()
    if queue is not None:
        folder = releases.private_folder(directory, queue, create=False)
        inputs = [folder / f for f in ("manifest.json", "candidates.jsonl")]
        before = forms.fingerprint(folder, inputs)
        pool = "investigations" if prefix == "OBI" else "initial"
        selected = review.verified(folder, sources.harvest(directory, pool))
        if evidence.day(json.loads(inputs[0].read_bytes())["retrieved"]) < max(released, committed):
            raise ValueError("review retrieval predates the release")
        sample = {c.source_id for c in selected if c.source == prefix}
        if (not sample or len(selected) > 1000 or
                any(c.description != names.get(c.source_id) for c in selected if c.source == prefix)):
            raise ValueError("expected a matching source sample within a review of at most 1,000 candidates")

    summary, ledger, rows = compare(series, observations(repo, series), names, editors, sample)
    result = {"scope": SCOPE, "series": name, "pins": asdict(series), "release_committed": committed.isoformat(),
              "source": asdict(source), **summary}
    if queue is not None:
        if forms.fingerprint(folder, inputs) != before:
            raise ValueError("review changed during comparison")
        review.verified_trace(folder, selected)
    if not saving:
        return result
    if retrieved.isoformat() < max(x["committed"] for x in ledger):
        raise ValueError("retrieval predates a source revision")
    files = {"snapshots.jsonl": b"".join(map(triage.json_line, ledger)),
             "history.jsonl": b"".join(map(triage.json_line, rows))}
    meta = {"schema": 1, **result, "retrieved": retrieved.isoformat(), "review_inputs_sha256": before,
            "files": {k: evidence.digest(data) for k, data in files.items()}}
    files["manifest.json"] = evidence.encode(meta)
    digest = evidence.digest(files["manifest.json"])
    if expect is not None and expect != digest:
        raise ValueError("history differs from the independently retained manifest")
    dest = releases.private_folder(folder, route if route is not None else check, create=route is not None)
    if check is not None and {p.name for p in dest.iterdir()} != files.keys():
        raise ValueError("unexpected private history files")
    for filename, data in files.items():
        if route is not None:
            with (dest / filename).open("xb") as stream:
                stream.write(data)
        elif releases.digest(releases.regular(dest / filename)) != evidence.digest(data):
            raise ValueError("private history changed")
    return {**result, "manifest_sha256": digest}


def register(commands) -> None:
    cmd = commands.add_parser("source-history", help="Locate additions, interruptions and evidence in local source Git")
    cmd.add_argument("series", choices=source_git.SERIES)
    cmd.add_argument("repo", type=Path, help="Local repository for this source, including the pinned release")
    cmd.add_argument("queue", nargs="?", help="Existing review for this source pool")
    mode = cmd.add_mutually_exclusive_group()
    mode.add_argument("--route", help="New private directory inside the review")
    mode.add_argument("--check", help="Reproduce this private history in memory and check its bytes")
    cmd.add_argument("--retrieved", type=evidence.day, help="Actual retrieval date of the Git objects, YYYY-MM-DD")
    cmd.add_argument("--expect", help="Independently retained manifest_sha256 for --check")
    cmd.set_defaults(run=lambda a: analyse(releases.workspace(), a.series, a.repo.expanduser(), a.queue,
                                           route=a.route, check=a.check, retrieved=a.retrieved, expect=a.expect))
