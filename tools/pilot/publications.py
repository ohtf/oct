# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Locate expert reports on individual Orphanet entries without changing either review sample."""

import hashlib
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from . import history, releases, review, sources, triage

CC_BY = "https://creativecommons.org/licenses/by/4.0/"
PAPERS = {
    "PMC12239321.1": ("Dhombres", "10.1186/s13023-025-03856-4", "2025-07-08", 2023),
    "PMC10822150.1": ("Angin", "10.1186/s13023-024-03030-2", "2024-01-27", 2022),
}
LEVELS = (("Group of disorders", "36540"), ("Disorder", "36547"), ("Disorder subtype", "36554"))


@dataclass(frozen=True)
class Mention:
    code: str
    wording: str
    level: str
    location: str


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def table(root: ET.Element, identifier: str, sizes: tuple[int, ...]) -> list[Mention]:
    body = history.field(root, f"body//table-wrap[@id='{identifier}']/table/tbody")
    if len(body) != len(LEVELS):
        raise ValueError("unexpected number of article table rows")
    result = []
    for i, (row, (label, level), size) in enumerate(zip(body, LEVELS, sizes, strict=True), 1):
        if (row.tag != "tr" or [cell.tag for cell in row] != ["td", "td"]
                or "".join(row[0].itertext()) != f"{label} (n\u2009=\u2009{size})"):
            raise ValueError("unexpected article table level or count")
        cell = row[1]
        # The last entry in Table 5 is directly in the cell, without a paragraph.
        lines = list(cell) if len(cell) else [cell]
        if len(lines) != size or (len(cell) and (cell.text or any(p.tag != "p" or p.tail for p in cell))):
            raise ValueError("unexpected article table cell")
        for j, line in enumerate(lines, 1):
            match = re.fullmatch(r"(.+) \(ORPHA:([0-9]+)\)", line.text or "")
            if len(line) or not match:
                raise ValueError("expected an exact name and identifier in the article")
            result.append(Mention(match[2], sources.checked_text(match[1]), level, f"{identifier}:{i}:{j}"))
    return result


def recommendation(root: ET.Element) -> list[Mention]:
    # Check repeated references to the same decision. Count it once.
    found = []
    for paragraph in ("Par22", "Par31", "Par32"):
        node = history.field(root, f"body//p[@id='{paragraph}']")
        text = "".join(node.itertext())
        matches = re.findall(r'ORPHA:([0-9]+) “([^”]+)”', text)
        if len(matches) != 1 or text.count("ORPHA:") != 1:
            raise ValueError("expected one quoted decision per RD-CODE paragraph")
        found.extend(matches)
    if len(set(found)) != 1:
        raise ValueError("inconsistent RD-CODE identifier or wording")
    key, wording = found[0]
    return [Mention(key, sources.checked_text(wording), "36547", "Par22")]


def findings(root: ET.Element) -> list[dict]:
    """Tables 2-4 use article-local references. They are not ORPHAcodes."""
    result = []
    seen = set()
    for table_id, prefix, size in (("Tab2", "S", 16), ("Tab3", "B", 7), ("Tab4", "SC", 33)):
        section = history.field(root, f"body//table-wrap[@id='{table_id}']/table")
        body = history.field(section, "tbody")
        if len(body) != size or [n.text for n in section.findall("thead/tr/th")] != ["Finding", "Definition"]:
            raise ValueError("unexpected finding table columns or count")
        for position, row in enumerate(body, 1):
            if row.tag != "tr" or [cell.tag for cell in row] != ["td", "td"] or len(row[0]):
                raise ValueError("unexpected finding table row")
            key, _, text = (row[0].text or "").partition(": ")
            if key in seen or not re.fullmatch(prefix + r"(?:\.[1-9][0-9]*)+", key):
                raise ValueError("unexpected or repeated article-local reference")
            seen.add(key)
            result.append({"location": f"{table_id}:{position}:1", "article_reference": key,
                           "reported_sha256": digest(sources.checked_text(text)), "state": "needs_human_review"})
    return result


def read(directory: Path, version: str) -> tuple[list[Mention], list[dict], dict]:
    author, doi, published, start = PAPERS[version]
    asset = releases.ORPHA_PAPERS[version]
    root = ET.parse(asset.checked(directory)).getroot()
    meta = history.field(root, "front/article-meta")
    stamp = history.field(meta, "pub-date[@pub-type='epub']")
    actual = date(*(int(history.field(stamp, key).text or "") for key in ("year", "month", "day")))
    licence = history.field(meta, "permissions/license/{http://www.niso.org/schemas/ali/1.0/}license_ref")
    if (root.tag != "article" or root.get("{http://www.w3.org/XML/1998/namespace}lang") != "en"
            or history.field(meta, "article-id[@pub-id-type='pmcid-ver']").text != version
            or history.field(meta, "article-id[@pub-id-type='doi']").text != doi
            or actual.isoformat() != published or licence.text != CC_BY):
        raise ValueError("check article version, language, licence and publication date")
    contribution = history.field(root, "back/notes[@notes-type='author-contribution']/p")
    statement = "".join(contribution.itertext())
    if not statement.strip():
        raise ValueError("missing author contribution statement")
    if version == "PMC12239321.1":
        entries = table(root, "Tab5", (5, 4, 1)) + table(root, "Tab6", (6, 14, 5))
        separate = findings(root)
    else:
        entries = recommendation(root)
        separate = []
    if len({m.code for m in entries}) != len(entries):
        raise ValueError("repeated article identifier")
    return entries, separate, {
        "article": asdict(asset), "citation": f"{author} et al. https://doi.org/{doi}",
        "published": published, "licence": CC_BY, "copyright": f"© The Author(s) {actual.year}",
        "pack_year": start, "contribution_text_sha256": digest(statement),
        "separate_findings_without_orphacodes": len(separate),
    }


