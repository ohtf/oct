# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Run isolated experiments with local aggregate data."""

import argparse
import csv
import json
from datetime import date
from pathlib import Path

from . import (
    alternatives, authoring, centres, check_time, clean_room, community, dispensing, draft_review, emergency, emergency_wording,
    etos, evidence, gaps, gps,
    history, history_supply, hospital, investigations_history, laboratories, maintenance, measurements, medicines,
    mental, mesh_wording, mix, obo_history, planning,
    providers, publications, readback, recognition, recognition_test, reconcile, releases, review, revision, round_time, rxnorm_history,
    settings, source_history, sources, study, study_size, study_time, transfer, translations, trends, triage, usage, wording,
)


def fetch(args: argparse.Namespace) -> dict:
    assets = releases.GROUPS[args.group]
    if args.list:
        return {a.filename: {"size": a.size, "sha256": a.sha256, "separate": a.separate} for a in assets}
    directory = releases.workspace()
    # Check every separately acquired file before making any network request.
    local = {a: a.fetch(directory) for a in assets if a.separate}
    return {a.filename: str(local[a] if a in local else a.fetch(directory)) for a in assets}


def gp(args: argparse.Namespace) -> dict:
    checksums = {"baseline": releases.digest(args.baseline), "target": releases.digest(args.target)}
    if checksums["baseline"] == checksums["target"]:
        raise ValueError("choose a different year for the hold-out")
    return {
        "sha256": checksums,
        **usage.compare(usage.read_usage(args.baseline), usage.read_usage(args.target), args.cut),
    }


def candidates(args: argparse.Namespace) -> dict:
    if ((args.queue is None) != (args.retrieved is None) or args.queue == ""
            or (args.sample is not None and not args.queue)):
        raise ValueError("saving a sample requires --queue NAME and --retrieved YYYY-MM-DD")
    directory = releases.workspace()
    rows = sources.harvest(directory, args.pool)
    index = triage.Index(rows)
    result = index.summary()
    if args.queue:
        chosen = triage.sample(rows, args.sample) if args.sample is not None else rows
        folder = triage.write_queue(directory, args.queue, args.retrieved, chosen, index)
        review.prepare(folder, chosen)
        result["queue"] = str(folder)
        result["queued"] = len(chosen)
    return result


def reviews(args: argparse.Namespace) -> dict:
    directory = releases.workspace()
    return review.summarise(directory, args.queue, sources.harvest(directory, args.pool), args.route, expect=args.expect)


