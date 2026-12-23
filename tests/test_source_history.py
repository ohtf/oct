# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H1/H2: historical spelling, identifier and evidence checks. Synthetic data only."""

import hashlib
import json
import os
import unittest
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tests.git_fixtures import git
from tools.compare_layouts import git_env
from tools.pilot import obo_history, releases, review, source_files as files, source_git, source_history, sources, triage


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def obo(*rows, year=2023):
    text = (f"format-version: 1.2\ndata-version: releases/{year}-02-01\nontology: symp\n"
            f"property_value: terms:license {obo_history.CC0}\n")
    for code, name, extra in rows:
        text += f"\n[Term]\nid: SYMP:{code}\nname: {name}\n{extra}\n"
    return text.encode()


def editor():
    return "\n".join(f"Prefix({key}:=<{uri}>)" for key, uri in obo_history.PREFIXES.items()) + f"""
Ontology(<http://purl.obolibrary.org/obo/symp.owl>
Annotation(terms:license <{obo_history.CC0}>)
Declaration(Class(obo:SYMP_01))
Declaration(Class(obo:SYMP_2))
AnnotationAssertion(oboInOwl:id obo:SYMP_01 "SYMP:01"^^xsd:string)
AnnotationAssertion(oboInOwl:id obo:SYMP_2 "SYMP:2")
AnnotationAssertion(rdfs:label obo:SYMP_01 "Alpha"@en)
AnnotationAssertion(rdfs:label obo:SYMP_2 "Beta"^^xsd:string)
AnnotationAssertion(oboInOwl:created_by obo:SYMP_01 "Fixture"^^xsd:string)
)
"""


def obi():
    return b"""<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
        xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
        xmlns:owl="http://www.w3.org/2002/07/owl#" xmlns:dc="http://purl.org/dc/terms/"
        xmlns:obo="http://purl.obolibrary.org/obo/">
        <owl:Ontology rdf:about="http://purl.obolibrary.org/obo/obi/dev/obi-edit.owl">
          <dc:license>http://creativecommons.org/licenses/by/4.0/</dc:license>
        </owl:Ontology>
        <owl:Class rdf:about="http://purl.obolibrary.org/obo/OTHER_01"/>
        <owl:Class rdf:about="http://purl.obolibrary.org/obo/OBI_01">
          <rdfs:label xml:lang="en">Alpha</rdfs:label>
          <obo:IAO_0000117>Z</obo:IAO_0000117>
          <obo:IAO_0000117>A</obo:IAO_0000117>
          <obo:IAO_0000117>A</obo:IAO_0000117>
          <obo:IAO_0000117> </obo:IAO_0000117>
          <obo:IAO_0000117 rdf:resource="https://example.org"/>
        </owl:Class>
        <owl:Class rdf:about="http://purl.obolibrary.org/obo/OBI_2"/>
        <owl:Class rdf:about="http://purl.obolibrary.org/obo/OBI_3">
          <owl:deprecated rdf:datatype="http://www.w3.org/2001/XMLSchema#boolean">true</owl:deprecated>
        </owl:Class>
    </rdf:RDF>"""


def info(raw, **extra):
    return {"sha256": sha(raw), "bytes": len(raw), "other_message_numbers": [], **extra}


