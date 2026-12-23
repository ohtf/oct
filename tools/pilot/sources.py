# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Restricted, release-specific projections for human screening."""

import re
import unicodedata
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from zipfile import ZipFile

from . import investigations, releases


def orpha_notice(*, translations: bool = False) -> str:
    dates = "version July 2026. Orphanet © 2026" if translations else (
        "versions July 2019 and July 2026. Orphanet © 2019, 2026"
    )
    languages = "Multilingual" if translations else "English"
    return (
        "ORPHAcode.org: Data and tools to implement the Orphanet nomenclature of rare diseases. "
        f"© INSERM 1999. Available on https://www.orphacode.org/ Data {dates}. "
        f"{languages} preferred names selected verbatim. Other fields omitted. "
        "https://creativecommons.org/licenses/by/4.0/ Outputs may not reflect Orphanet data accurately. "
        "Orphanet is not responsible for their quality."
    )


@dataclass(frozen=True)
class Source:
    title: str
    release: str
    asset: releases.Asset
    licence: str
    licence_url: str
    field: str
    language: str
    attribution: str
    history: releases.Asset | None = None


SOURCES = {
    "SYMP": Source(
        "Symptom Ontology", "v2026-07-30", releases.SYMP, "CC0-1.0",
        "https://github.com/DiseaseOntology/SymptomOntology/blob/v2026-07-30/License",
        "Term.name", "en", "Symptom Ontology, Disease Ontology team.", releases.SYMP_2019,
    ),
    "DOID": Source(
        "Human Disease Ontology", "v2026-11-30", releases.DOID, "CC0-1.0",
        "https://github.com/DiseaseOntology/HumanDiseaseOntology/blob/v2026-11-30/LICENSE",
        "Term.name", "en", "Human Disease Ontology, Disease Ontology team.", releases.DOID_2019,
    ),
    "ORPHA": Source(
        "Orphanet nomenclature", "July 2026", releases.ORPHANET, "CC-BY-4.0",
        "https://www.orphacode.org/legal-notice/", "DisorderList/Disorder/Name", "en",
        orpha_notice(), releases.ORPHANET_2019,
    ),
    "RXNORM": Source(
        "RxNorm Current Prescribable Content", "2026-12-07", releases.RXNORM, "US public domain",
        "https://www.nlm.nih.gov/research/umls/rxnorm/docs/termsofservice.html",
        "rrf/RXNCONSO.RRF:STR", "en-US",
        "Historical snapshot. Does not reflect the most current/accurate data available from NLM. "
        "This product uses publicly available data courtesy of the U.S. National Library of Medicine (NLM), "
        "National Institutes of Health, Department of Health and Human Services; NLM is not responsible "
        "for the product and does not endorse or recommend this or any other product. "
        "Nelson SJ et al. Normalized names for clinical drugs: RxNorm at 6 years. "
        "J Am Med Inform Assoc. 2011;18(4):441-8. doi:10.1136/amiajnl-2011-000116.",
    ),
}


@dataclass(frozen=True, kw_only=True)
class EditedSource(Source):
    edits: releases.Asset


