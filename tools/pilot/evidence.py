# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1/R12: match archived authorship and rights statements to exact sampled fields."""

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import date
from pathlib import Path

from . import forms, investigations_history, releases, review, sources

STATEMENT = ("purpose", "issuer", "issued", "scope_sha256", "applies_to", "url", "statement_sha256")
FIXED = ("key", "description_sha256", "scope_sha256")
DECISION = ("person", "reviewed", "decision", "reason", "authorship_sha256", "rights_sha256")
RESPONSE = (*DECISION, "review_sha256", "active_seconds", "rework_seconds", "wait_seconds")
PURPOSES = ("authorship", "rights")
HOLDS = {"authorship", "rights", "third_party", "exceptions", "uncertain"}
LIMIT = 4 * 1024 * 1024
MAX_ROWS = 1_000
MAX_RECORD = 64 * 1024
SCOPE = "Private evidence inventory only. No verification of authority, clinical judgement, adoption or assignment."


def encode(item: dict) -> bytes:
    return (json.dumps(item, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def day(value: str) -> date:
    try:
        result = date.fromisoformat(value)
    except ValueError:
        raise ValueError("use an actual date in YYYY-MM-DD format") from None
    if value != result.isoformat() or result > releases.today():
        raise ValueError("use an actual date in YYYY-MM-DD format")
    return result


def source_checks(directory: Path, name: str, subset: list[sources.Candidate], retrieved: str) -> tuple[str, dict, dict]:
    """Check release dates and locate any historical external wording annotations."""
    earliest = sources.release_date(name)
    if day(retrieved) < sources.review_from(name):
        raise ValueError("retrieval predates this source")
    notices = defaultdict(dict)
    extra = {}
    if name == "NCIT":
        assets = {asset: asset.checked(directory) for _, asset in releases.NCIT_SERIES.values()}
        extra = {a.filename: a.sha256 for a in assets}
        tracked = {c.source_id: c.description for c in subset}
        series, excluded = investigations_history.read_ncit(assets, tracked)
        if (max(series) != earliest
                or any(k not in series[earliest] or series[earliest][k].name != text for k, text in tracked.items())):
            raise ValueError("NCI selection differs from the current release")
        for edition, entries in excluded.items():
            for code, entry in entries.items():
                if entry.same_text_elements:
                    notices[code][edition] = list(entry.same_text_elements)
    return earliest, extra, dict(notices)


def scopes(directory: Path, original: Path, selected: list[sources.Candidate]) -> dict:
    """No clinical wording in the new files. Keep each source and language separate."""
    manifest = releases.regular(original / "manifest.json").read_bytes()
    retrieved = json.loads(manifest)["retrieved"]
    packets = {}
    for name in sorted({c.source for c in selected}):
        source = sources.ALL_SOURCES[name]
        subset = [c for c in selected if c.source == name]
        earliest, extra, notices = source_checks(directory, name, subset, retrieved)
        packets[name] = {
            "schema": 1, "scope": SCOPE, "source": name, "release": asdict(source), "earliest": earliest,
            "retrieved": retrieved, "review_manifest_sha256": digest(manifest), "additional_checks": extra,
            "rows": [{
                "key": c.key, "description_sha256": digest(c.description.encode()), "atom": c.atom, "kind": c.kind,
                "earlier_external_wording_annotations": notices.get(c.source_id, {}),
            } for c in subset],
        }
    return packets


class Archive:
    """Read digest-named files only. Check structured declarations without interpreting supporting notes."""

    def __init__(self, root: Path | None, reserved: set[str]):
        self.root = root
        self.used = set(reserved)
        self.documents = {}

    def _verified(self, value: str, limit: int | None) -> Path:
        if self.root is None or self.root.is_symlink() or not self.root.is_dir():
            raise ValueError("provide the independent evidence directory with --archive")
        path = self.root / value
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError("missing, empty or changed evidence document")
        if limit is not None and path.stat().st_size > limit:
            raise ValueError("oversized review record")
        if releases.digest(path) != value:
            raise ValueError("missing, empty or changed evidence document")
        return path

    def check(self, value: str, *, limit: int | None = None) -> Path:
        forms.check_digest(value)
        if value in self.used:
            raise ValueError("use distinct original documents for statements and signed reviews")
        path = self._verified(value, limit)
        self.used.add(value)
        self.documents[value] = limit
        return path

    def record(self, value: str, fields: tuple[str, ...], *, dated: bool = False,
               citations: tuple[tuple[str, ...], ...] | None = None) -> date | None:
        """Require exact tab-separated header and citation lines, then private supporting notes."""
        path = self.check(value, limit=MAX_RECORD)
        with path.open("rb") as stream:
            raw = stream.read(MAX_RECORD + 1)
        if len(raw) > MAX_RECORD or digest(raw) != value:
            raise ValueError("oversized or changed review record")
        header, _, notes = raw.decode("utf-8").partition("\n")
        when = None
        if dated:
            header, _, stamp = header.rpartition("\t")
            when = day(stamp)
        if citations is not None:
            # End the citation block with an empty line, even when a hold cites nothing.
            block = "".join("\t".join(row) + "\n" for row in citations) + "\n"
            if not notes.startswith(block):
                raise ValueError("review record must identify the exact cited statements")
            notes = notes[len(block):]
        if (header != "\t".join(fields) or "\x00" in notes
                or not any(c.isprintable() and not c.isspace() for c in notes)):
            raise ValueError("review record needs the exact assignment, decision and supporting notes")
        return when

    def recheck(self) -> None:
        for value, limit in self.documents.items():
            self._verified(value, limit)


def individual_keys(packet: dict) -> set[str]:
    return {r["key"] for r in packet["rows"] if r["earlier_external_wording_annotations"]}


def statement_keys(applies_to: str, known: frozenset[str], ordinary: frozenset[str]) -> frozenset[str]:
    """A field or list cannot replace a statement for an individual exception."""
    if applies_to == "field":
        return ordinary
    if applies_to in known:
        return frozenset((applies_to,))
    if applies_to.startswith("keys:"):
        keys = applies_to.removeprefix("keys:").split(",")
        if len(keys) >= 2 and keys == sorted(set(keys)) and known.issuperset(keys):
            return ordinary.intersection(keys)
    raise ValueError("expected field, an exact key or a sorted list of distinct keys in this source selection")


def statements(folder: Path, packets: dict, archive: Archive) -> dict:
    by_digest = {digest(encode(p)): p for p in packets.values()}
    known = {d: frozenset(r["key"] for r in p["rows"]) for d, p in by_digest.items()}
    ordinary = {d: known[d] - individual_keys(p) for d, p in by_digest.items()}
    records = {}
    for n, row in enumerate(forms.read(folder / "statements.tsv", STATEMENT, limit=LIMIT), 2):
        try:
            scope = row["scope_sha256"]
            packet = by_digest.get(scope)
            if not packet or row["purpose"] not in {*PURPOSES, "both"}:
                raise ValueError("unknown scope or invalid purpose")
            keys = statement_keys(row["applies_to"], known[scope], ordinary[scope])
            forms.alias(row["issuer"])
            if day(row["issued"]) < sources.review_from(packet["source"]):
                raise ValueError("statement predates the source")
            review.evidence(row["url"])
            archive.check(row["statement_sha256"])
            records[row["statement_sha256"]] = row | {"keys": keys}
        except ValueError as exc:
            raise ValueError(f"statements.tsv:{n}: {exc}") from exc
    return records


def registered_purposes(packets: dict, records: dict) -> dict:
    """Count distinct keys with documents on file, independently of the review outcomes."""
    covered = {purpose: set() for purpose in PURPOSES}
    for record in records.values():
        for purpose in PURPOSES:
            if record["purpose"] in {purpose, "both"}:
                covered[purpose].update(record["keys"])
    result = {}
    for prefix, packet in packets.items():
        keys = {r["key"] for r in packet["rows"]}
        authorship = keys & covered["authorship"]
        rights = keys & covered["rights"]
        result[prefix] = {
            "both": len(authorship & rights), "authorship_only": len(authorship - rights),
            "rights_only": len(rights - authorship), "neither": len(keys - authorship - rights),
        }
    return result


def check_row(row: dict, records: dict, archive: Archive, retrieved: date,
              batch: str, unavailable: set[str]) -> tuple[dict, review.Assessment | None]:
    if not any(row[f] for f in RESPONSE):
        return {}, None
    decision, reason = row["decision"], row["reason"]
    if not ((decision == "hold" and reason in HOLDS) or (decision == "recorded" and reason == "checked")):
        raise ValueError("expected recorded/checked or a hold reason")
    signed = day(row["reviewed"])
    entry = review.timed(row, decision, reason)
    if signed < retrieved:
        raise ValueError("review predates retrieval")
    if entry.person in unavailable:
        raise ValueError("keep evidence reviewers separate from issuers and clinical reviewers across the batch")
    links = {}
    cited = {}
    for purpose in PURPOSES:
        reference = row[purpose + "_sha256"]
        if not reference and decision == "hold":
            continue
        record = records.get(reference)
        if not record or record["purpose"] not in {purpose, "both"} or record["scope_sha256"] != row["scope_sha256"]:
            raise ValueError("missing statement or wrong purpose or source")
        if day(record["issued"]) > signed:
            raise ValueError("review predates statement")
        if row["key"] not in record["keys"]:
            raise ValueError("statement does not cover this row; exceptions require individual evidence")
        links[purpose] = record["url"]
        cited[reference] = tuple(record[k] for k in STATEMENT)
    # Bind how each document was applied, including its issuer, scope and public reference.
    archive.record(row["review_sha256"], ("source", batch, *(row[k] for k in FIXED + DECISION)),
                   citations=tuple(cited.values()))
    return links, entry


def run(directory: Path, action: str, queue: str, batch: str, pool: str, *,
        archive: Path | None = None, expect: str | None = None) -> dict:
    prepare = action == "prepare"
    if action not in {"prepare", "check"} or (prepare and (archive is not None or expect is not None)):
        raise ValueError("use --archive and --expect only when checking a batch")
    if batch == queue:
        raise ValueError("use a separate evidence batch")
    original = releases.private_folder(directory, queue, create=False)
    # Keep the existing inventory fingerprints. The exact trace is derived from
    # the pinned queue and checked separately before and after processing.
    originals = [original / f for f in ("manifest.json", "candidates.jsonl", *review.FORMS)]
    before = forms.Frozen(directory, originals)
    candidates = sources.harvest(directory, pool)
    selected = review.verified(original, candidates)
    if len(selected) > MAX_ROWS:
        raise ValueError("use a bounded sample of at most 1,000 rows")
    packets = scopes(directory, original, selected)
    before.check()
    review.verified_trace(original, selected)
    fixed, scopes_by_path = [], {}
    folder = releases.private_folder(directory, batch, create=prepare)
    for prefix, packet in packets.items():
        path = folder / f"{prefix.lower()}.json"
        raw = encode(packet)
        if prepare:
            with path.open("xb") as stream:
                stream.write(raw)
        checksum = digest(raw)
        if releases.digest(releases.regular(path)) != checksum:
            raise ValueError("source scope differs from the verified projection")
        scopes_by_path[path] = checksum
        for item in packet["rows"]:
            fixed.append({"key": item["key"], "description_sha256": item["description_sha256"],
                          "scope_sha256": checksum})
    summary = {
        "scope": SCOPE, "sampled": len(selected),
        "individual_statements_required": sum(len(individual_keys(p)) for p in packets.values()),
        "by_source": {s: len(packet["rows"]) for s, packet in packets.items()},
        "public_domain_question_open": sum(c.source == "RXNORM" for c in selected),
    }
    checks = folder / "checks.tsv"
    if prepare:
        forms.write(folder / "statements.tsv", STATEMENT, [])
        forms.write(checks, FIXED + RESPONSE, fixed)
        return summary

    inputs = forms.Frozen(directory, [*scopes_by_path, folder / "statements.tsv", checks, *originals], expect)
    verified = {str(p.relative_to(directory)): checksum for p, checksum in scopes_by_path.items()}
    if not (before.checksums | verified).items() <= inputs.checksums.items():
        raise ValueError("source review or scope changed during the check")
    reserved = set(inputs.checksums.values()) | {row["description_sha256"] for row in fixed}
    reserved.add(releases.digest(original / "trace-first.txt"))
    reserved.update(a.sha256 for assets in releases.GROUPS.values() for a in assets)
    docs = Archive(archive, reserved)
    records = statements(folder, packets, docs)
    votes = review.assessments(original, selected, candidates)
    issuers = {r["issuer"] for r in records.values()}
    clinicians = {v.person for group in votes.values() for v in group.values()}
    if issuers & clinicians:
        raise ValueError("use separate issuers and clinical reviewers across the batch")
    unavailable = clinicians | issuers
    states, reasons, proposals, effort = Counter(), Counter(), Counter(), Counter()
    by_source = defaultdict(Counter)
    for i, row in enumerate(forms.matched(checks, FIXED + RESPONSE, fixed, limit=LIMIT), 2):
        key = row["key"]
        prefix = key.partition(":")[0]
        try:
            review.resolve(votes[key])
            links, entry = check_row(row, records, docs, day(packets[prefix]["retrieved"]), batch, unavailable)
        except ValueError as exc:
            raise ValueError(f"checks.tsv:{i}: {exc}") from exc
        state = entry.decision if entry else "pending"
        states[state] += 1
        by_source[prefix][state] += 1
        if entry:
            reasons[entry.reason] += 1
            effort.update(active_seconds=entry.active, rework_seconds=entry.rework, wait_seconds=entry.wait)
        for vote in votes[key].values():
            if vote.decision == "propose":
                if state != "recorded":
                    proposals["without_record"] += 1
                elif (vote.authorship_url, vote.rights_url) != (links["authorship"], links["rights"]):
                    proposals["different_references"] += 1
                else:
                    proposals["same_references"] += 1
    docs.recheck()
    inputs.check()
    review.verified_trace(original, selected)
    return {
        **summary, "inputs_sha256": inputs.sha256, "statements": len(records), "states": states,
        "registered_purposes_by_source": registered_purposes(packets, records),
        "states_by_source": dict(by_source), "reasons": reasons, "additional_effort": effort,
        "additional_person_hours": (effort["active_seconds"] + effort["rework_seconds"]) / 3600,
        "individual_propose_votes": proposals,
    }


def register(commands) -> None:
    cmd = commands.add_parser("evidence", help="Inventory authorship and rights records for a private review")
    cmd.add_argument("action", choices=("prepare", "check"))
    cmd.add_argument("queue", help="Existing private review name")
    cmd.add_argument("batch", help="Separate private evidence batch name")
    cmd.add_argument("--pool", choices=sources.POOLS, default="initial")
    cmd.add_argument("--archive", type=Path, help="Read-only directory of digest-named evidence documents")
    cmd.add_argument("--expect", help="Independently retained inputs_sha256 from a previous check")
    cmd.set_defaults(run=lambda args: run(releases.workspace(), args.action, args.queue, args.batch, args.pool,
                                           archive=args.archive.expanduser() if args.archive else None,
                                           expect=args.expect))
