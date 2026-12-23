# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Disposable non-clinical paperwork. No signature, human authorship or actual access is asserted."""

import argparse
import json
from collections import defaultdict
from unittest.mock import patch

from tests.draft_fixtures import Drafts, replace, sha
from tools.pilot import authoring, clean_room, commission, forms, releases


class Commission:
    def __init__(self, drafts: Drafts, name="room", batches=("one", "two"), *, lead="planner", slots=2):
        self.drafts = drafts
        self.name = name
        self.folder = drafts.root / name
        self.batches = batches
        self.slots = slots
        self.leads = {"commissioner": lead, "auditor": "monitor", "custodian": "keeper"}
        self.boundary = drafts.store(["boundary", name, "monitor", "2025-01-20"],
                                     b"outside\tother-team\n\nFictional exclusions\n")
        self.parser = argparse.ArgumentParser()
        clean_room.register(self.parser.add_subparsers(required=True))

    def stage(self, action, *args):
        options = [] if action in {"init", "hold"} else ["--archive", str(self.drafts.archive)]
        name = [] if action == "ready" else [self.name]
        ns = self.parser.parse_args(["clean-room", action, *name, *options, *args])
        with patch.object(releases, "workspace", return_value=self.drafts.root):
            return ns.run(ns)

    def start(self, *, first="writer-one", second="writer-two"):
        args = ["--boundary", self.boundary]
        for name in self.batches:
            authoring.initialise(self.drafts.root, name, self.slots)
            replace(self.drafts.root / name / "brief.tsv", authoring.BRIEF,
                    [{"slots": self.slots, "language": "en-GB", "brief_sha256": self.drafts.brief}])
            args.extend(["--batch", name])
        self.stage("init", *args)
        people = []
        for role, person in (*self.leads.items(), ("writer", first), ("writer", second)):
            exposure = "routine" if person == first else "none"
            day = "2025-02-01" if role == "writer" else "2025-01-25"
            signed = self.drafts.store(["disclosure", self.name, self.boundary, role, person, exposure, day])
            people.append(dict(role=role, person=person, exposure=exposure, declaration_sha256=signed))
        people.append(dict(role="outside", person="other-team"))
        replace(self.folder / "people.tsv", commission.PERSON, people)
        path = self.folder / "assignments.tsv"
        slots = forms.read(path, commission.SLOT)
        for i, row in enumerate(slots):
            row["person"] = first if i % 2 == 0 else second
        replace(path, commission.SLOT, slots)

    def plan(self):
        self.digest = self.stage("plan")["plan_sha256"]
        approvals = []
        for role, who in self.leads.items():
            record = self.drafts.store(["issue", self.name, self.digest, role, who, "2025-02-01"])
            approvals.append({"role": role, "record_sha256": record})
        replace(self.folder / "approvals.tsv", commission.APPROVAL, approvals)

    def issue(self):
        self.issued = self.stage("issue", "--plan", self.digest)["issue_sha256"]
        return self.issued

    def deliver(self, **kwargs):
        self.start(**kwargs)
        self.plan()
        self.issue()

    def returns(self, *, withdrawals=False, log_room=None, first_log=None):
        credits = defaultdict(list)
        assignments = forms.read(self.folder / "assignments.tsv", commission.SLOT)
        for name in sorted(self.batches):
            folder = self.drafts.root / name
            rows = forms.read(folder / "authors.tsv", authoring.AUTHOR)
            for slot, row in zip([s for s in assignments if s["batch"] == name], rows, strict=True):
                who, key = slot["person"], row["draft"]
                row.update(person=who, setting="gp", domain="other", nation="Wales", date="2025-02-02",
                           status="withdrawn", active_seconds="300", rework_seconds="60", wait_seconds="1000")
                if not withdrawals and key == "draft-0001":
                    raw = f"Green box\nPrivate fixture {name}\n".encode()
                    (folder / "text" / (key + ".txt")).write_bytes(raw)
                    declaration = self.drafts.store(["original", name, self.drafts.brief, key, "en-GB", who,
                                                     "2025-02-02", "gp", "other", "Wales", sha(raw), "CC-BY-4.0"])
                    row.update(status="original", draft_sha256=sha(raw), evidence_sha256=declaration)
                credits[who].append("\t".join((name, *(row[k] for k in authoring.AUTHOR))) + "\n")
            replace(folder / "authors.tsv", authoring.AUTHOR, rows)
        path = self.folder / "sessions.tsv"
        sessions = forms.read(path, commission.SESSION)
        for i, row in enumerate(sessions):
            who = row["person"]
            row.update(opened="2025-02-01", closed="2025-02-02", status="complete")
            data = [self.issued, who, row["packet_sha256"], row["opened"], row["closed"]]
            log = first_log if not i and first_log else self.drafts.store(["synthetic-log", log_room or self.name, who])
            notes = ("".join(credits[who]) + "\nFixture return\n").encode()
            sent = self.drafts.store(["return", *data, "2025-02-02"], notes)
            checked = self.drafts.store(["access", *data, log, sent, "keeper", "2025-02-03"])
            row.update(log_sha256=log, return_sha256=sent, access_sha256=checked)
        replace(path, commission.SESSION, sessions)
        path = self.folder / "effort.tsv"
        times = forms.read(path, commission.EFFORT)
        for row in times:
            row.update(active_seconds="110", rework_seconds="10", wait_seconds="900")
        replace(path, commission.EFFORT, times)

    def check(self, *args):
        return self.stage("check", "--issue", self.issued, *args)

    def close(self):
        self.inputs = self.check()["inputs_sha256"]
        self.audit = self.drafts.store(["audit", self.name, self.inputs, "monitor", "recorded", "2025-02-04"])
        self.ref = self.name, self.issued, self.inputs, self.audit
        return self.check("--expect", self.inputs, "--audit", self.audit)

    def panel(self):
        pins = []
        for name in self.batches:
            authoring.run(self.drafts.root, "freeze", name, archive=self.drafts.archive, room=self.ref)
            for role in ("reviewer-a", "reviewer-b"):
                self.drafts.votes(name, role, stamp="2025-02-05")
            pins.append(self.pin(name))
        return pins

    def pin(self, name):
        summary = authoring.run(self.drafts.root, "check", name, archive=self.drafts.archive, room=self.ref)
        return name, summary["inputs_sha256"]

    def edit(self, file: str, fields: tuple, index: int, **changes):
        path = self.folder / file
        rows = forms.read(path, fields)
        rows[index].update(changes)
        replace(path, fields, rows)

    def packets(self):
        return json.loads((self.folder / "packets/plan.json").read_bytes())["packets"]
