# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Disposable non-clinical examples. None is a signed human contribution."""

import hashlib
from pathlib import Path

from tools.pilot import authoring, forms


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def replace(path, fields, rows):
    path.unlink()
    forms.write(path, fields, rows)


class Drafts:
    def __init__(self, root: Path):
        self.root = root
        self.archive = root / "archive"
        self.archive.mkdir(mode=0o700)
        self.brief = self.store(["brief", "en-GB", "2025-02-01"])

    def store(self, fields, notes=b"Private fixture notes\n"):
        raw = "\t".join(fields).encode() + b"\n" + notes
        (self.archive / sha(raw)).write_bytes(raw)
        return sha(raw)

    def submit(self, name, values, *, writer="writer", brief=None, alter=None, freeze=True):
        authoring.run(self.root, "init", name, count=len(values))
        folder = self.root / name
        digest = self.brief if brief is None else brief
        replace(folder / "brief.tsv", authoring.BRIEF, [
            {"slots": len(values), "language": "en-GB", "brief_sha256": digest}
        ])
        rows = forms.read(folder / "authors.tsv", authoring.AUTHOR)
        for row, value in zip(rows, values, strict=True):
            key = row["draft"]
            row.update(person=writer, setting="gp", domain="other", nation="Wales", date="2025-02-02",
                       status="withdrawn", active_seconds="300", rework_seconds="60", wait_seconds="3000")
            if value is None:
                continue
            raw = f"{value}\r\nPrivate description note for {key}\r\n".encode()
            (folder / "text" / f"{key}.txt").write_bytes(raw)
            fields = ["original", name, digest, key, "en-GB", writer, "2025-02-02", "gp", "other", "Wales",
                      sha(raw), "CC-BY-4.0"]
            if alter:
                fields[alter[0]] = alter[1]
            row.update(status="original", draft_sha256=sha(raw), evidence_sha256=self.store(fields))
        replace(folder / "authors.tsv", authoring.AUTHOR, rows)
        if freeze:
            authoring.run(self.root, "freeze", name)
        return rows

    def votes(self, name, role, *, person=None, index=None, stamp="2025-02-03", decision="propose", reason="distinct",
              record=None, alter=None):
        path = self.root / name / "panel" / (role + ".tsv")
        fields = authoring.FIXED + authoring.RESPONSE
        rows = forms.read(path, fields, limit=authoring.LIMIT)
        for i, row in enumerate(rows):
            if index is not None and i != index:
                continue
            alias = person or "member-" + role
            header = ["panel", row["manifest_sha256"], row["draft"], role, alias, decision, reason, stamp]
            if alter:
                header[alter[0]] = alter[1]
            row.update(person=alias, decision=decision, reason=reason, evidence_sha256=record or self.store(header),
                       active_seconds="120", rework_seconds="15", wait_seconds="21600")
        replace(path, fields, rows)
        return rows

    def complete(self, name, values, **kwargs):
        self.submit(name, values, **kwargs)
        for role in ("reviewer-a", "reviewer-b"):
            self.votes(name, role)