def match(mention: Mention, node: ET.Element, year: int) -> dict:
    record = history.record(node, year)
    return {
        "preferred_sha256": digest(record.name), "included": record.included,
        "level": record.level, "level_agrees": record.level == mention.level,
        "exact_preferred": record.name == mention.wording,
        "exact_synonym_positions": [n for n, x in enumerate(sources.orpha_synonyms(node, "en"), 1)
                                    if x.text == mention.wording],
    }


def counts(rows: list[dict], year: int) -> dict:
    present = [row["years"][year] for row in rows if row["years"][year] is not None]
    selected = [r for r in present if r["included"]]
    return {
        "identifiers": len(present), "different_level": sum(not r["level_agrees"] for r in present),
        "preferred": sum(r["exact_preferred"] for r in present),
        "selected": len(selected), "selected_preferred": sum(r["exact_preferred"] for r in selected),
        "selected_synonym_only": sum(bool(r["exact_synonym_positions"]) and not r["exact_preferred"]
                                     for r in selected),
    }


def summary(rows: list[dict], start: int) -> dict:
    def throughout(row: dict) -> bool:
        return all(r and r["included"] and r["level_agrees"] and r["exact_preferred"]
                   for y, r in row["years"].items() if y >= start)

    exact = [r for r in rows if throughout(r)]
    return {
        "reported": len(rows), "years": {y: counts(rows, y) for y in releases.ORPHA_SERIES},
        "selected_preferred_level_since_pack": len(exact),
        "also_absent_before_pack": sum(all(r is None for y, r in row["years"].items() if y < start)
                                       for row in exact),
    }


def analyse(directory: Path, queue: str | None, route: str | None, retrieved: date | None) -> dict:
    if ((route is None) != (retrieved is None) or (route is not None and not queue)
            or (retrieved and retrieved > date.today())):
        raise ValueError("saving a trace requires the review name, --route and the additional inputs' --retrieved date")
    result = {
        "scope": "Publication leads only. No assertion of authorship, rights, clinical suitability or approval.",
        "attribution": history.ATTRIBUTION + " English synonyms and article wording compared without export.",
        "packs": {}, "papers": {},
    }
    papers, separate = {}, []
    for version in PAPERS:
        papers[version], locations, result["papers"][version] = read(directory, version)
        separate.extend({"article": version, **item} for item in locations)
    mentions = [(v, m) for v in papers for m in papers[v]]
    rows = [{"article": v, "location": m.location, "key": "ORPHA:" + m.code, "reported_level": m.level,
             "reported_sha256": digest(m.wording), "years": {}, "state": "needs_human_review"}
            for v, m in mentions]
    for year in releases.ORPHA_SERIES:
        nodes, result["packs"][year] = history.pack(directory, year)
        for row, (_, mention) in zip(rows, mentions, strict=True):
            node = nodes.get(mention.code)
            row["years"][year] = None if node is None else match(mention, node, year)
        del nodes
    for version, paper in result["papers"].items():
        group = [r for r in rows if r["article"] == version]
        paper["comparison"] = summary(group, paper["pack_year"])
        labels = sorted({r["location"].split(":")[0] for r in group})
        if len(labels) > 1:
            paper["by_location"] = {
                label: summary([r for r in group if r["location"].startswith(label + ":")], paper["pack_year"])
                for label in labels
            }
    if queue is None:
        return result
    folder = releases.private_folder(directory, queue, create=False)
    frozen = review.selection(folder)
    sample = review.verified(folder, sources.harvest(directory))
    selected = {r.key: digest(r.description) for r in sample if r.source == "ORPHA"}
    trace = triage.trace_keys(sample)
    if not selected:
        raise ValueError("missing Orphanet sample")
    for row in rows:
        current = row["years"][2026]
        row["in_sample"] = row["key"] in selected
        row["in_first_trace"] = row["key"] in trace
        if row["in_sample"] and (not current or not current["included"]
                                 or current["preferred_sha256"] != selected[row["key"]]):
            raise ValueError("publication comparison disagrees with the current sample")
    keys = {r["key"] for r in rows}
    result["review"] = {
        "orpha_rows": len(selected), "reported_identifiers": len(keys & selected.keys()),
        "trace_rows": len(trace), "reported_in_trace": len(keys.intersection(trace)),
    }
    first = json.loads((folder / "manifest.json").read_bytes())["retrieved"]
    frozen.check()
    if route is not None:
        dates = {y: first if y in (2019, 2026) else retrieved.isoformat() for y in releases.ORPHA_SERIES}
        if (any(dates[y] < info["extracted"] for y, info in result["packs"].items())
                or any(retrieved.isoformat() < info["published"] for info in result["papers"].values())):
            raise ValueError("retrieval predates source extraction or publication")
        dest = releases.private_folder(folder, route, create=True)
        output = dest / "locations.jsonl"
        triage.write_jsonl(output, iter(rows))
        other = dest / "findings.jsonl"
        triage.write_jsonl(other, iter(separate))
        meta = {"schema": 1, **result, "packs_retrieved": dates, "articles_retrieved": retrieved.isoformat(),
                "review_manifest_sha256": frozen.checksums["manifest.json"],
                "selection_sha256": frozen.checksums["trace-first.txt"],
                "locations_sha256": releases.digest(output), "findings_sha256": releases.digest(other)}
        (dest / "manifest.json").write_bytes(triage.manifest_bytes(meta))
        result["route"] = str(dest)
    return result