class ProjectionTests(unittest.TestCase):
    def test_historical_editor_syntax_never_weakens_the_release_check(self):
        text = editor()
        view = files.editor(text, "SYMP")
        self.assertEqual(view.entries, {"01": files.Entry(13, "Alpha", creator_line=15), "2": files.Entry(14, "Beta")})
        self.assertFalse(view.conflicts)
        plain = text.replace("@en", "").replace("^^xsd:string", "")
        self.assertEqual(obo_history.editor_entries(plain, "SYMP")["01"].name_line, 13)
        for form in (text, plain.replace("SYMP:01", "SYMP:1"), plain.replace('"Alpha"', '"Alpha"@en'),
                     plain.replace('"Fixture"', '"Fixture"^^xsd:string')):
            with self.subTest(form=form), self.assertRaises(ValueError):
                obo_history.editor_entries(form, "SYMP")
        bad = text.replace("SYMP:01", "SYMP:2")
        observed = files.editor(bad, "SYMP")
        self.assertEqual(observed.conflicts, {"01": [11], "2": [11]})
        self.assertEqual(observed.entries["01"], files.Entry(11, None, "identifier_mismatch"))
        self.assertEqual(observed.entries["2"], files.Entry(14, "Beta"))
        for old, new in [
            ("@en", "@fr"), ("zero/1.0/", "zero/2.0/"), ("^^xsd:string", "^^xsd:int"),
            ('"Fixture"', '""'), ('created_by obo:SYMP_01', 'created_by obo:SYMP_3'),
            ("obo:SYMP_2))", "obo:SYMP_01))"), ("obo:SYMP_01))", "obo:SYMP_1))"),
            ("AnnotationAssertion(rdfs:label", "AnnotationAssertion(Annotation(test) rdfs:label"),
        ]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                files.editor(text.replace(old, new), "SYMP")

    def test_obo_licensing_versions_and_non_native_keys(self):
        text = obo(("01", "Alpha", "created_by: example"), ("2", "Beta", "is_obsolete: true")).decode()
        path = Path("unused")
        meta = {"path": "symp.obo", "commit": "a" * 40}
        parsed = files.read(path, "SYMP", meta, text.replace("\n", "\r\n").encode())
        self.assertEqual(parsed.entries, {"01": files.Entry(8, "Alpha", creator_line=9),
                                          "2": files.Entry(12, None, "inactive")})
        self.assertEqual(parsed.version, "releases/2023-02-01")
        early = text.replace(f"property_value: terms:license {obo_history.CC0}\n", "")
        self.assertEqual(files.obo(early, "SYMP", "symp.obo", repository_notice=True).licence,
                         "CC0-1.0 (repository)")
        meta["commit"] = min(files.SYMP_NOTICE_ONLY)
        with patch.object(source_git, "blob", return_value=b"unverified"):
            with self.assertRaisesRegex(ValueError, "repository licence"):
                files.read(path, "SYMP", meta, early.encode())
        for changed in (early, text.replace("symp", "other"), text.replace("1.2", "1.0"),
                        text.replace("2023-02-01", "2023-02-30"), text.replace("zero/1.0/", "by/4.0/"),
                        text.replace("SYMP:2", "Other:2"), text.replace("SYMP:2", "SYMP:01")):
            with self.subTest(text=changed), self.assertRaises(ValueError):
                files.obo(changed, "SYMP", "symp.obo")
        older = text.replace("SYMP:", "DOID:").replace("symp", "doid/doid-non-classified.obo").replace(
            "releases/2023-02-01", "doid/releases/2023-02-01/doid-non-classified.obo")
        odd = older.replace("id: DOID:01", "id: http://purl.obolibrary.org/obo/DOID:01")
        observed = files.obo(odd, "DOID", "src/ontology/HumanDO.obo")
        self.assertEqual(observed.conflicts, {"01": [7]})
        self.assertNotIn("01", observed.entries)
        with self.assertRaises(ValueError):
            files.obo(older, "DOID", "src/ontology/doid-base.obo")

    def test_obi_licence_change_and_editor_repeats(self):
        current = obi()
        path = "src/ontology/obi-edit.owl"
        prev = current.replace(b"obi/dev/obi-edit.owl", b"obi.owl").replace(
            b"dc/terms/", b"dc/elements/1.1/").replace(
                b"<dc:license>http://creativecommons.org/licenses/by/4.0/</dc:license>",
                b'<dc:license rdf:resource="http://creativecommons.org/licenses/by/3.0/"/>')
        before = prev.replace(b"<obo:IAO_0000117>A</obo:IAO_0000117>", b"")
        selected = files.obi(current, path)
        self.assertEqual(selected.entries, {"01": files.Entry(3, "Alpha", editors=("A", "A", "Z")),
                                            "2": files.Entry(4, None, "unlabelled"),
                                            "3": files.Entry(5, None, "inactive")})
        self.assertEqual(selected.licence, "CC-BY-4.0")
        initial = files.obi(before, "branches/obi.owl")
        self.assertEqual(initial.licence, "CC-BY-3.0")
        sourced = current.replace(b"<obo:IAO_0000117>Z", b"<dc:source>Other</dc:source><obo:IAO_0000117>Z")
        excluded = files.obi(sourced, path)
        self.assertEqual(excluded.entries["01"].state, "outside_screen")
        series = replace(source_git.SERIES["obi-editor"], anchors=(sha(before), sha(current)))
        snapshots = [(info(before), initial), (info(current), selected)]
        result, _, rows = source_history.compare(series, snapshots, {"01": "Alpha"}, {"01": ("A", "A", "Z")}, {"01"})
        self.assertEqual(result["sample"]["matched_throughout"], 1)
        self.assertEqual(result["sample"]["matched_throughout_with_same_editor_text"], 0)
        self.assertEqual(result["sample"]["same_editor_text_from_first_anchor"], 0)
        self.assertEqual(result["sample"]["different_editor_text_on_matching_name"], 1)
        self.assertEqual(result["sample"]["first_match_by_licence"], {"CC-BY-3.0": 1})
        self.assertEqual([(r["same_editor_text"], r["editor_literals"]) for r in rows[0]["runs"]],
                         [(False, 1), (True, 3)])
        different = [(info(sourced), excluded), (info(current), selected)]
        result, _, _ = source_history.compare(series, different, {"01": "Alpha"}, {"01": ("A", "A", "Z")}, set())
        self.assertEqual(result["population"]["first_match_by_previous_state"], {"outside_screen": 1})
        with self.assertRaises(ValueError):
            source_history.compare(series, snapshots, {"01": "Alpha"}, {"01": ("A", "Z")}, {"01"})
        for raw in (prev, current[:-3], current.replace(b"/4.0/", b"/3.0/"), current.replace(b":license", b":other"),
                    current.replace(b"OBI_2", b"OBI_01"), current.replace(b">true<", b">false<"),
                    current.replace(b'xml:lang="en"', b'rdf:datatype="unknown"')):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                files.obi(raw, path)

    def test_conflicting_alias_is_never_credited_and_changes_split_runs(self):
        valid = editor()
        clash = valid.replace("SYMP:01", "SYMP:2")
        bad, good = files.editor(clash, "SYMP"), files.editor(valid, "SYMP")
        series = replace(source_git.SERIES["symp-editor"], anchors=(sha(valid.encode()),))
        observations = [(info(raw.encode()), f) for raw, f in [(valid, good), (clash, bad), (clash, bad),
                                                               (valid, good), (clash, bad), (valid, good)]]
        names = {"01": "Alpha", "2": "Beta"}
        result, ledger, rows = source_history.compare(series, observations, names, {}, {"2"})
        pop = result["population"]
        self.assertEqual((pop["interruptions"], pop["lost_and_returned"], pop["ever_inactive"]), (2, 1, 0))
        self.assertEqual((pop["affected_by_identifier_conflict"], pop["matched_despite_another_conflicting_assertion"]),
                         (2, 1))
        self.assertEqual((result["snapshots_with_identifier_conflicts"], result["conflicting_lines"]), (3, 3))
        self.assertEqual(result["sample"]["matched_throughout"], 1)
        self.assertEqual(result["sample"]["lost_and_returned"], 0)
        self.assertEqual(ledger[1]["creator_markers_on_matches"], 0)
        self.assertEqual([r["first"]["snapshot"] for r in rows[0]["runs"]], [1, 2, 4, 5, 6])
        self.assertEqual(rows[0]["runs"][1]["last"]["conflict_lines"], [11])
        self.assertEqual(rows[0]["runs"][1]["last"]["snapshot"], 3)
        with self.assertRaises(ValueError):
            source_history.compare(series, observations[:-1], names, {}, set())
        with self.assertRaises(ValueError):
            source_history.compare(series, observations, {"01": "Alpha"}, {}, set())
        renamed = valid.replace("Beta", "BETA")
        later = observations + [(info(renamed.encode()), files.editor(renamed, "SYMP"))]
        with self.assertRaisesRegex(ValueError, "final file"):
            source_history.compare(series, later, names, {}, set())


class GitHistoryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.stamp = "2024-03-01T01:10:00+0200"
        self.enterContext(patch.dict(os.environ, {**git_env(self.root), "GIT_AUTHOR_DATE": self.stamp,
                                                  "GIT_COMMITTER_DATE": self.stamp}, clear=True))
        git(self.repo, "init", "-q", "-b", "main")
        for k, v in (("commit.gpgsign", "false"), ("user.name", "Fixture"),
                     ("user.email", "fixture@example.org"), ("core.autocrlf", "false")):
            git(self.repo, "config", k, v)
        self.old, self.middle, self.now = (
            obo(("01", "Alpha", ""), ("2", "BETA", "created_by: Author"), ("4", "Delta", "is_obsolete: true")),
            obo(("01", "Alpha", "is_obsolete: true"), ("2", "Beta", "created_by: Author"),
                ("4", "Delta", "is_obsolete: true")),
            obo(("01", "Alpha", ""), ("2", "Beta", ""), ("3", "Gamma", ""), ("4", "Delta", ""), year=2024),
        )
        self.first = self.repo / "symp.obo"
        self.last = self.repo / "src/ontology/symp.obo"
        self.first.write_bytes(self.old)
        self.commit("start earlier")
        self.base = self.commit("earliest evidence")
        self.first.write_bytes(self.middle)
        self.changed = self.commit("See #13 and #13")
        git(self.repo, "switch", "-q", "-c", "proposal")
        self.last.parent.mkdir(parents=True)
        self.first.rename(self.last)
        self.last.write_bytes(self.now)
        self.tip = self.commit("proposal only")
        git(self.repo, "switch", "-q", "main")
        git(self.repo, "merge", "-q", "--no-ff", "-m", "Merge pull request #3 from fixture\n\nClose #12", "proposal")
        self.merged = git(self.repo, "rev-parse", "HEAD").strip()
        self.release = self.commit("tagged release")
        self.series = replace(source_git.SERIES["symp-obo"], start=self.base, release=self.release, count=3,
                              sha256=sha((f"{self.base} symp.obo {sha(self.old)}\n"
                                          f"{self.changed} symp.obo {sha(self.middle)}\n"
                                          f"{self.merged} src/ontology/symp.obo {sha(self.now)}\n").encode()),
                              anchors=(sha(self.old), sha(self.now)))
        self.enterContext(patch.dict(source_git.SERIES, {"symp-obo": self.series}))
        path = self.root / "current.obo"
        path.write_bytes(self.now)
        asset = releases.Asset(path.name, "https://example.org/source", sha(self.now), len(self.now))
        src = replace(sources.SOURCES["SYMP"], release="v2024-02-01", asset=asset)
        self.enterContext(patch.dict(sources.ALL_SOURCES, {"SYMP": src}))
        self.enterContext(patch.dict(sources.SOURCES, {"SYMP": src}, clear=True))
        self.rows = [sources.Candidate("SYMP", "01", "Alpha", True), sources.Candidate("SYMP", "3", "Gamma", False)]
        self.enterContext(patch.object(sources, "harvest", return_value=self.rows))
        self.queue = triage.write_queue(self.root, "review", date(2024, 3, 1), self.rows, triage.Index(self.rows))
        review.prepare(self.queue, self.rows)

    def commit(self, message):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", message)
        return git(self.repo, "rev-parse", "HEAD").strip()

    def compare(self, queue="review", **kwargs):
        return source_history.analyse(self.root, "symp-obo", self.repo, queue, **kwargs)

    def test_intermediate_loss_creator_marker_and_integrated_proposal(self):
        self.last.write_bytes(b"uncommitted")
        self.commit("past the release")
        git(self.repo, "replace", self.base, "HEAD")
        with patch.dict(os.environ, {"GIT_DIR": "wrong"}):
            aggregate = self.compare(None)
        self.assertNotIn("sample", aggregate)
        self.assertEqual(aggregate["release_committed"], "2024-03-01")
        self.assertEqual((aggregate["snapshots"], aggregate["distinct_files"], aggregate["versions"]), (3, 3, 2))
        pop = aggregate["population"]
        self.assertEqual(pop["first_match_by_previous_state"], {"start": 1, "different": 1, "absent": 1, "inactive": 1})
        self.assertEqual((pop["lost_and_returned"], pop["ever_inactive"], pop["interruptions"]), (1, 2, 1))
        self.assertEqual((pop["matched_at_anchors"], pop["matched_from_first_anchor"], pop["matched_throughout"],
                          pop["interrupted_between_anchors"]), (1, 0, 0, 1))
        self.assertEqual((pop["creator_on_matching_name"], pop["creator_on_current_name_now"],
                          pop["creator_outside_anchors_only"]), (1, 0, 1))
        self.assertEqual((pop["later_first_matches"], pop["later_first_with_matching_proposal_and_number"],
                          pop["distinct_proposal_numbers"], pop["later_first_with_other_message_number"]), (3, 2, 1, 3))
        self.assertEqual((aggregate["merges"], aggregate["same_file_as_proposed"]), (1, 1))
        self.assertEqual(self.last.read_bytes(), b"uncommitted")
        self.assertEqual({p.name for p in self.queue.iterdir() if p.is_dir()}, set())

    def test_reproduce_private_locations_and_detect_any_change(self):
        with (patch.dict(sources.LATER_DATES, {("SYMP", "v2024-02-01"): date(2024, 3, 2)}),
              self.assertRaisesRegex(ValueError, "download date")):
            self.compare(route="too-early", retrieved=date(2024, 3, 1))
        self.assertFalse((self.queue / "too-early").exists())
        previous = {f: releases.digest(f) for f in self.queue.iterdir()}
        when = date(2024, 3, 1)
        result = self.compare(route="trace", retrieved=when)
        self.assertEqual(previous, {f: releases.digest(f) for f in previous})
        self.assertEqual(result["sample"]["current"], 2)
        self.assertEqual(result["sample"]["creator_on_matching_name"], 0)
        folder = self.queue / "trace"
        ledger = list(map(json.loads, (folder / "snapshots.jsonl").read_bytes().splitlines()))
        self.assertEqual([r["commit"] for r in ledger], [self.base, self.changed, self.merged])
        self.assertEqual(ledger[2]["proposal"], self.tip)
        self.assertEqual([r["other_message_numbers"] for r in ledger], [[], [13], [12]])
        self.assertEqual(ledger[2]["pull_request_number"], 3)
        self.assertNotIn("SYMP:01", json.dumps(result))
        alpha, gamma = map(json.loads, (folder / "history.jsonl").read_bytes().splitlines())
        self.assertEqual(alpha["current_sha256"], sha(b"Alpha"))
        self.assertEqual([r["state"] for r in alpha["runs"]], ["match", "inactive", "match"])
        self.assertEqual([r["first"]["position"] for r in alpha["runs"]], [8, 7, 8])
        self.assertEqual((gamma["first_match"], gamma["state"]), (3, "needs_human_review"))
        self.assertIsNone(gamma["runs"][0]["first"]["position"])
        self.assertEqual(gamma["runs"][0]["last"]["snapshot"], 2)
        self.assertEqual(gamma["runs"][1]["name_sha256"], sha(b"Gamma"))
        expected = releases.digest(folder / "manifest.json")
        self.assertEqual(result["manifest_sha256"], expected)
        opts = {"check": "trace", "retrieved": when, "expect": expected}
        self.assertEqual(self.compare(**opts), result)
        with self.assertRaises(FileExistsError):
            self.compare(route="trace", retrieved=when)
        for path in folder.iterdir():
            raw = path.read_bytes()
            for forbidden in (b"Fixture", b"Alpha", b"Beta", b"Gamma", b"Author", b"Close #", b"proposal only"):
                self.assertNotIn(forbidden, raw)
            path.write_bytes(raw + b"\n")
            with self.assertRaisesRegex(ValueError, "private history changed"):
                self.compare(**opts)
            path.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "independently retained"):
            self.compare(**{**opts, "expect": "0" * 64})
        (folder / "extra").touch()
        with self.assertRaisesRegex(ValueError, "unexpected private"):
            self.compare(**opts)

    def test_full_sequence_pins_and_first_parent_even_after_a_path_change(self):
        for changes in [{"sha256": "0" * 64}, {"start": self.tip}, {"count": 2},
                        {"anchors": self.series.anchors[::-1]}, {"anchors": (sha(self.old),)},
                        {"anchors": (sha(self.middle), sha(self.old), sha(self.now))}]:
            with patch.dict(source_git.SERIES, {"symp-obo": replace(self.series, **changes)}):
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    self.compare(route="other", retrieved=releases.today())
        self.assertFalse((self.queue / "other").exists())
        self.first.write_bytes(self.now)
        ambiguous = self.commit("both paths")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            source_git.snapshot(self.repo, ambiguous, self.series)
        self.first.unlink()
        self.last.unlink()
        self.last.symlink_to(self.root / "current.obo")
        linked = self.commit("link")
        with self.assertRaisesRegex(ValueError, "regular"):
            source_git.snapshot(self.repo, linked, self.series)
        with patch.object(source_git, "MAX_FILE", len(self.now) - 1):
            with self.assertRaisesRegex(ValueError, "size"):
                source_git.snapshot(self.repo, self.merged, self.series)

    def test_offline_metadata_does_not_need_unrelated_renamed_blobs(self):
        git(self.repo, "config", "diff.renames", "true")
        old = self.repo / "other"
        old.write_text("fixture\n" * 100 + "one\n")
        base = self.commit("other file")
        old.unlink()
        (self.repo / "renamed").write_text("fixture\n" * 100 + "two\n")
        head = self.commit("report #42")

        def remove_blob(name):
            # Simulate a partial clone inside this throwaway repository.
            blob = git(self.repo, "rev-parse", "HEAD:" + name).strip()
            (self.repo / ".git/objects" / blob[:2] / blob[2:]).unlink()

        remove_blob("renamed")
        try:
            metadata = source_git.metadata(self.repo, head)
            record, contents = source_git.snapshot(self.repo, head, self.series)
        except ValueError as exc:
            self.fail(f"reading the source required an unrelated renamed file: {exc}")
        self.assertEqual(metadata[:2], (datetime.fromisoformat(self.stamp), [base]))
        self.assertEqual((record["other_message_numbers"], contents), ([42], self.now))
        remove_blob(self.series.paths[-1])
        with self.assertRaises(ValueError):
            source_git.snapshot(self.repo, head, self.series)

    def test_different_proposal_file_has_no_credit_even_with_a_number(self):
        self.last.write_bytes(self.old)
        git(self.repo, "add", "-A")
        tree = git(self.repo, "write-tree").strip()
        commit = git(self.repo, "commit-tree", tree, "-p", self.changed, "-p", self.tip, "-m",
                     "Merge pull request #9 from fixture").strip()
        snapshot, raw = source_git.snapshot(self.repo, commit, self.series)
        self.assertEqual((raw, snapshot["proposal"], snapshot["same_as_proposal"]), (self.old, self.tip, False))
        first = obo(("01", "Initial", ""))
        seq = [(info(first), files.obo(first.decode(), "SYMP", "symp.obo")),
               (snapshot, files.obo(raw.decode(), "SYMP", "symp.obo"))]
        result, _, _ = source_history.compare(self.series, seq, {"01": "Alpha", "2": "BETA"}, {}, set())
        self.assertEqual(result["population"]["later_first_with_matching_proposal_and_number"], 0)
        self.assertEqual(result["population"]["distinct_proposal_numbers"], 0)

    def test_use_utc_for_checks_but_keep_commit_dates_in_the_original_zone(self):
        # All four commits are dated 1 March at +02:00, still February in UTC.
        when = date(2024, 2, 29)
        triage.write_queue(self.root, "earliest", when, self.rows, triage.Index(self.rows))
        try:
            result = self.compare("earliest", route="trace", retrieved=when)
        except ValueError as exc:
            self.fail(f"the release was already committed in UTC: {exc}")
        self.assertEqual(result["release_committed"], "2024-03-01")
        trace = self.root / "earliest/trace"
        self.assertEqual(json.loads((trace / "manifest.json").read_bytes())["retrieved"], str(when))
        ledger = (trace / "snapshots.jsonl").read_bytes().splitlines()
        self.assertEqual([json.loads(r)["committed"] for r in ledger], ["2024-03-01"] * 3)
        # A date still reading 1 March in the west can be 2 March in UTC.
        with patch.dict(os.environ, {"GIT_COMMITTER_DATE": "2024-03-01T22:00:00-0700"}):
            newer = replace(self.series, release=self.commit("subsequent release"))
        with patch.dict(source_git.SERIES, {"symp-obo": newer}):
            with self.assertRaisesRegex(ValueError, "download date"):
                self.compare(route="too-early", retrieved=date(2024, 3, 1))
            with self.assertRaisesRegex(ValueError, "review retrieval"):
                self.compare(route="too-early", retrieved=date(2024, 3, 2))
        self.assertFalse((self.queue / "too-early").exists())

    def test_intermediate_revision_cannot_postdate_the_download_even_if_release_is_earlier(self):
        with patch.dict(os.environ, {"GIT_COMMITTER_DATE": "2024-03-01T22:00:00-0700"}):
            self.last.write_bytes(self.middle)
            changed = self.commit("dated ahead of the release")
        self.last.write_bytes(self.now)
        restored = self.commit("return to published file")
        ledger = [(self.base, "symp.obo", self.old), (self.changed, "symp.obo", self.middle),
                  (self.merged, "src/ontology/symp.obo", self.now), (changed, "src/ontology/symp.obo", self.middle),
                  (restored, "src/ontology/symp.obo", self.now)]
        checksum = sha("".join(f"{commit} {path} {sha(data)}\n" for commit, path, data in ledger).encode())
        series = replace(self.series, release=restored, count=5, sha256=checksum,
                         anchors=(sha(self.old), sha(self.now), sha(self.now)))
        with patch.dict(source_git.SERIES, {"symp-obo": series}):
            with self.assertRaisesRegex(ValueError, "predates a source revision"):
                self.compare(route="too-early", retrieved=date(2024, 3, 1))
            self.assertEqual(self.compare(route="accepted", retrieved=date(2024, 3, 2))["snapshots"], 5)
        self.assertFalse((self.queue / "too-early").exists())

    def test_original_review_and_download_dates_must_be_consistent(self):
        for kwargs in [{"route": "new"}, {"retrieved": releases.today()}, {"expect": "0" * 64},
                       {"route": "new", "retrieved": date(2024, 2, 28)},
                       {"route": "new", "retrieved": releases.today() + timedelta(days=1)}]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.compare(**kwargs)
        with self.assertRaises(ValueError):
            self.compare(None, route="new", retrieved=releases.today())
        with patch.dict(os.environ, {"GIT_COMMITTER_DATE": "2024-03-02T00:00:00Z"}):
            newer = replace(self.series, release=self.commit("later release, unchanged file"))
        triage.write_queue(self.root, "later", date(2024, 3, 2), self.rows, triage.Index(self.rows))
        with patch.dict(source_git.SERIES, {"symp-obo": newer}):
            with self.assertRaisesRegex(ValueError, "download date"):
                self.compare("later", route="new", retrieved=date(2024, 3, 1))
        actual = source_history.observations

        def edit_trace(*args):
            yield from actual(*args)
            (self.queue / "trace-first.txt").write_bytes(b"unexpected\n")

        with patch.object(source_history, "observations", side_effect=edit_trace):
            with self.assertRaisesRegex(ValueError, "trace"):
                self.compare(route="new", retrieved=releases.today())
        (self.queue / "trace-first.txt").write_bytes(b"")

        def change(*args):
            yield from actual(*args)
            (self.queue / "candidates.jsonl").write_bytes(b"changed\n")

        with patch.object(source_history, "observations", side_effect=change):
            with self.assertRaisesRegex(ValueError, "review changed"):
                self.compare(route="new", retrieved=releases.today())
        with self.assertRaisesRegex(ValueError, "stale source"):
            self.compare(route="new", retrieved=releases.today())
        self.assertFalse((self.queue / "new").exists())
        triage.write_queue(self.root, "early", date(2024, 2, 28), self.rows, triage.Index(self.rows))
        with self.assertRaisesRegex(ValueError, "predates"):
            self.compare("early")
