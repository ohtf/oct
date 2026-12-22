<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Open-source candidate pilot

The first run on 22 December 2026 produced 40,772 unreviewed rows with 39,550 distinct normalised spellings. Only 798 of the most frequent 20,000 English GP identifiers had a wording match. The next source investigation should prioritise observations, findings and procedures. Adding more disease catalogues alone would miss much of that work.

**For local research only.** No row has been approved for adoption. None of these commands allocates an `oct` identifier, edits `terms/` or transfers a review to a server. Do not add patient data. Never commit the downloads, the queue or material derived from protected comparator content.

## Reproduce the harvest

Use Python 3.13 from the checkout root. The pilot uses the standard library. Only `fetch` makes network requests. It retrieves the specified group into `.private/pilot/`, verifies lengths and SHA-256 against [the release register](../tools/pilot/releases.py) and refuses to replace changed inputs. Some URLs roll forward. If a check fails, verify the new release, authorship, rights, exclusions and field layout before changing the register.

```bash
python -m tools.pilot fetch candidates
python -m tools.pilot candidates
python -m tools.pilot candidates --queue first-review --sample 500 --retrieved "$(date -u +%F)"
```

Use the actual download date for `--retrieved`. The example assumes all releases were retrieved today. Give each new review a new directory. Omit `--sample` for the full pool. The sample takes one row per source in rotation, in SHA-256 order of the source-qualified identifier within each source. The first 500 contain 125 from each source. This oversamples the smaller sources deliberately. Weight by source mix before forecasting from a sample.

`manifest.json` links each source to its version, file, hash, source field, language, licence evidence, attribution and historical snapshot where available. Verify `queue_sha256` before review. Each line in `candidates.jsonl` records the source key and verbatim description. A key like `prefix:source_id` belongs to the source. Even an exact match needs a reviewer. Compare the surrounding meanings, units, qualifiers, jurisdiction, human authorship and evidence for both the concept and the wording.