INVESTIGATIONS = {
    "OBI": EditedSource(
        "Ontology for Biomedical Investigations", "2026-11-03", releases.OBI, "CC-BY-4.0",
        "https://github.com/obi-ontology/obi/blob/v2026-11-03/LICENSE",
        "owl:Class/rdfs:label, confirmed in obi-edit.owl", "en",
        "OBI contributors, https://obi-ontology.org/. Releases 2019-11-12 and 2026-11-03. "
        "Selected labels verbatim, other fields omitted. CC BY 4.0. Bandrowski et al., "
        "The Ontology for Biomedical Investigations. PLOS ONE 2016;11:e0154556. "
        "https://doi.org/10.1371/journal.pone.0154556",
        releases.OBI_2019, edits=releases.OBI_EDIT,
    ),
    "NCIT": Source(
        "NCI Thesaurus", "26.11e", releases.NCIT, "CC-BY-4.0",
        releases.NCI + "ThesaurusTermsofUse.htm", "Thesaurus.owl:P108 with matching P90 NCI PT", "en-US",
        "NCI Thesaurus™ was originally published by the National Cancer Institute, Enterprise Vocabulary "
        "Services, Center for Biomedical Informatics and Information Technology, Maryland, USA. "
        "https://evs.nci.nih.gov/thesaurus-downloads. Selected 26.11e preferred names verbatim, "
        "other fields omitted. Historical comparison with 19.12e. CC BY 4.0. No NCI endorsement.",
        releases.NCIT_2019,
    ),
}
POOLS = {"initial": SOURCES, "investigations": INVESTIGATIONS}
ALL_SOURCES = {**SOURCES, **INVESTIGATIONS}


def release_date(name: str, source: Source | None = None) -> str:
    """Nominal edition date retained in the original schema 1 scope fingerprints."""
    source = source or ALL_SOURCES[name]
    if name == "NCIT":
        latest = max(releases.NCIT_SERIES)
        if releases.NCIT_SERIES[latest] != (source.release, source.asset):
            raise ValueError("NCI selection differs from the current release")
        return latest
    if name == "ORPHA" and source.release == "July 2026":
        return "2026-07-01"  # Published month, not the earlier XML extraction date.
    return source.release.removeprefix("v")


# Edition-specific publication and archive checks, separate from the frozen
# manifests and historical series keys. See spec/pilot.md#dates-for-the-pinned-files.
LATER_DATES = {
    ("SYMP", "v2026-07-30"): date(2026, 7, 31),
    ("ORPHA", "July 2026"): date(2026, 9, 11),
    ("OBI", "2026-11-03"): date(2026, 11, 18),
    ("NCIT", "26.11e"): date(2026, 12, 2),
}


def review_from(name: str, source: Source | None = None) -> date:
    """Minimum for these bytes. A custodian still checks availability and actual dates."""
    source = source or ALL_SOURCES[name]
    nominal = date.fromisoformat(release_date(name, source))
    return max(nominal, LATER_DATES.get((name, source.release), nominal))


def pool_date(entries: dict[str, Source]) -> date:
    return max(review_from(k, s) for k, s in entries.items())


def catalogue(prefixes: set[str], retrieved: date) -> dict[str, Source]:
    """A review has a single set of releases and a single retrieval date."""
    for entries in POOLS.values():
        if prefixes and prefixes <= entries.keys():
            # The manifest covers the full pool, including unsampled neighbours.
            if retrieved < pool_date(entries):
                raise ValueError("retrieval predates a candidate release")
            return entries
    raise ValueError("choose a single registered source pool for each review")


@dataclass(frozen=True, slots=True)
class Candidate:
    source: str
    source_id: str
    description: str
    same_in_2019: bool | None
    atom: str | None = None
    kind: str | None = None

    @property
    def key(self) -> str:
        return f"{self.source}:{self.source_id}"


def checked_text(value: str) -> str:
    # Two July 2026 Orphanet names contain an internal no-break space. Keep it
    # verbatim in provenance and flag it for review instead of changing the name.
    if (value != value.strip() or not value.replace("\u00a0", " ").isprintable()
            or not any(not c.isspace() and not unicodedata.category(c).startswith("M")
                       and c not in "\u115f\u1160\u2800\u3164\uffa0" for c in value)):
        raise ValueError("expected one non-empty printable description")
    return value


@dataclass(frozen=True, slots=True)
class OboRecord:
    name: str
    name_line: int
    creator_line: int | None
    date_line: int | None
    has_reference: bool


