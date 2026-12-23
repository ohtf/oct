# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Prepare private, per-writer packets from a human brief and blank slots. No source lookups."""

import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from . import authoring, evidence, forms, releases

SCOPE = "Private rehearsal only. No authentication, independence finding, clinical approval or permission to issue."
MAX_BATCHES = 100
MAX_SLOTS = 1_000
MAX_PER_WRITER = 125  # The return must fit one signed 64 KiB record, including citations.
MAX_OUTSIDE = 1_000
LEADS = ("commissioner", "auditor", "custodian")
BATCH = ("batch", "slots", "brief_sha256", "brief_form_sha256", "boundary_sha256")
PERSON = ("role", "person", "exposure", "declaration_sha256")
SLOT = ("batch", "draft", "person")
APPROVAL = ("role", "record_sha256")
SESSION = ("person", "packet_sha256", "status", "opened", "closed", "log_sha256", "return_sha256", "access_sha256")
EFFORT = ("person", *authoring.TIME)
INPUTS = ("batches.tsv", "people.tsv", "assignments.tsv")


def batch_info(directory: Path, name: str, boundary: str, *, blank: bool, registered: bool) -> dict:
    # Batch names also become directory names in the writer's ZIP.
    if not re.fullmatch("[a-z][a-z0-9-]{1,47}", name):
        raise ValueError("use an opaque batch slug of 2 to 48 characters starting with a letter")
    folder = releases.private_folder(directory, name, create=False)
    form = folder / "brief.tsv"
    before = releases.digest(releases.regular(form))
    row, = forms.read(form, authoring.BRIEF)
    forms.check_digest(row["brief_sha256"])
    if (row["language"] != "en-GB" or not re.fullmatch("[1-9][0-9]{0,2}", row["slots"])
            or releases.digest(releases.regular(form)) != before):
        raise ValueError("invalid or changed brief form")
    slots = authoring.slots(int(row["slots"]))
    if blank:
        text = releases.private_folder(folder, "text", create=False)
        paths = {text / (slot["draft"] + ".txt") for slot in slots}
        expected = {"brief.tsv", "authors.tsv", "text"}
        if registered:
            expected.add("commission.json")
        if ({p.name for p in folder.iterdir()} != expected
                or set(text.iterdir()) != paths or any(releases.regular(p).stat().st_size for p in paths)):
            raise ValueError("commission only blank, unreviewed batches")
        for entry in forms.matched(folder / "authors.tsv", authoring.AUTHOR, slots, limit=authoring.LIMIT):
            if any(entry[f] for f in authoring.AUTHOR[1:]):
                raise ValueError("commission only blank author forms")
    return {"batch": name, "slots": row["slots"], "brief_sha256": row["brief_sha256"],
            "brief_form_sha256": before, "boundary_sha256": boundary}


def scope(directory: Path, names: list[str], boundary: str, *, blank: bool,
          registered: bool = True) -> tuple[list[dict], list[dict]]:
    forms.check_digest(boundary)
    if not 1 <= len(names) <= MAX_BATCHES or len(set(names)) != len(names):
        raise ValueError("supply 1 to 100 distinct original batches")
    batches = [batch_info(directory, n, boundary, blank=blank, registered=registered) for n in sorted(names)]
    if len({b["brief_sha256"] for b in batches}) != 1:
        raise ValueError("use one common human brief for the commission")
    if sum(int(b["slots"]) for b in batches) > MAX_SLOTS:
        raise ValueError("commission at most 1,000 slots in one round")
    return batches, [{"batch": b["batch"], **slot} for b in batches for slot in authoring.slots(int(b["slots"]))]


def registration(folder: Path) -> bytes:
    return evidence.encode({"schema": 1, "room": folder.name,
                            "batches_sha256": releases.digest(releases.regular(folder / "batches.tsv"))})


def initialise(directory: Path, name: str, names: list[str], boundary: str) -> dict:
    batches, slots = scope(directory, names, boundary, blank=True, registered=False)
    folder = releases.private_folder(directory, name, create=True)
    forms.write(folder / "batches.tsv", BATCH, batches)
    forms.write(folder / "people.tsv", PERSON, ({"role": r} for r in (*LEADS, "writer")))
    forms.write(folder / "assignments.tsv", SLOT, slots)
    forms.write(folder / "approvals.tsv", APPROVAL, ({"role": r} for r in LEADS))
    marker = registration(folder)
    for batch in batches:
        with (directory / batch["batch"] / "commission.json").open("xb") as stream:
            stream.write(marker)
    check_batches(folder, batches, blank=True)
    return {"scope": SCOPE, "batches": len(batches), "slots": len(slots)}


