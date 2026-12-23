# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Triage published names in the eight other Orphanet packs. No generated text."""

import json
from collections import Counter
from dataclasses import asdict
from datetime import date
from pathlib import Path

from . import releases, sources, triage

ACTIVE = {
    "cs": "Aktivní", "de": "Aktiv", "es": "Activo", "fr": "Active",
    "it": "Attivo", "nl": "Active", "pl": "Aktualna", "pt": "Activo",
}


def screen(path: Path, language: str, english: dict[str, str]) -> dict[str, dict]:
    """The English disorder-level set fixes the denominator for every language."""
    results = {code: {"state": "absent"} for code in english}
    for code, record in sources.orpha_records(path, language):
        if code not in english:
            continue
        level = record.find("ClassificationLevel")
        names = record.findall("Name")
        if (level is None or level.get("id") != "36547" or record.findtext("FlagValue") != "1"
                or record.findtext("Totalstatus") != ACTIVE[language]):
            raise ValueError(f"{language}: conflicting disorder-level status")
        if len(names) != 1 or len(names[0]):
            raise ValueError(f"{language}: expected one simple preferred name")
        lang = names[0].get("lang")
        if lang == "en":
            results[code] = {"state": "english_fallback"}
            continue
        if lang != language:
            raise ValueError(f"{language}: unexpected declared language")
        try:
            text = sources.checked_text(names[0].text or "")
        except ValueError:
            results[code] = {"state": "quarantined_text"}
            continue
        results[code] = {
            "state": "needs_bilingual_review",
            "description": text,
            "same_spelling_as_english": triage.spelling(text) == triage.spelling(english[code]),
            "non_breaking_space": "\u00a0" in text,
        }
    return results


def analyse(directory: Path, name: str | None, retrieved: date | None) -> dict:
    if ((name is None) != (retrieved is None) or name == ""
            or (retrieved and not sources.review_from("ORPHA") <= retrieved <= releases.today())):
        raise ValueError("saving translations requires --queue NAME and the actual --retrieved date")
    english = sources.orpha_names(releases.ORPHANET.checked(directory), historical=False)
    other = {
        lang: screen(asset.checked(directory), lang, english)
        for lang, asset in releases.LANGUAGES.items()
    }
    totals = {}
    for language, records in other.items():
        states = Counter(row["state"] for row in records.values())
        totals[language] = {
            "states": states,
            "same_spelling_as_english": sum(bool(row.get("same_spelling_as_english")) for row in records.values()),
        }
    result = {
        "measure": "source names by declared language; no translation validated",
        "english_disorders": len(english),
        "other_languages": totals,
        "all_eight_available_for_review": sum(
            all("description" in records[key] for records in other.values()) for key in english
        ),
    }
    if name:
        folder = releases.private_folder(directory, name, create=True)
        path = folder / "translations.jsonl"
        triage.write_jsonl(path, (
            {"key": f"ORPHA:{code}", "en": {"description": english[code], "state": "needs_human_review"},
             **{lang: records[code] for lang, records in other.items()}}
            for code in sorted(english)
        ))
        source = sources.SOURCES["ORPHA"]
        metadata = {
            "schema": 1, "purpose": "Local research only. Verify each language independently.",
            "retrieved": retrieved.isoformat(), "release": source.release,
            "licence": source.licence, "licence_url": source.licence_url,
            "attribution": sources.orpha_notice(translations=True),
            "field": source.field,
            "assets": {lang: asdict(asset) for lang, asset in {"en": releases.ORPHANET, **releases.LANGUAGES}.items()},
            "queue_sha256": releases.digest(path),
            "rows": len(english),
        }
        (folder / "manifest.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", "utf-8")
        result["queue"] = str(folder)
    return result