| Source | Selected rows | Same identifier and wording in 2019 | Selection |
| --- | ---: | ---: | --- |
| [Symptom Ontology](https://github.com/DiseaseOntology/SymptomOntology/releases/tag/v2026-07-30) | 895 | 821 | Native active `SYMP` names, [CC0](https://github.com/DiseaseOntology/SymptomOntology/blob/v2026-07-30/License) |
| [Human Disease Ontology](https://github.com/DiseaseOntology/HumanDiseaseOntology/releases/tag/v2026-11-30) | 12,468 | 9,079 | Native active `DOID` names from the base file, [CC0](https://github.com/DiseaseOntology/HumanDiseaseOntology/blob/v2026-11-30/LICENSE) |
| [Orphanet](https://www.orphacode.org/pack-nomenclature/) | 6,316 | 4,892 | English name, active, flag 1, disorder level, [CC BY 4.0](https://www.orphacode.org/legal-notice/) |
| [RxNorm Current Prescribable Content](https://www.nlm.nih.gov/research/umls/rxnorm/docs/rxnormfiles.html) | 21,093 | Unchecked | NLM normalised English strings only, unsuppressed, `IN`, `MIN`, `PIN`, `DF`, `SCD`. Preserve RXCUI, RXAUI and type. [US public domain](https://www.nlm.nih.gov/research/umls/rxnorm/docs/termsofservice.html) |

For historical checks compare the active native names in [SYMP](https://github.com/DiseaseOntology/SymptomOntology/tree/3e608fc859ddac8aa09b4b370845ea295ed81323) and [DOID](https://github.com/DiseaseOntology/HumanDiseaseOntology/tree/db7df3ba24270dcb20368beeeec79b9004173f8f) and all English [Orphanet names](https://www.orphacode.org/data/previous_versions/Orphanet_Nomenclature_Pack_EN_2019.zip). A matching pair establishes only that both endpoints contained the same string and identifier. It cannot prove continuous identity, rights or human authorship. Check generated composites and third-party inputs individually or obtain a statement covering a precise set of fields.

The extractor omits imported classes, maps, alternate names, definitions, branded RxNorm types and packs. It keeps source wording intact, including a non-breaking space flagged for review. The comparison key uses NFC, Unicode case folding and folded whitespace. There are 1,221 spellings shared by multiple candidates. Word order and capitalisation can change meaning. The second index sorts whitespace-delimited tokens to suggest further comparisons. Neither index merges records.

Three warm runs took 2.12, 2.40 and 2.27 seconds to verify local inputs, extract, index and write the full queue on one development machine. This excludes downloading, engineering, evidence review and clinical work. Time authoring and independent review separately. Record minutes, conflicts, adjudication, exclusions and rework for every candidate, including rejected ones. Forecast person-hours as `target accepted meanings × mean person-minutes per candidate / (60 × acceptance fraction)`.

## How much of the recorded wording is present?

Run the aggregate comparison separately from candidate selection. The inputs are the [public NHS England usage files](coverage.md). Only inspect aggregate output. No comparator text, cross-map, ranked list or record-level gap report leaves the comparison.

```bash
python -m tools.pilot fetch gp
python -m tools.pilot overlap
```

Remove one final space and parenthesised suffix from each 2025-26 GP description if present, then compare the key above against the full candidate pool. Count each GP identifier once even if multiple candidates match. The denominator and rounding assumptions are in [the coverage benchmark](coverage.md).

| Scope | Identifiers with a wording match | Identifiers in scope | Estimated share of additions with a wording match |
| --- | ---: | ---: | ---: |
| All | 4,449 | 174,909 | 1.324% |
| Current top 20,000 | 798 | 20,000 | 1.316% |
| Disorder | 3,017 | 54,122 | 32.870% |
| Finding | 239 | 31,426 | 2.586% |
| Observable entity | 4 | 11,199 | 0.066% |
| Procedure | 2 | 36,734 | 0.031% |

Spelling variants, omitted synonyms and differences in granularity hide genuine matches. Removing the suffix, folding case or sharing a spelling can introduce false matches. Only 720 of the 798 matches in the top 20,000 have just one candidate, which can still be wrong. These figures give neither a lower nor an upper bound on clinical coverage. Keep evaluation independent of authoring.

## Medicines: separate the ingredient from the presentation

```bash
python -m tools.pilot fetch dispensing
python -m tools.pilot dispensing
```

Sum `ITEMS` in [NHSBSA October 2026 Prescription Cost Analysis](https://opendata.nhsbsa.net/api/3/action/package_show?id=prescription-cost-analysis-pca-monthly-data) by original BNF presentation before any join. Compare direct and generic-equivalent keys separately to the [same month's mapping](https://opendata.nhsbsa.net/api/3/action/package_show?id=bnf-snomed-mapping). Filter to `Presentation` and `VMP`. Every original presentation contributes once per scenario. Keep absent and multi-valued links, including two conflicting generic keys, in the denominator.

Of 120,111,024 items across 20,736 presentations and 1,779 chemical codes, 80.63% of items had a single virtual product link directly and 95.79% via the reported generic equivalent. In the latter analysis 85,296,270 items (71.01% of all items) had a single link and a virtual therapeutic moiety name with the same normalised spelling as a selected RxNorm ingredient string. This says nothing about dose, strength, form, route, availability, substitutability or safe prescribing. Never infer an exact medicine match from this test.

## Source notices

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). NHSBSA Copyright 2021-2026. This AI-assisted analysis uses NHSBSA data and has not been reviewed or approved by NHSBSA.

ORPHAcode.org: Data and tools to implement the Orphanet nomenclature of rare diseases. © INSERM 1999. Available on <https://www.orphacode.org/>. Data versions July 2019 and July 2026. Orphanet © 2019, 2026. Accessed 22 December 2026. English preferred names selected verbatim for comparison; other fields omitted. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The outputs may not reflect Orphanet data accurately. Orphanet is not responsible for their quality.

**The historical RxNorm snapshot does not reflect the most current or accurate data available from NLM.** This product uses publicly available data courtesy of the U.S. National Library of Medicine (NLM), National Institutes of Health, Department of Health and Human Services; NLM is not responsible for the product and does not endorse or recommend this or any other product. Nelson SJ, Zeng K, Kilbourne J, Powell T, Moore R. [Normalized names for clinical drugs: RxNorm at 6 years](https://doi.org/10.1136/amiajnl-2011-000116). J Am Med Inform Assoc. 2011 Jul-Aug;18(4):441-8.