def roster(folder: Path, boundary: str, brief: str, docs: evidence.Archive) -> tuple[dict, date]:
    people = {}
    leads = {}
    declarations = []
    rows = forms.read(folder / "people.tsv", PERSON, limit=authoring.LIMIT)
    if len(rows) > MAX_OUTSIDE + MAX_SLOTS + len(LEADS):
        raise ValueError("roster exceeds the pilot limit")
    for row in rows:
        person = forms.alias(row["person"])
        role = row["role"]
        if person in people or role not in (*LEADS, "writer", "outside"):
            raise ValueError("use one distinct alias and role per person across the commission and outside teams")
        people[person] = role
        if role == "outside":
            if row["exposure"] or row["declaration_sha256"]:
                raise ValueError("record only an alias for people outside the commission")
            continue
        if role in LEADS:
            if role in leads:
                raise ValueError("use one person per lead role")
            leads[role] = person
        if row["exposure"] not in {"none", "routine"}:
            raise ValueError("hold the commission for specific or uncertain exposure")
        declarations.append(row)
    if set(leads) != set(LEADS):
        raise ValueError("supply a commissioner, auditor and custodian")
    outside = tuple(("outside", p) for p in sorted(people) if people[p] == "outside")
    if len(outside) > MAX_OUTSIDE:
        raise ValueError("at most 1,000 outside aliases fit the signed record")
    start = docs.record(boundary, ("boundary", folder.name, leads["auditor"]), dated=True, citations=outside)
    issued = docs.record(brief, ("brief", "en-GB"), dated=True)
    latest = issued
    for row in declarations:
        when = docs.record(row["declaration_sha256"], (
            "disclosure", folder.name, boundary, row["role"], row["person"], row["exposure"],
        ), dated=True)
        if when < start or (row["role"] in LEADS and when > issued):
            raise ValueError("declare after setting the boundary and before preparing the brief for lead roles")
        latest = max(latest, when)
    return people, latest


def packet(brief: bytes, slots: list[dict]) -> bytes:
    """Construct each member anew. Never copy the working directory or any custodian notes."""
    batches = defaultdict(list)
    for row in slots:
        batches[row["batch"]].append({"draft": row["draft"], "person": row["person"]})
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        def add(path: str, content: bytes) -> None:
            info = ZipInfo(path)  # Fixed timestamp, uncompressed.
            info.create_system = 3
            info.external_attr = 0o100600 << 16
            archive.writestr(info, content)

        add("brief.txt", brief)
        for name, entries in batches.items():
            text = StringIO(newline="")
            writer = csv.DictWriter(text, fieldnames=authoring.AUTHOR, delimiter="\t", lineterminator="\n")
            writer.writeheader()
            writer.writerows(entries)
            add(name + "/authors.tsv", text.getvalue().encode())
            for entry in entries:
                add(f"{name}/text/{entry['draft']}.txt", b"")
    return output.getvalue()


@dataclass
class Plan:
    folder: Path
    inputs: forms.Frozen
    docs: evidence.Archive
    batches: list[dict]
    people: dict[str, str]
    writers: dict[str, list[dict]]
    packets: list[dict]
    latest: date
    manifest: bytes

    def person(self, role: str) -> str:
        return next(person for person, job in self.people.items() if job == role)

    def summary(self) -> dict:
        return {"scope": SCOPE, "batches": len(self.batches), "slots": sum(map(len, self.writers.values())),
                "writers": len(self.writers), "plan_sha256": evidence.digest(self.manifest)}

    def check(self, *, blank: bool) -> None:
        folder = releases.private_folder(self.folder.parent, self.folder.name, create=False)
        packs = releases.private_folder(folder, "packets", create=False)
        expected = {p["file"]: p["packet_sha256"] for p in self.packets}
        expected["plan.json"] = evidence.digest(self.manifest)
        if ({p.name for p in packs.iterdir()} != expected.keys()
                or any(releases.digest(releases.regular(packs / n)) != v for n, v in expected.items())):
            raise ValueError("unexpected or changed writer packets or plan")
        check_batches(folder, self.batches, blank=blank)
        self.inputs.check()
        self.docs.recheck()


def check_batches(folder: Path, batches: list[dict], *, blank: bool) -> list[dict]:
    stop = folder / "hold"
    if stop.exists() or stop.is_symlink():
        raise ValueError("commission on hold: isolate all packets, drafts and subsequent work")
    if not batches:
        raise ValueError("missing batch inventory")
    actual, slots = scope(folder.parent, [r["batch"] for r in batches], batches[0]["boundary_sha256"], blank=blank)
    if batches != actual:
        raise ValueError("batch, brief form or boundary differs from the inventory")
    marker = evidence.digest(registration(folder))
    for batch in batches:
        if releases.digest(releases.regular(folder.parent / batch["batch"] / "commission.json")) != marker:
            raise ValueError("changed commission registration")
    return slots