def obo_entries(text: str, prefix: str, path: str) -> Iterator[tuple[str, int, OboRecord | None]]:
    """Locate native identifiers. An obsolete stanza has no eligible description."""
    seen = set()
    offset = 0
    for stanza in re.split(r"(?m)^\[", text):
        first = offset + 1
        offset += stanza.count("\n")
        if not stanza.startswith("Term]\n"):
            continue
        fields = {}
        locations = {}
        referenced = False
        for number, line in enumerate(stanza.split("\n")[1:], first + 1):
            tag, _, value = line.partition(": ")
            if tag in {"id", "name", "is_obsolete", "created_by", "creation_date"}:
                if tag in fields:
                    raise ValueError(f"{path}: repeated {tag}")
                fields[tag] = value
                if value.strip():
                    locations[tag] = number
            if (tag == "xref" and value.strip()) or (tag == "property_value" and value.startswith("skos:")):
                referenced = True
        code = fields.get("id", "")
        if not code.startswith(prefix + ":"):
            if not code:
                raise ValueError(f"{path}: missing class identifier")
            continue
        local = code.removeprefix(prefix + ":")
        if not re.fullmatch("[0-9]+", local) or local in seen:
            raise ValueError(f"{path}: bad or repeated native identifier")
        seen.add(local)
        obsolete = fields.get("is_obsolete", "false")
        if obsolete not in {"true", "false"}:
            raise ValueError(f"{path}: invalid obsolete flag")
        if obsolete == "true":
            yield local, locations["id"], None
            continue
        name = checked_text(fields.get("name", ""))
        if any(c in name for c in "\\!{}"):
            raise ValueError(f"{path}: unsupported OBO syntax in name")
        yield local, locations["id"], OboRecord(name, locations["name"], locations.get("created_by"),
                                                locations.get("creation_date"), referenced)


def obo_records(path: Path, prefix: str) -> dict[str, OboRecord]:
    """Read plain OBO names. Retain locations of evidence, never aliases or maps."""
    entries = obo_entries(path.read_text(encoding="utf-8"), prefix, path.name)
    records = {code: item for code, _, item in entries if item is not None}
    if not records:
        raise ValueError(f"{path}: missing native classes")
    return records


def obo_names(path: Path, prefix: str) -> dict[str, str]:
    return {key: record.name for key, record in obo_records(path, prefix).items()}


def orpha_xml(path: Path, member: str) -> bytes:
    """Never select one of several members with the same name."""
    with ZipFile(path) as archive:
        if archive.namelist().count(member) != 1:
            raise ValueError(f"{path.name}: expected a single Orphanet nomenclature file")
        return archive.read(member)


def orpha_records(path: Path, lang: str = "en", *, historical: bool = False) -> Iterator[tuple[str, ET.Element]]:
    """Read exact archive members after release verification; ignore all associations."""
    member = "ORPHAnomenclature_en.xml" if historical else f"ORPHAnomenclature_{lang}_2026.xml"
    root = ET.fromstring(orpha_xml(path, f"Orphanet_Nomenclature_Pack_{lang.upper()}/" + member))
    lists = root.findall("DisorderList")
    if len(lists) != 1 or not len(lists[0]) or str(len(lists[0])) != lists[0].get("count"):
        raise ValueError("unexpected Orphanet record count")
    yield from direct_records(lists[0], historical=historical)


def direct_records(records: ET.Element, *, historical: bool) -> Iterator[tuple[str, ET.Element]]:
    """Ignore nested records and links to other classifications."""
    seen = set()
    key = "OrphaNumber" if historical else "OrphaCode"
    for record in records:
        values = record.findall(key)
        code = values[0].text if len(values) == 1 and not len(values[0]) else None
        if record.tag != "Disorder" or not re.fullmatch("[0-9]+", code or "") or code in seen:
            raise ValueError("missing or repeated Orphanet identifier")
        seen.add(code)
        yield code, record