def overlap(args: argparse.Namespace) -> dict:
    directory = releases.workspace()
    pools = sources.POOLS if args.pool == "combined" else [args.pool]
    candidates = [row for pool in pools for row in sources.harvest(directory, pool)]
    index = triage.Index(candidates)
    target = releases.GP_2025.checked(directory)

    def count(text: str) -> int:
        return len(index.exact.get(triage.spelling(text), ()))

    result = {
        "measure": "normalised wording overlap only; no clinical equivalence tested",
        "candidate_pool": index.summary(),
        "gp_2025_26": usage.overlap(usage.read_usage(target, count)),
    }
    if args.sensitivity:
        result["sensitivity"] = wording.analyse(directory, candidates)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    study.register(commands)
    readback.register(commands)
    recognition_test.register(commands)
    evidence.register(commands)
    revision.register(commands)
    planning.register(commands)
    mix.register(commands)
    round_time.register(commands)
    check_time.register(commands)
    study_time.register(commands)
    study_size.register(commands)
    source_history.register(commands)
    reconcile.register(commands)
    authoring.register(commands)
    clean_room.register(commands)
    draft_review.register(commands)
    download = commands.add_parser("fetch", help="Verify separately obtained Orphanet packs, fetch other pinned inputs")
    download.add_argument("group", choices=releases.GROUPS)
    download.add_argument("--list", action="store_true", help="List filenames, sizes, digests and separate inputs offline")
    download.set_defaults(run=fetch)
    stage = commands.add_parser("candidates", help="Count or stage unreviewed open descriptions")
    stage.add_argument("--queue", help="New directory name under .private/pilot")
    stage.add_argument("--retrieved", type=date.fromisoformat, help="Actual retrieval date, YYYY-MM-DD")
    stage.add_argument("--sample", type=int, help="Sample across sources for a timed review")
    stage.set_defaults(run=candidates)
    decisions = commands.add_parser("review", help="Check evidence forms, timings and unresolved disagreements")
    decisions.add_argument("queue", help="Existing private candidate directory name")
    decisions.add_argument("--route", help="Save per-key status in a new directory inside the review")
    decisions.add_argument("--expect", help="Independently retained inputs_sha256 from this round")
    decisions.set_defaults(run=reviews)
    local = commands.add_parser("gaps", help="Screen English candidates against the local OCT namespace")
    local.add_argument("--lang", default="en-GB", help="Exact OCT language tag")
    local.add_argument("--queue", help="Save possible OCT matches in a new private directory")
    local.set_defaults(run=lambda args: gaps.analyse(releases.workspace(), args.lang, args.queue, args.pool))
    for command in (stage, decisions, local):
        command.add_argument("--pool", choices=sources.POOLS, default="initial")
    languages = commands.add_parser("translations", help="Triage published Orphanet names by declared language")
    languages.add_argument("--queue", help="New directory name under .private/pilot")
    languages.add_argument("--retrieved", type=date.fromisoformat, help="Actual retrieval date, YYYY-MM-DD")
    languages.set_defaults(run=lambda args: translations.analyse(releases.workspace(), args.queue, args.retrieved))
    for name, description, files, analyse in [
        ("orpha-history", "Compare eight annual Orphanet releases and check trace-first",
         "2020-25 archives", history.analyse),
        ("orpha-publications", "Locate individual Orphanet decisions in two expert publications",
         "two articles and 2020-25 packs", publications.analyse),
        ("obo-history", "Trace SYMP and DOID names and annotations through four releases each",
         "intermediate releases and 2026 editor files", obo_history.analyse),
        ("rxnorm-history", "Compare RxNorm identifiers and names across 19 prescribable subsets",
         "earlier RxNorm subsets", rxnorm_history.analyse),
        ("investigations-history", "Trace OBI editor evidence and NCI preferred names and concept events",
         "additional OBI and NCI files", investigations_history.analyse),
    ]:
        trace = commands.add_parser(name, help=description)
        trace.add_argument("queue", nargs="?", help="Existing review directory for this source pool")
        trace.add_argument("--route", help="New directory inside the review for key-level checks")
        trace.add_argument("--retrieved", type=date.fromisoformat, help=f"Download date of the {files}")
        trace.set_defaults(run=lambda args, check=analyse: check(
            releases.workspace(), args.queue, args.route, args.retrieved))
    compare = commands.add_parser("gp", help="Compare two NHS England annual GP usage files")
    compare.add_argument("baseline", type=Path)
    compare.add_argument("target", type=Path)
    compare.add_argument("--cut", type=int, default=20000)
    compare.set_defaults(run=gp)
    series = commands.add_parser("gp-series", help="Repeat the annual hold-out test from 2019-20 onwards")
    series.add_argument("--cut", type=int, default=20000)
    series.set_defaults(run=lambda args: trends.analyse(releases.workspace(), args.cut))
    acute = commands.add_parser("emergency", help="Compare GP and emergency recording across four hold-outs")
    acute.add_argument("--gps", type=Path, help="Also check the separately obtained January 2026 GPS file")
    acute.set_defaults(run=lambda args: emergency.analyse(releases.workspace(), args.gps))
    displays = commands.add_parser("emergency-wording", help="Compare five A&E fields with the six open sources")
    displays.set_defaults(run=lambda _: emergency_wording.analyse(releases.workspace()))
    providers_cmd = commands.add_parser("providers", help="Bound A&E provider shares and two-field matches")
    providers_cmd.set_defaults(run=lambda _: providers.analyse(releases.workspace()))
    elsewhere = commands.add_parser("provider-transfer", help="Hold each A&E provider out of earlier field counts")
    elsewhere.set_defaults(run=lambda _: transfer.analyse(releases.workspace()))
    fields = commands.add_parser("etos", help="Compare A&E recording with separately obtained ETOS workbooks")
    fields.add_argument("workbooks", nargs="+", type=Path, help="Unchanged ETOS 4.0.7 or 4.0.8 workbook")
    fields.set_defaults(run=lambda args: etos.analyse(releases.workspace(), args.workbooks))
    sites = commands.add_parser("centres", help="Test diagnostic activity by leaving out one centre at a time")
    sites.set_defaults(run=lambda _: centres.analyse(releases.workspace()))
    care = commands.add_parser("community", help="Bound overlap of valid fields in submitted community care activities")
    care.set_defaults(run=lambda _: community.analyse(releases.workspace()))
    admissions = commands.add_parser("hospital", help="Compare hospital recording by position and measure")
    admissions.set_defaults(run=lambda _: hospital.analyse(releases.workspace()))
    mh = commands.add_parser("mental-health", help="Check earlier rankings against recorded mental health diagnoses")
    mh.add_argument("workbook", type=Path, help="Unchanged November 2026 NHS England MHSDS diagnosis workbook")
    mh.add_argument("--gps", type=Path, help="Also check the separately obtained January 2026 GPS file")
    mh.add_argument("--etos", nargs="+", type=Path, help="Also prioritise three A&E fields from ETOS 4.0.7 or 4.0.8")
    mh.set_defaults(run=lambda args: mental.analyse(releases.workspace(), args.workbook, args.gps, args.etos))
    labs = commands.add_parser("laboratories", help="Compare Scottish report wording with both candidate pools")
    labs.set_defaults(run=lambda _: laboratories.analyse(releases.workspace()))
    measures = commands.add_parser("measurements", help="Check measurement and procedure wording outside both pools")
    measures.set_defaults(run=lambda _: measurements.analyse(releases.workspace()))
    supply = commands.add_parser("history-supply", help="Test supply and spelling under six-source history screens")
    supply.set_defaults(run=lambda _: history_supply.analyse(releases.workspace()))
    variants = commands.add_parser("alternatives", help="Measure extra wording matches and multilingual ambiguity")
    variants.set_defaults(run=lambda _: alternatives.analyse(releases.workspace()))
    descriptors = commands.add_parser("mesh", help="Compare MeSH concept wording with both expanded selections")
    descriptors.set_defaults(run=lambda _: mesh_wording.analyse(releases.workspace()))
    lookup = commands.add_parser("gps", help="Count exact GP identifiers present in the January 2026 GPS")
    lookup.add_argument("file", type=Path, help="Unchanged GPS text file obtained separately")
    lookup.set_defaults(run=lambda args: gps.analyse(releases.workspace(), args.file.expanduser()))
    bare = commands.add_parser("recognition", help="Count identifiers that fit OCT's alphabet and length")
    bare.add_argument("--gps", type=Path, help="Also check the separately obtained January 2026 GPS file")
    bare.set_defaults(run=lambda args: recognition.analyse(releases.workspace(), args.gps))
    screen = commands.add_parser("overlap", help="Measure aggregate GP wording overlap")
    screen.add_argument("--pool", choices=[*sources.POOLS, "combined"], default="initial")
    screen.add_argument("--sensitivity", action="store_true", help="Check ambiguity, activity and prior-year wording")
    screen.set_defaults(run=overlap)
    drugs = commands.add_parser("dispensing", help="Measure aggregate NHSBSA catalogue links")
    drugs.set_defaults(run=lambda _: dispensing.analyse(releases.workspace()))
    products = commands.add_parser("medicines", help="Compare community dispensing with trust stock records")
    products.set_defaults(run=lambda _: medicines.analyse(releases.workspace()))
    combined = commands.add_parser("settings", help="Share one identifier budget across GP, emergency and medicines")
    combined.add_argument("--gps", type=Path, help="Also check the separately obtained January 2026 GPS file")
    combined.set_defaults(run=lambda args: settings.analyse(releases.workspace(), args.gps))
    updates = commands.add_parser("maintenance", help="Compare annual and cumulative budgets across four settings")
    updates.set_defaults(run=lambda _: maintenance.analyse(releases.workspace()))
    args = parser.parse_args()
    try:
        print(json.dumps(args.run(args), indent=2, allow_nan=False))
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
