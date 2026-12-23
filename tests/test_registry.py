# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Offline examples of the R14 design, deliberately limited to synthetic R13 drafts."""

import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import oct_terminology as oct


FIXTURES = Path(__file__).parent / "conformance"
EXAMPLES = FIXTURES / "registry"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def effective_digest(composition):
    return digest("".join(f"{m['reference']}\t{m['display']}\n" for m in composition["members"]).encode())


def select(available, bounds, excluded):
    """Compare the stable numeric triples in the example, without network resolution."""
    def version(text):
        return tuple(map(int, text.split(".")))

    eligible = (v for v in available if v not in excluded
                and version(bounds["from"]) <= version(v) < version(bounds["before"]))
    return max(eligible, key=version, default=None)


def affected(packages, coordinate):
    reached = {coordinate}
    while parents := {p for p, node in packages.items() if reached.intersection(node["includes"])} - reached:
        reached.update(parents)
    return reached


def decisions(state):
    """New resolution, isolated reproduction and current-use audit, in that order."""
    if state == "current":
        return ["allow"] * 3
    if state == "deprecated":
        return ["warn"] * 3
    if state in {"yanked", "overdue"}:
        return ["exclude", "warn", "block"]
    if state == "recall":
        return ["exclude", "quarantine", "block"]
    if state == "expired-feed":
        return ["stop", "unknown", "block"]
    return ["stop", "stop", "block"]


class RegistryExamples(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((EXAMPLES / "manifest.json").read_bytes())
        self.lock = json.loads((EXAMPLES / "lock.json").read_bytes())
        self.cases = json.loads((EXAMPLES / "cases.json").read_bytes())
        self.package, self.bounds = next(iter(self.manifest["roots"].items()))
        self.source = FIXTURES / "codelists/qualified.codelist"

    def test_new_resolution_and_replay_are_separate(self):
        for case in self.cases["selections"]:
            selected = select(self.cases["root_versions"], self.bounds, case["withdrawn"])
            self.assertEqual(selected, case["expected"])
        self.assertEqual(list(self.lock["roots"]), ["@example/qualified@1.10.0"])

    def test_reproduce_complete_pinned_graph(self):
        result = oct.codelist(self.source)
        root = self.package + "@" + select(self.cases["root_versions"], self.bounds, [])
        pins = {**self.cases["pins"], result["root"]: root}
        self.assertEqual(set(pins), set(result["sources"]))
        packages = {}
        for key, source in result["sources"].items():
            meta = source["metadata"]
            self.assertEqual(meta["id"], key)
            scope, name = pins[key].split("/")
            self.assertIn(scope, self.manifest["allow_scopes"])
            self.assertEqual(name.split("@")[0], key)
            self.assertIn(meta["licence"], self.manifest["allow_licences"])
            self.assertEqual(meta["status"], "draft")
            systems = ({"sct": meta["snomed_release"]} if meta["terminology"] == "SNOMED CT"
                       else meta["terminology"]["releases"])
            self.assertLessEqual(systems.items(), self.manifest["systems"].items())
            raw = self.source.with_name(key + ".codelist").read_bytes()
            self.assertEqual(digest(raw), source["sha256"])
            packages[pins[key]] = {
                "revision": meta["version"],
                "bytes": len(raw),
                "sha256": source["sha256"],
                "includes": [pins[s.removesuffix(".codelist")] for s in meta["includes"]],
            }
        self.assertEqual(self.lock, {
            "profile": self.manifest["profile"],
            "registry": self.manifest["registry"],
            "purpose": "offline-fixture-only",
            "manifest_sha256": digest((EXAMPLES / "manifest.json").read_bytes()),
            "roots": {root: {"members": len(result["members"]), "effective_sha256": effective_digest(result)}},
            "packages": packages,
        })
        self.assertEqual(sum(len(s["pending"]) for s in result["sources"].values()), 2)

    def test_notice_on_shared_dependency_reaches_both_paths(self):
        packages = self.lock["packages"]
        self.assertEqual(affected(packages, self.cases["pins"]["base"]), set(packages))
        self.assertEqual(affected(packages, self.cases["pins"]["left"]),
                         {self.cases["pins"]["left"], self.cases["pins"]["classic"], *self.lock["roots"]})
        for case in self.cases["notice_cases"]:
            self.assertEqual(decisions(case["state"]), case["expected"])
        self.assertEqual(decisions("unknown"), ["stop", "stop", "block"])

    def test_unchanged_parent_does_not_protect_members_or_metadata(self):
        original = oct.codelist(self.source)
        with tempfile.TemporaryDirectory() as tmp:
            folder = shutil.copytree(self.source.parent, Path(tmp) / "lists")
            child = folder / "base.codelist"
            child.write_bytes(child.read_bytes() + b"\n")
            changed = oct.codelist(folder / self.source.name)
            self.assertNotEqual(original["sources"]["base"]["sha256"], changed["sources"]["base"]["sha256"])
            self.assertEqual(effective_digest(original), effective_digest(changed))
            child.write_bytes(child.read_bytes() + b"777777  Synthetic addition\n")
            larger = oct.codelist(folder / self.source.name)
            self.assertEqual(original["sources"]["qualified"], larger["sources"]["qualified"])
            self.assertNotEqual(effective_digest(original), effective_digest(larger))
            self.assertEqual(len(larger["members"]), 7)