def english_name(record: ET.Element) -> str:
    labels = record.findall("Name")
    if len(labels) != 1 or labels[0].get("lang") != "en" or len(labels[0]):
        raise ValueError("expected a single English preferred name")
    return checked_text(labels[0].text or "")


def orpha_synonyms(record: ET.Element, lang: str) -> Iterator[ET.Element]:
    """Keep the declared language and original order, including English fallbacks."""
    lists = record.findall("SynonymList")
    if len(lists) != 1 or lists[0].attrib != {"count": str(len(lists[0]))}:
        raise ValueError("unexpected Orphanet synonym list or count")
    for item in lists[0]:
        if (item.tag != "Synonym" or len(item) or item.attrib.keys() != {"lang"}
                or item.get("lang") not in {lang, "en"}):
            raise ValueError("unexpected Orphanet synonym or language")
        yield item


def orpha_names(path: Path, *, historical: bool) -> dict[str, str]:
    names = {}
    for code, record in orpha_records(path, historical=historical):
        if not historical and (
            record.findtext("Totalstatus") != "Active"
            or record.findtext("FlagValue") != "1"
            or record.findtext("ClassificationLevel/Name") != "Disorder"
        ):
            continue
        names[code] = english_name(record)
    return names


def rxnorm_records(path: Path) -> Iterator[tuple[int, Candidate]]:
    """Allow only NLM normalised generic fields in the prescribable subset."""
    member = "rrf/RXNCONSO.RRF"
    concepts, atoms = set(), set()
    with ZipFile(path) as archive:
        if archive.namelist().count(member) != 1:
            raise ValueError(f"{path.name}: expected one {member}")
        with archive.open(member) as stream:
            for n, raw in enumerate(stream, 1):
                row = raw.decode("utf-8").removesuffix("\n").removesuffix("\r").split("|")
                if len(row) != 19 or row[-1]:
                    raise ValueError(f"malformed RRF at line {n}")
                if (row[11] != "RXNORM" or row[1] != "ENG" or row[16] != "N"
                        or row[12] not in releases.RX_TYPES):
                    continue
                if (not all(re.fullmatch("[0-9]+", row[i]) for i in (0, 7))
                        or row[0] in concepts or row[7] in atoms or row[13] != row[0] or row[17] != "4096"):
                    raise ValueError(f"check RxNorm identifiers and prescribable content flag at line {n}")
                concepts.add(row[0])
                atoms.add(row[7])
                yield n, Candidate("RXNORM", row[0], checked_text(row[14]), None, row[7], row[12])


def rxnorm(path: Path) -> Iterator[Candidate]:
    for _, row in rxnorm_records(path):
        yield row


def harvest(directory: Path, pool: str = "initial") -> list[Candidate]:
    if pool not in POOLS:
        raise ValueError("unknown candidate pool")
    candidates = []
    for prefix, source in POOLS[pool].items():
        current = source.asset.checked(directory)
        if prefix == "RXNORM":
            candidates.extend(rxnorm(current))
            continue
        old = source.history.checked(directory)
        if prefix in INVESTIGATIONS:
            rows = (investigations.obi(current, source.edits.checked(directory), old)
                    if isinstance(source, EditedSource) else investigations.ncit(current, old))
            candidates.extend(Candidate(prefix, code, checked_text(name), same, kind=kind)
                              for code, name, same, kind in rows)
            continue
        if prefix == "ORPHA":
            names = orpha_names(current, historical=False)
            history = orpha_names(old, historical=True)
        else:
            names = obo_names(current, prefix)
            history = obo_names(old, prefix)
        candidates.extend(
            Candidate(prefix, code, name, history.get(code) == name)
            for code, name in names.items()
        )
    if {c.source for c in candidates} != POOLS[pool].keys():
        raise ValueError("no eligible candidates in a pinned source")
    if len({c.key for c in candidates}) != len(candidates):
        raise ValueError("multiple descriptions for an upstream identifier")
    return sorted(candidates, key=lambda c: c.key)