def prepare(folder: Path, archive: Path, *, create: bool, blank: bool) -> Plan:
    inputs = forms.Frozen(folder, [folder / n for n in INPUTS])
    batches = forms.read(folder / "batches.tsv", BATCH)
    slots = check_batches(folder, batches, blank=blank)
    for path in (folder, *(folder.parent / b["batch"] for b in batches)):
        if archive.resolve().is_relative_to(path.resolve()) or path.resolve().is_relative_to(archive.resolve()):
            raise ValueError("keep the evidence archive separate from commission and batch directories")
    brief = batches[0]["brief_sha256"]
    reserved = set(inputs.checksums.values()) | {b["brief_form_sha256"] for b in batches}
    reserved.update(asset.sha256 for group in releases.GROUPS.values() for asset in group)
    docs = evidence.Archive(archive, reserved)
    people, latest = roster(folder, batches[0]["boundary_sha256"], brief, docs)
    writers = defaultdict(list)
    for row in forms.matched(folder / "assignments.tsv", SLOT, slots):
        writers[row["person"]].append(row)
    if set(writers) != {person for person, role in people.items() if role == "writer"}:
        raise ValueError("assign every slot to a declared writer and use every writer")
    if any(len(entries) > MAX_PER_WRITER for entries in writers.values()):
        raise ValueError("assign at most 125 slots to each writer")
    with releases.regular(archive / brief).open("rb") as stream:
        text = stream.read(evidence.MAX_RECORD + 1)
    if evidence.digest(text) != brief:
        raise ValueError("changed brief")
    packs = releases.private_folder(folder, "packets", create=create)
    packets = []
    for number, person in enumerate(sorted(writers), 1):
        raw = packet(text, writers[person])
        name = f"writer-{number:04}.zip"
        packets.append({"person": person, "file": name, "packet_sha256": evidence.digest(raw)})
        if create:
            with (packs / name).open("xb") as stream:
                stream.write(raw)
    manifest = evidence.encode({"schema": 1, "scope": SCOPE, "room": folder.name,
                                "forms": inputs.checksums, "packets": packets})
    if create:
        with (packs / "plan.json").open("xb") as stream:
            stream.write(manifest)
    plan = Plan(folder, inputs, docs, batches, people, dict(writers), packets, latest, manifest)
    plan.check(blank=blank)
    return plan


@dataclass
class Issue:
    plan: Plan
    approvals: forms.Frozen
    date: date
    manifest: bytes

    @property
    def sha256(self) -> str:
        return evidence.digest(self.manifest)

    def check(self) -> None:
        self.plan.check(blank=False)
        self.approvals.check()
        if releases.digest(releases.regular(self.plan.folder / "issue.json")) != self.sha256:
            raise ValueError("changed issue record")


def issued(folder: Path, archive: Path, *, create: bool, expect: str) -> Issue:
    plan = prepare(folder, archive, create=False, blank=create)
    checksum = evidence.digest(plan.manifest)
    if create and checksum != expect:
        raise ValueError("plan differs from the retained fingerprint")
    path = folder / "approvals.tsv"
    approvals = forms.Frozen(folder, [path])
    earliest = plan.latest
    for row in forms.matched(path, APPROVAL, [{"role": r} for r in LEADS]):
        role = row["role"]
        when = plan.docs.record(row["record_sha256"], (
            "issue", folder.name, checksum, role, plan.person(role),
        ), dated=True)
        if when < earliest:
            raise ValueError("approval predates the brief, disclosures or a preceding approval")
        earliest = when
    manifest = evidence.encode({"schema": 1, "room": folder.name, "plan_sha256": checksum,
                                "approvals_sha256": approvals.checksums[path.name], "issued": earliest.isoformat()})
    issue = Issue(plan, approvals, earliest, manifest)
    if create:
        if any((folder / p).exists() or (folder / p).is_symlink() for p in ("sessions.tsv", "effort.tsv", "issue.json")):
            raise ValueError("preserve existing issue files; use verify to replay")
        plan.check(blank=True)
        approvals.check()
        forms.write(folder / "sessions.tsv", SESSION, (
            {k: packet[k] for k in SESSION[:2]} for packet in plan.packets
        ))
        forms.write(folder / "effort.tsv", EFFORT, (
            {"person": p} for p in sorted(plan.people) if plan.people[p] != "outside"
        ))
        with (folder / "issue.json").open("xb") as stream:
            stream.write(manifest)
    elif issue.sha256 != expect:
        raise ValueError("issue differs from the retained fingerprint")
    issue.check()
    return issue
