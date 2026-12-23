# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""OCT-H3: independent field counts cannot identify a coding scheme or a complete activity."""

import csv
import json
import unittest
from collections import defaultdict
from io import StringIO
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from tools.pilot import community as cs
from tools.pilot import releases
from tools.pilot.providers import ZERO, Band

NAMES = (
    "PROCEDURE SCHEME IN USE (COMMUNITY CARE)", "CODED PROCEDURE (CLINICAL TERMINOLOGY)",
    "FINDING SCHEME IN USE (COMMUNITY CARE)", "CODED FINDING (CODED CLINICAL ENTRY)",
    "OBSERVATION SCHEME IN USE (COMMUNITY CARE)", "CODED OBSERVATION (CLINICAL TERMINOLOGY)",
    "OBSERVATION VALUE", "UCUM UNIT OF MEASUREMENT",
)


class CommunityTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dq = self.root / "quality.csv"
        self.core = self.root / "core.zip"
        start = ["2026-09-01", "2026-09-30"]
        self.quality = [cs.QUALITY.copy()]
        self.totals = [cs.CORE.copy()]
        for org, n in (("TST", 10), ("TST01", 10005), ("Z99", 0), ("Z98", None)):
            yes = int(n is not None)
            self.quality.append([*start, org, "All", "All", "Organisation Submission", yes, 0, 0, 1 - yes, 1])
            if n is None:
                continue
            flag = int(n > 0)
            prefix = [*start, org, "CYP202 Care Activity"]
            self.quality.append([*prefix, "CYP202", "CYP202 Table Submission", flag, 0, 0, 1 - flag, 1])
            for i, title in enumerate(NAMES, 4):
                valid = n if (org == "TST" or i in (4, 5, 6, 8, 9, 10)) else 0
                self.quality.append([*prefix, f"C202{i:02}0", title, valid, 0, 0, n - valid, n])
            if n:
                self.totals.append([*start, org, "private site", "Provider", "TotalCareActivities", "CareActivities",
                                    "", "", "", "", f"{n}.0", "ignored", "", ""])
        for code, level, n in (("ALL", "All Submitters", 10015), ("ABC", "ICB", 5000)):
            self.totals.append([*start, code, "", level, "TotalCareActivities", "CareActivities",
                                "", "", "", "", f"{n}.0", "", "", ""])
        self.totals.append([*start, "TST", "", "Provider", "TotalCareContacts", "CareContacts",
                            "", "", "", "", "999995.0", "", "", ""])

    def save(self, dq=None, core=None, member="csds-sep26-exp-core-data.csv"):
        with self.dq.open("w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows(self.quality if dq is None else dq)
        data = StringIO()
        csv.writer(data).writerows(self.totals if core is None else core)
        with ZipFile(self.core, "w") as z:
            z.writestr(member, data.getvalue())

    def test_checked_data_keeps_activity_records_separate_from_contacts_and_sites(self):
        self.save()
        pair = tuple(releases.Asset(p.name, "https://example.org/" + p.name, releases.digest(p), p.stat().st_size)
                     for p in (self.dq, self.core))
        with patch.object(releases, "CSDS", {2026: pair}), patch.dict(releases.GROUPS, community=pair):
            result = cs.analyse(self.root)
            self.assertEqual(result["sha256"], {a.filename: a.sha256 for a in pair})
            for p in (self.dq, self.core):
                prior = p.read_bytes()
                p.write_bytes(prior[::-1])
                with self.assertRaisesRegex(ValueError, "unexpected input"):
                    cs.analyse(self.root)
                p.write_bytes(prior)
        for marker in ("TST", "private site", "Z99", "Z98", "ignored", "999995"):
            self.assertNotIn(marker, json.dumps(result))
        report = result["september"]["2026"]
        self.assertEqual((report["submitting_providers"], report["activity_providers"],
                          report["providers_with_at_least_10000_activities"]), (3, 2, 1))
        self.assertEqual((report["sum_of_displayed_provider_totals"], report["all_submitters_displayed"]), (10015, 10015))
        self.assertEqual((report["quality_only_total_lower"], report["quality_only_total_upper"]), (10011, 10019))
        measures = report["measures"]
        self.assertEqual(len(measures), 16)
        self.assertEqual(measures["procedure"]["sum_of_displayed_valid"], 10015)
        self.assertEqual(measures["finding"]["sum_of_displayed_valid"], 10)
        self.assertEqual(measures["finding_scheme"]["sum_of_displayed_valid"], 10015)
        self.assertEqual(measures["finding"]["providers_with_zero"], 1)
        self.assertEqual(measures["unit"]["large_providers_with_zero"], 1)
        self.assertEqual(measures["any_coded_field"], {
            "quality_only_lower": 10011, "quality_only_upper": 10019, "lower": 10013, "upper": 10017,
            "percent_lower": 100, "percent_upper": 100,
        })
        self.assertEqual(measures["multiple_coded_fields"], measures["any_coded_field"])
        self.assertEqual(measures["observation_value_unit"]["lower"], 8)
        self.assertEqual(measures["observation_value_unit"]["upper"], 12)
        self.assertEqual(measures["observation_lacking_value_or_unit"]["lower"], 10003)
        self.assertEqual(measures["observation_lacking_value_or_unit"]["upper"], 10007)

    def test_separate_pinned_inputs_for_four_septembers(self):
        self.assertEqual(list(releases.CSDS), list(range(2023, 2027)))
        files = releases.GROUPS["community"]
        self.assertEqual(len(set(files)), 8)
        for year, pair in releases.CSDS.items():
            for kind, item in zip(("dq.csv", "core-data.zip"), pair, strict=True):
                self.assertIn(item, files)
                self.assertTrue(item.url.endswith(f"/csds-sep{year % 100}-exp-{kind}"))
        for pool in ("settings", "candidates", "investigations"):
            self.assertTrue(set(files).isdisjoint(releases.GROUPS[pool]))

    def test_zero_five_and_higher_counts_have_distinct_rounding_rules(self):
        for text, expected in (("0", ZERO), ("5", Band(1, 7)), ("10", Band(8, 12)), ("105", Band(103, 107))):
            self.assertEqual(cs.band(cs.published(text)), expected)
        for text in ("", " 0", "05", "1", "*", "5.0", "9", "0 ", "-10", "１０", "15e0"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                cs.published(text)
        row = cs.Margin(valid=5, missing=10, total=15)
        self.assertEqual(row.bounds(13), Band(1, 5))
        self.assertEqual(row.bounds(17), Band(5, 7))
        self.assertEqual(cs.Margin(5, 5, 5).bounds(7), Band(1, 6))

    def test_different_published_sums_can_agree_but_all_fields_need_one_total(self):
        positive = cs.Margin(10, 10, 15)
        negative = cs.Margin(5, 5, 15)
        fields = {name: positive for name, _ in cs.FIELDS.values()}
        self.assertEqual(set(cs.options(fields)), {16, 17})
        fields["value"] = negative
        with self.assertRaisesRegex(ValueError, "no common"):
            cs.options(fields)
        self.totals[3][11] = "10030.0"
        self.save()
        with self.assertRaisesRegex(ValueError, "all-submitter"):
            cs.compare(2026, self.dq, self.core)

    def test_large_providers_require_at_least_10000_before_rounding(self):
        for row in self.quality:
            if row[2] == "TST01":
                row[:] = [10000 if x == 10005 else x for x in row]
        self.totals[2][11] = "10000.0"
        self.totals[3][11] = "10010.0"
        self.save()
        result = cs.compare(2026, self.dq, self.core)
        self.assertEqual(result["providers_with_at_least_10000_activities"], 0)
        self.assertEqual(result["measures"]["unit"]["providers_with_zero"], 1)
        self.assertEqual(result["measures"]["unit"]["large_providers_with_zero"], 0)

    def test_provider_sets_must_match_even_with_zero_activity(self):
        totals = {"TST": 10, "TST01": 10005}
        missing_zero = [r for r in self.quality if (r[2], r[4]) != ("Z99", "C202100")]
        incorrect_flag = [r.copy() for r in self.quality]
        incorrect_flag[2][6:10] = [0, 0, 0, 1]
        for rows in (missing_zero, incorrect_flag):
            self.save(dq=rows)
            with self.assertRaisesRegex(ValueError, "incomplete"):
                cs.quality(self.dq, 2026, totals)
        self.save()
        with self.assertRaisesRegex(ValueError, "incomplete"):
            cs.quality(self.dq, 2026, {**totals, "YYY": 10})

    def test_refuse_changed_slots_mixed_years_and_bad_submissions(self):
        for name, cases in [
            ("dq", [(0, 6, "Default"), (1, 0, "2025-09-01"), (1, 4, "X"), (1, 9, 1), (1, 10, 2),
                    (2, 5, "Other"), (2, 6, 0), (3, 1, "2026-10-01"), (3, 2, "TST "), (3, 3, "All"),
                    (3, 4, "C202070"), (3, 5, "Other"), (3, 6, 7), (3, 7, 5), (3, 8, 5), (3, 10, 5),
                    (23, 6, 5), (24, 9, 5)]),
            ("core", [(0, 9, "Different"), (1, 0, "2026-10-01"), (1, 2, "X"), (1, 4, "All Submitters"),
                      (1, 5, "TotalCareContacts"), (1, 6, "CareContacts"), (1, 7, "subset"),
                      (1, 11, "10"), (1, 11, "10.1"), (1, 11, "0.0"), (1, 11, "15.0"), (3, 2, "ZZZ")]),
        ]:
            original = self.quality if name == "dq" else self.totals
            for i, j, value in cases:
                rows = [r.copy() for r in original]
                rows[i][j] = value
                self.save(**{name: rows})
                with self.subTest(name=name, i=i, j=j, value=value), self.assertRaises(ValueError):
                    cs.compare(2026, self.dq, self.core)
            for i in range(1, 4):
                for bad in (original[:i] + original[i + 1:], original + [original[i]], original + [original[i][:-1]]):
                    self.save(**{name: bad})
                    with self.subTest(name=name, i=i), self.assertRaises(ValueError):
                        cs.compare(2026, self.dq, self.core)
        self.save(member="csds-sep25-exp-core-data.csv")
        with self.assertRaisesRegex(ValueError, "archive"):
            cs.compare(2026, self.dq, self.core)
        self.save()
        with ZipFile(self.core, "a") as book:
            book.writestr("unexpected.csv", b"")
        with self.assertRaisesRegex(ValueError, "archive"):
            cs.compare(2026, self.dq, self.core)
        self.core.write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "archive"):
            cs.compare(2026, self.dq, self.core)

    def test_extreme_overlap_against_every_three_activity_assignment(self):
        # Four independent sets of valid fields on three entirely fictional records.
        by_counts = defaultdict(lambda: defaultdict(set))
        for a, b, c, d in product(range(8), repeat=4):
            grouped = by_counts[tuple(x.bit_count() for x in (a, b, c, d))]
            for key, mask in {
                "any_coded_field": a | b | c,
                "multiple_coded_fields": (a & b) | (b & c) | (a & c),
                "procedure_with_scheme": a & d,
                "finding_with_scheme": b & d,
                "observation_with_scheme": c & d,
                "observation_value_unit": a & b & c,
                "observation_scheme_value_unit": a & b & c & d,
                "observation_lacking_value_or_unit": c & ~(a & b),
            }.items():
                grouped[key].add(mask.bit_count())
        for counts, expected in by_counts.items():
            a, b, c, d = (Band(k, k) for k in counts)
            fields = dict(procedure=a, finding=b, observation=c, procedure_scheme=d, finding_scheme=d,
                          observation_scheme=d, value=a, unit=b)
            result = cs.measures(3, fields)
            for key, possibilities in expected.items():
                self.assertEqual(result[key], Band(min(possibilities), max(possibilities)), (counts, key))

    def test_ranges_allow_different_extremes_for_each_measure(self):
        fields = dict(procedure=Band(7, 9), finding=Band(5, 6), observation=Band(3, 8),
                      procedure_scheme=Band(3, 4), finding_scheme=Band(1, 2),
                      observation_scheme=Band(7, 8), value=Band(6, 8), unit=Band(9, 10))
        result = cs.measures(10, fields)
        endpoints = []
        for counts in product(*[(m.low, m.high) for m in fields.values()]):
            fixed = {k: Band(n, n) for k, n in zip(fields, counts, strict=True)}
            endpoints.append(cs.measures(10, fixed))
        for name in result:
            bounds = [item[name] for item in endpoints]
            self.assertEqual(result[name], Band(min(b.low for b in bounds), max(b.high for b in bounds)))

    def test_joint_total_and_shares_against_exhaustive_combination(self):
        sites = [
            {1: {"a": ZERO}, 2: {"a": Band(1, 1)}, 3: {"a": Band(1, 3)}},
            {2: {"a": Band(1, 2)}, 3: {"a": Band(3, 3)}},
            {4: {"a": Band(2, 3)}, 5: {"a": Band(2, 5)}},
        ]
        all_pairs = [(sum(ns), sum(vs)) for ns in product(*sites) for vs in product(
            *(range(t[n]["a"].low, t[n]["a"].high + 1) for t, n in zip(sites, ns, strict=True)))]
        for low in range(6, 13):
            for high in range(low, 14):
                counts = [(n, v) for n, v in all_pairs if low <= n <= high]
                if not counts:
                    with self.assertRaises(ValueError):
                        cs.aggregate(sites, Band(low, high), "a")
                    continue
                self.assertEqual(cs.aggregate(sites, Band(low, high), "a"), {
                    "quality_only_lower": 3, "quality_only_upper": 11,
                    "lower": min(v for n, v in counts), "upper": max(v for n, v in counts),
                    "percent_lower": min(100 * v / n for n, v in counts),
                    "percent_upper": max(100 * v / n for n, v in counts),
                })
