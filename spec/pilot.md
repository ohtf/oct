<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Open-source candidate pilot

Six sources yielded 46,585 unreviewed rows with 45,294 distinct normalised spellings. Only 883 of the most frequent 20,000 English GP identifiers had a wording match. Even after adding [investigations and findings](#investigations-and-findings), fewer than 1% of the **distinct identifiers** in each of the `observable entity` and `procedure` groups matched. A [separate test on Scottish laboratory lists](laboratories.md) found nine matching spellings out of 112.

Three [measurement and action ontologies](measurements.md) brought the share of GP observation additions with matching wording to about 33% in a separate comparison. Keep them outside both review pools. The strongest lead for observations has conflicting licence notices.

These figures use preferred names. [Adding alternative descriptions](alternatives.md) to the six raised the GP top 20,000 matches from 883 to 1,177. Across the whole file 188 matches previously unique on both sides became ambiguous. Evaluate alternatives separately before assigning any review time to them.

**For local research only.** No row has been approved for adoption. None of these commands allocates an `oct` identifier, edits `terms/` or transfers a review to a server. Do not add patient data. Never commit the downloads, the queue or material derived from protected comparator content.

**Courtesy of the U.S. National Library of Medicine.** RxNorm Current Prescribable Content, 7 December 2026 and [earlier releases](#check-19-rxnorm-releases). These fixed comparisons do not reflect the most current or accurate data available from NLM. No endorsement implied. Keep the [source notices](#source-notices) with the results and check [publication and disclosure](publication.md) before sharing anything.

## Reproduce the harvest

Use Python 3.13 from the checkout root. `gaps`, `alternatives`, `revision` and the separate [original authoring pilot](authoring.md) need the [installed Python bindings](../tools/README.md#python-313). Check rights before obtaining any inputs. Run `fetch GROUP --list` offline first. Place the [separately obtained Orphanet packs](#orphanet-packs) under `.private/pilot/` with the indicated filenames. `fetch GROUP` checks these before downloading any other missing files. It verifies lengths and SHA-256 against [the release register](../tools/pilot/releases.py) and refuses to replace changed inputs. Some URLs roll forward. If a check fails, verify the new release, authorship, rights, exclusions and field layout before changing the register.

```bash
python -m tools.pilot fetch candidates --list
# Check permission and supply every input marked "separate": true.
python -m tools.pilot fetch candidates
python -m tools.pilot candidates
python -m tools.pilot candidates --queue first-review --sample 500 --retrieved "$(date -u +%F)"
```

Use the actual UTC download date for `--retrieved`. The example assumes all releases were retrieved today. Give each new review a new directory. Omit `--sample` for the full pool. The sample takes one row per source in rotation, in SHA-256 order of the source-qualified identifier within each source. The first 500 contain 125 from each source. This oversamples the smaller sources deliberately. Weight by source mix before forecasting from a sample.

`manifest.json` links each source to its version, file, hash, source field, language, licence evidence, attribution and historical snapshot where available. Verify `queue_sha256` before review. Each line in `candidates.jsonl` records the source key and verbatim description. A key like `prefix:source_id` belongs to the source. Even an exact match needs a reviewer. Compare the surrounding meanings, units, qualifiers, jurisdiction, human authorship and evidence for both the concept and the wording.

| Source | Selected rows | Same identifier and wording in 2019 | Selection |
| --- | ---: | ---: | --- |
| [Symptom Ontology](https://github.com/DiseaseOntology/SymptomOntology/releases/tag/v2026-07-30) | 895 | 821 | Native active `SYMP` names, [CC0](https://github.com/DiseaseOntology/SymptomOntology/blob/v2026-07-30/License) |
| [Human Disease Ontology](https://github.com/DiseaseOntology/HumanDiseaseOntology/releases/tag/v2026-11-30) | 12,468 | 9,079 | Native active `DOID` names from the base file, [CC0](https://github.com/DiseaseOntology/HumanDiseaseOntology/blob/v2026-11-30/LICENSE) |
| [Orphanet](#orphanet-packs) | 6,316 | 4,892 | English name, active, flag 1, disorder level, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [RxNorm Current Prescribable Content](https://www.nlm.nih.gov/research/umls/rxnorm/docs/rxnormfiles.html) | 21,093 | [6,100](#check-19-rxnorm-releases) in a separate check | NLM normalised English strings only, unsuppressed, `IN`, `MIN`, `PIN`, `DF`, `SCD`. Preserve RXCUI, RXAUI and type. [US public domain](https://www.nlm.nih.gov/research/umls/rxnorm/docs/termsofservice.html) |

For historical checks compare the active native names in [SYMP](https://github.com/DiseaseOntology/SymptomOntology/tree/3e608fc859ddac8aa09b4b370845ea295ed81323) and [DOID](https://github.com/DiseaseOntology/HumanDiseaseOntology/tree/db7df3ba24270dcb20368beeeec79b9004173f8f) and all English names in the [2019 Orphanet pack](#orphanet-packs). A matching pair establishes only that both endpoints contained the same string and identifier. Check the [SYMP and DOID editor files](#trace-symp-and-doid-names) and [Orphanet releases](#check-eight-orphanet-releases) for intermediate changes. Check generated composites and third-party inputs individually or obtain a statement covering a precise set of fields.

The extractor omits imported classes, maps, alternate names, definitions, branded RxNorm types and packs. It keeps source wording intact, including a non-breaking space flagged for review. The comparison key uses NFC, Unicode case folding and folded whitespace. There are 1,221 spellings shared by multiple candidates. Word order and capitalisation can change meaning. The second index sorts whitespace-delimited tokens to suggest further comparisons. Neither index merges records.

Three warm runs took 2.12, 2.40 and 2.27 seconds to verify local inputs, extract, index and write the full queue on one development machine. This excludes downloading, engineering, evidence review and clinical work. Time authoring and independent review separately. Record minutes, conflicts, adjudication, exclusions and rework for every candidate, including rejected ones. Forecast person-hours as `target accepted meanings × mean person-minutes per candidate / (60 × acceptance fraction)`.

### Dates for the pinned files

An edition label can precede publication or a change to its container. Use these minimum dates for this pilot. They are conservative checks on the exact inputs. Use UTC dates for retrieval and review. Preserve the dates and offsets on external records. If a date lacks a time zone and the order matters, seek confirmation. Check actual availability, the download record and the order of events on the same day independently.

| Source | Edition | Accept from | Evidence checked on 23 December 2026 |
| --- | --- | --- | --- |
| SYMP | v2026-07-30 | 2026-07-31 | [GitHub publication](https://api.github.com/repos/DiseaseOntology/SymptomOntology/releases/tags/v2026-07-30) at 01:00:53 UTC |
| DOID | v2026-11-30 | 2026-11-30 | [GitHub publication](https://api.github.com/repos/DiseaseOntology/HumanDiseaseOntology/releases/tags/v2026-11-30) at 23:31:32 UTC |
| Orphanet | July 2026 | 2026-09-11 | All nine [pinned packs](#orphanet-packs) contain a pack description dated 11 September in the ZIP directory. The English XML extracted on 23 June also matches the file in the [2 July repository revision](https://github.com/orphanet-rare-diseases-issues/RD-CODE/tree/83dcd6e8ea4e84888b7f4598bdc10166e455d9e7). |
| RxNorm | 7 December 2026 | 2026-12-07 | [Current Prescribable Content release notes](https://www.nlm.nih.gov/research/umls/rxnorm/docs/2026/rxnorm_releasenotes_prescribe_12072026.html) |
| OBI | 2026-11-03 | 2026-11-18 | [GitHub publication](https://api.github.com/repos/obi-ontology/obi/releases/tags/v2026-11-03) at 16:17:12 UTC |
| NCI Thesaurus | 26.11e | 2026-12-02 | [Editing completed](https://evs.nci.nih.gov/ftp1/NCI_Thesaurus/ReadMe.txt) on 30 November. The asserted OWL and cumulative history ZIPs have `Last-Modified` times of 16:11:08 and 16:11:18 UTC on 2 December. The OWL member is dated 1 December and the history member 2 December. |

ZIP member dates lack a time zone. They and HTTP modification dates can change on repackaging. Neither establishes first publication or the origin of a description. If earlier evidence concerns a different container, retain it as a lead and seek confirmation for these exact files. Check dates again on any change to the [register](../tools/pilot/releases.py).

When creating or checking a queue, apply the latest minimum across the entire manifest, including unsampled sources. Use the same rule for checks against both pools and for the nine language packs. The additional 2020-25 English packs used for historical traces include a pack description dated 2 July 2025, after the June extraction. The article check also requires publication of both papers. Keep the original dates and digests of the endpoints.

## Investigations and findings

The separate 23 December 2026 pool tests whether two more sources help with the weak areas. Keep its review separate from the first 500. Running the following commands leaves the first queue and its release manifest unchanged.

```bash
python -m tools.pilot fetch investigations
python -m tools.pilot candidates --pool investigations --queue investigations-2026 --sample 250 --retrieved "$(date -u +%F)"
python -m tools.pilot review investigations-2026 --pool investigations
python -m tools.pilot gaps --pool investigations --lang en-GB
```

The [OBI editing guide](https://github.com/obi-ontology/obi/blob/v2026-11-03/README.md) distinguishes imports, templates and the editor file. The [base release](https://github.com/obi-ontology/obi/tree/v2026-11-03/views) has 4,296 native non-deprecated classes with a label. Of these, 1,216 match the editor file. Require an identical native identifier and label, a non-empty term editor annotation and no `source` element on the editor class. Accept only untagged or English labels. After the additional screen below, 1,092 remain. Of those, 959 matched the [November 2019 release](https://github.com/obi-ontology/obi/tree/c81475c7edcdff96b0ee3ff320d4ea73fc9089b5) by identifier and label. OBI covers research methods, devices and objectives as well as investigations. An editor annotation alone cannot establish who wrote a label.

For the [NCI Thesaurus](https://evs.nci.nih.gov/thesaurus-downloads), read the asserted 26.11e OWL release only. Of the classes with no concept status, 42,413 have one of seven selected semantic types. Exclude classes with a contributing source, subset, map, alternative definition, deprecation marker or multiple types. Require the preferred name (`P108`) as a full synonym (`P90`) with an exact annotation for that subject, property and text, term type `PT` and source `NCI`. Exclude multiple NCI preferred annotations, subsources and terms or definitions marked with another source. Ignore definitions, synonyms for export, hierarchy and cross-references. The [NCI Metathesaurus](https://www.cancer.gov/about-nci/organization/cbiit/data-standards/vocabulary) is a different product and outside the pilot.

In both sources the [extractor](../tools/pilot/investigations.py) also omits names containing selected markers for staging systems, versions, assessments and third-party rights. This deliberately loses some suitable material and cannot identify all third-party content. Check the original evidence for each remaining row. No filter establishes human authorship, suitability for UK care, the clinical meaning of a test or permission to publish a particular description.

| NCI semantic type | Remaining rows |
| --- | ---: |
| Finding | 2,354 |
| Laboratory Procedure | 894 |
| Therapeutic or Preventive Procedure | 627 |
| Laboratory or Test Result | 382 |
| Diagnostic Procedure | 243 |
| Clinical Attribute | 125 |
| Sign or Symptom | 96 |
| Total | 4,721 |

For 3,863 NCI records the same identifier and wording occur in the first synonym slot of a status-free row in the [19.12e flat file](https://evs.nci.nih.gov/ftp1/NCI_Thesaurus/archive/2019/19.12e_Release/ReadMe.txt). This field may contain a fallback. Never use that historical wording for authoring. The additional pool contains 5,813 rows and 5,811 distinct normalised spellings. Its 250-row sample comprises 125 from each source. Neither sample represents the other. Resolve duplicates across pools separately before considering any proposal.

## Trace the investigations sample

**Nine current NCI names also carried another source in an earlier release.** One is in the sample. A check of the current release alone would miss these leads. Keep them on hold while checking the wording, its origin and the rights of every party. A second source could have used the same wording independently.

```bash
python -m tools.pilot fetch investigations-history
python -m tools.pilot investigations-history investigations-2026 --route four-releases --retrieved "$(date -u +%F)"
```

Use the actual common download date of the nine additional files. The [comparison](../tools/pilot/investigations_history.py) verifies all 14 files, checks the original review and uses its recorded date for the first five. Omit the review name and both flags for aggregate counts only. The original candidate files and `same_in_2019` results remain unchanged.

| Current candidates | Rows | Original 2019 comparison | Same name after 2019 screening | Same name in all four selections | Also same editor text (OBI) or type (NCI) throughout |
| --- | ---: | ---: | ---: | ---: | ---: |
| OBI | 1,092 | 959 | 959 | 959 | 957 |
| OBI in sample | 125 | 109 | 109 | 109 | 108 |
| NCI Thesaurus | 4,721 | 3,863 | 3,353 | 3,351 | 3,348 |
| NCI Thesaurus in sample | 125 | 109 | 88 | 88 | 88 |

**OBI.** Check the release and editor file together at each tag: [2019-11-12](https://github.com/obi-ontology/obi/tree/c81475c7edcdff96b0ee3ff320d4ea73fc9089b5), [2022-12-14](https://github.com/obi-ontology/obi/tree/7830fb4f80b577301cee998e5dcf6a3e7db81456), [2025-12-18](https://github.com/obi-ontology/obi/tree/64ef2b11a75ebd7035863d15acf52fefb7c84c6e) and [2026-11-03](https://github.com/obi-ontology/obi/tree/v2026-11-03). The selection contained 1,561, 1,134, 1,086 and 1,092 names respectively. Compare the sorted non-blank editor literals (`IAO_0000117`) exactly, retaining repeats. These can include URLs and multiple names in one annotation. Count annotations, never people. A definition source (`IAO_0000119` text or resource) occurs on 879 current rows, 101 sampled. It does not establish the origin of the label.

**NCI Thesaurus.** Use the asserted OWL files, excluding inferred variants. Apply the current screen at each editing date: [19.12e](https://evs.nci.nih.gov/ftp1/NCI_Thesaurus/archive/2019/19.12e_Release/ReadMe.txt) (30 December 2019), [22.12d](https://evs.nci.nih.gov/ftp1/NCI_Thesaurus/archive/2022/22.12d_Release/ReadMe.txt) (27 December 2022), [25.12e](https://evs.nci.nih.gov/ftp1/NCI_Thesaurus/archive/2025/25.12e_Release/ReadMe.txt) (29 December 2025) and [26.11e](https://evs.nci.nih.gov/ftp1/NCI_Thesaurus/ReadMe.txt) (30 November 2026). The selections contained 3,988, 4,094, 4,637 and 4,721 names respectively.

All 3,863 original matches also matched `P108` in the 2019 OWL file. **510 failed that edition's screen**, including 21 sampled. Overlapping flags included subset membership (`A8`, 456), another term source (`P384`, 423) and an ineligible semantic type (`P106`, 50). A class can have many synonyms. Require a `P90` annotation on the same subject with the exact current text and another term source to flag that wording specifically. This identified nine in 2019, six in 2022 and three in 2025, nine distinct identifiers in all.

**Concept events.** The [26.11e cumulative history](https://evs.nci.nih.gov/ftp1/NCI_Thesaurus/ReadMe_history.txt) has 2,860,286 rows from 23 December 2002 to 30 November 2026. Preserve physical order, dates and repeated events. Of 4,721 current selections, 28 have two creation entries, only one on different dates. Count the subject and the referenced survivor of a merge or result of a split, counting a self-reference once per line. A retirement reference is an old parent. Never mark that parent retired. Fourteen subjects and ten retirement references use other identifier formats. Leave 344 space-prefixed split references unmatched.

Of the current identifiers, 29 occur in merges and 22 in splits. Between the last two editions 117 entered the selection, 33 left and five retained identifiers changed names. Of the 4,599 retaining name and type, 160 also had a later `modify` event, including three in the sample. Such an event identifies work on a concept without saying which field changed. Check meaning even where the wording agrees. A change of selection alone says nothing about withdrawal or replacement.

**Reading the private trace.** Each `history.jsonl` line gives a sample key and the SHA-256 of each selected UTF-8 name after XML parsing. Count direct child elements of the RDF root from one, ignoring comments. `class_element` locates the release class. `evidence_element` locates the OBI editor class in its separate file or the NCI preferred synonym annotation in the same release. A `null` snapshot means the key did not pass that edition's screen or was absent. `exclusions` locates earlier NCI classes that failed screening and any `same_text_elements` for another source. `events` gives one-based history line numbers, dates, actions and the role on each line. No historical descriptions, editor names or linked identifiers are added to the review. Check the digests in the separate manifest and inspect the original evidence before deciding.

## Trace SYMP and DOID names

Only 28 of the 13,363 active names have a `created_by` annotation in the current release. Three older snapshots provide leads on 793 more, including nine in the first review. An annotation identifies a possible contact for the record. It cannot establish who chose the wording, whether it was generated or copied, or which rights apply.

```bash
python -m tools.pilot fetch obo-history
python -m tools.pilot obo-history first-review --route obo-four-releases --retrieved "$(date -u +%F)"
```

Omit the review and both flags for aggregate results. For a private trace, run after creating the initial review. Use the actual common download date for the intervening snapshots and editor files. The command verifies the original queue and reuses its retrieval date for the endpoints. For each sampled SYMP and DOID key `history.jsonl` gives one-based source lines, a SHA-256 of each parsed UTF-8 name and flags. A missing or inactive key gives `null`. The manifest identifies the files, versions by URL and digests. Check the name before using a historical annotation. Keep all decisions in the independent forms.

| Current selection | Active names | Same identifier and name at all four dates | `created_by` now | `created_by` at any matching date | Current reference flag |
| --- | ---: | ---: | ---: | ---: | ---: |
| SYMP | 895 | 821 | 14 | 14 | 183 |
| DOID | 12,468 | 9,078 | 14 | 807 | 11,782 |
| SYMP in first review | 125 | 115 | 0 | 0 | 27 |
| DOID in first review | 125 | 93 | 0 | 9 | 114 |

The [trace](../tools/pilot/obo_history.py) compares the 2019 and 2026 releases above with 30 November 2022 ([SYMP](https://github.com/DiseaseOntology/SymptomOntology/tree/22dc66c8fe0663adbaf4cf4497f26c51114cf985), [DOID](https://github.com/DiseaseOntology/HumanDiseaseOntology/tree/c66259eaf82395876dd449ef6cd774a559713cdf)), [SYMP on 17 May 2024](https://github.com/DiseaseOntology/SymptomOntology/tree/4e9448c5dbb6f20d74a985d1cd41306dca34859b) and [DOID on 23 December 2025](https://github.com/DiseaseOntology/HumanDiseaseOntology/tree/180e20aa120c12fa4d56b6e5016b99afc03b3a26). One DOID name agreed at the endpoints but differed in 2022. The 2025 DOID snapshot had 801 active `created_by` annotations before the [January 2026 removal](https://github.com/DiseaseOntology/HumanDiseaseOntology/commit/260256dfe414d0f225ef663edfe31307ebd147d6). From December 2025 to November 2026, 477 active keys entered, ten left and 73 retained keys changed names.

The complete active native identifiers and verbatim names also agree with the declared, non-deprecated classes in the [SYMP](https://github.com/DiseaseOntology/SymptomOntology/blob/aa73475d7d3f34b6591c34f26b9a276f6e91e96b/src/ontology/symp-edit.owl) and [DOID](https://github.com/DiseaseOntology/HumanDiseaseOntology/blob/15b461c7805b044064c1fa436fa90c7bfb99bc00/src/ontology/doid-edit.owl) editor files at the 2026 release commits. The SYMP editor file still contains a February 2024 version IRI. Pin the commit and file hash. These files come from the same producers as the releases. An `xref` or `property_value: skos:` in the OBO record triggers the reference flag. Its presence and absence both leave authorship open. The trace exports no reference targets, creator names, synonyms or definitions.

The [first-parent histories](source-history.md) locate changes that those four releases miss. Three SYMP and four DOID names matched every selected release but had at least one intermediate break. The [DOID editor comparison](source-history.md#what-the-doid-editor-file-adds) distinguishes changes of wording from competing labels and four unreadable files. Keep the historical files, identifier conflicts and OBI licence change with the evidence review. Do not infer adoption or a change of clinical meaning from a spelling comparison.

## Check eight Orphanet releases

Run this after the initial harvest. Omit the review name and both flags for aggregate counts only. For private evidence files, use the first review's original 2019 and 2026 inputs and the actual download date for the six intervening packs. The command assumes those six share one date.

```bash
python -m tools.pilot fetch orpha-history
python -m tools.pilot orpha-history first-review --route history-2019-26 --retrieved "$(date -u +%F)"
```

Among 6,316 current candidates, 4,892 had the same identifier and preferred name at both endpoints. Checking all [eight annual packs](#orphanet-packs) left 4,888 with the same wording each year. Of these, 4,836 passed the status, flag and classification level checks every year, and 4,810 also retained the same `DisorderType` identifier. The 50 cases in `trace-first.txt` met all five checks at every snapshot. They were selected for endpoint agreement, so this result cannot estimate a rate for other entries.

The 2020 ZIP declares 10,469 records and contains 10,468. Changing just that count in memory reproduces the [publisher's 6 July XML](https://github.com/orphanet-rare-diseases-issues/RD-CODE/blob/0653d7d1b66cf1c9ae9533174e5af388b7221026/ORPHAnomenclature/ORPHAnomenclature_en.xml) byte for byte. The command checks this digest before continuing. Omitting 2020 would give 4,811 matches on all fields. The 2019 ZIP lacks the licence element found from 2020 onwards. The [publisher's copy under CC BY 4.0](https://github.com/orphanet-rare-diseases-issues/RD-CODE/tree/40ac22a889415419931291b63068fbd9b29cf1b8) has the same 10,352 identifiers and names. Four inactive status strings differ. Use the ZIP consistently and check the actual rights of each proposed contribution.

| Release | In selection | Entered | Left | Retained, name changed | Retained, only type changed |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2019 | 5,860 | - | - | - | - |
| 2020 | 5,852 | 98 | 106 | 82 | 18 |
| 2021 | 5,867 | 63 | 48 | 65 | 5 |
| 2022 | 5,916 | 93 | 44 | 60 | 2 |
| 2023 | 5,991 | 119 | 44 | 98 | 0 |
| 2024 | 6,095 | 157 | 53 | 112 | 3 |
| 2025 | 6,202 | 163 | 56 | 215 | 8 |
| 2026 | 6,316 | 214 | 100 | 115 | 0 |

In 2026, 429 rows would need inspection on these criteria, even though the selection grew by only 114. Leaving a selection never authorises withdrawal of an OCT concept. Look for splits, mergers and changed meanings separately. A change between snapshots could go undetected.

The private `history.jsonl` records only the selected keys, hashes of each parsed UTF-8 name, inclusion and agreement flags. The adjacent manifest records the input and output hashes. Neither file changes a review decision. The [Orphanet production procedure](#orphanet-packs) describes English editing by information scientists and review by committee or experts (June 2023, version 05, pp. 3, 6, 14-15). It cannot certify the origin of a particular description. Seek field-specific evidence from the publisher or a trace to the individual authors.

### What two expert publications establish

Two papers describe decisions on 36 named identifiers. **None occurs in the 125 sampled Orphanet rows** or the first 50 traces. They illustrate how to investigate a particular contribution. Do not replace rows in the fixed sample with well documented examples or use the papers' agreement rates to forecast yield.

```bash
python -m tools.pilot fetch orpha-publications
python -m tools.pilot orpha-publications first-review --route orpha-publications --retrieved "$(date -u +%F)"
```

Omit the arguments after `orpha-publications` for counts without a sample. Omit both flags to check overlap without saving files. Saving requires a new directory name and the common retrieval date of the two articles and six intervening packs. The endpoints use the original review date. The [reader](../tools/pilot/publications.py) checks the pinned article versions, publication dates and licences. It joins by exact identifier and checks each English string without normalisation. A source record passes the candidate screen only at disorder level with status `Active` and flag `1`.

| Article location | Identifiers | Selected in 2026 | Exact preferred among selected | Exact synonym only among selected | Same level and exact selected preferred throughout, identifier absent earlier |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dhombres et al., Table 5, updates, from 2023 | 10 | 4 | 2 | 2 | 0 |
| Dhombres et al., Table 6, creations, from 2023 | 25 | 13 | 13 | 0 | 12 |
| Angin et al., paragraph 22, from 2022 | 1 | 1 | 1 | 0 | 1 |

[Dhombres et al.](https://doi.org/10.1186/s13023-025-03856-4) describe voting on individual terms, synonyms and definitions, an 80% validation threshold and committee affirmation of 24 entities. The tables include 11 groups as well as 18 disorders and six subtypes. The authors identify the people who integrated the classification and explicitly declare no use of AI or large language models by the authors at any stage of this work. The declaration covers their work. Earlier wording, other contributors and later releases need independent evidence. The [OD4RD2 final report](https://od4rd.eu/03-deliverables) (D2.3, March 2026, pp. 10-11) dates implementation to the 2023 pack. The paper appeared on 8 July 2025.

One entry listed as a disorder in Table 6 was a group in every pack from 2023. Another already existed under a different preferred name before 2023. Two updated disorders were previously subtypes. Their article wording occurs as synonyms and their synonym positions changed. Inspect the exact field and year before crediting any description. All 15 matching selected preferred names agreed in every 2023-26 snapshot. Tables 2-4 describe 56 findings with article-local references. Keep these separate from the ORPHAcodes. A finding and a disorder described using that finding need separate clinical assessment.

[Angin et al.](https://doi.org/10.1186/s13023-024-03030-2) identify five participants in creating one ORPHAcode in July 2022. Paragraphs 22, 31 and 32 give the same identifier and preferred wording, counted once. The paper appeared on 27 January 2024. Its contribution statement does not make the same declaration about AI.

`locations.jsonl` gives the article version, identifier, reported level and location (`table:body row:entry` or paragraph ID). `years` gives `null` for absence and otherwise the level, preferred name hash, selection and agreement flags and matching one-based synonym positions. `findings.jsonl` records only the separate finding references, locations (`table:body row:column`), hashes and pending status. Hashes cover UTF-8 after XML parsing. The manifest includes each author contribution paragraph hash, input versions, output hashes and links to the verified sample and trace selection. [Tests](../tests/test_publications.py) cover the unwrapped subtype cell, interrupted agreement and the distinction between a preferred name and a synonym. None of these files supplies a decision in the [evidence inventory](#check-authorship-and-rights-against-the-sample).

## Check 19 RxNorm releases

Of 21,093 selected RxNorm rows, 16,524 retained their identifier between December 2019 and December 2026. Of those, **6,100 retained the exact wording**. Ignoring case would raise this to 16,113. NLM [changed the capitalisation of ingredient names in May 2020](https://www.nlm.nih.gov/research/umls/rxnorm/docs/2020/rxnorm_releasenotes_full_05042020.html). A spelling comparison can hide editorial changes. Preserve the original case, including units.

```bash
python -m tools.pilot fetch rxnorm-history
python -m tools.pilot rxnorm-history first-review --route rxnorm-2019-26 --retrieved "$(date -u +%F)"
```

The 19 ZIPs total 1,394,270,562 bytes, including the current file from `fetch candidates`. Use only NLM's [Current Prescribable Content](https://www.nlm.nih.gov/research/umls/rxnorm/docs/prescribe.html) from the [archive](https://www.nlm.nih.gov/research/umls/rxnorm/docs/rxnormarchive.html) and [2026 files](https://www.nlm.nih.gov/research/umls/rxnorm/docs/rxnormfiles.html). The full releases contain additional licensed sources. Omit the queue and flags for aggregate counts. For a private trace give the common download date of the 18 earlier archives. The current file keeps its original review date.

The [comparison](../tools/pilot/rxnorm_history.py) reads every December release from 2019 and every monthly release in 2026. For each, check the pinned bytes, dated readme, `RXNCONSO.RRF` structure, `SAB=RXNORM`, `LAT=ENG`, `SUPPRESS=N`, five allowed types, `CVF=4096`, `CODE=RXCUI` and unique concept and atom identifiers in the selection. All 95 counts match the release notes linked in the output, including [December 2019](https://www.nlm.nih.gov/research/umls/rxnorm/docs/2019/rxnorm_releasenotes_prescribe_12022019.html) and [December 2026](https://www.nlm.nih.gov/research/umls/rxnorm/docs/2026/rxnorm_releasenotes_prescribe_12072026.html). Group by the current type. At both endpoints and throughout, a name match requires the same RXCUI and identical `STR`. The last column also requires the same `TTY` and `RXAUI` at every observation.

| Current type | Rows | Same identifier at endpoints | Same name at endpoints | Same name at all 19 | Same name, type and atom at all 19 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ingredient (`IN`) | 5,904 | 4,506 | 2,378 | 2,219 | 2,219 |
| Precise ingredient (`PIN`) | 1,967 | 1,413 | 532 | 519 | 504 |
| Multiple ingredients (`MIN`) | 962 | 824 | 78 | 78 | 78 |
| Dose form (`DF`) | 120 | 109 | 109 | 109 | 109 |
| Semantic clinical drug (`SCD`) | 12,140 | 9,672 | 3,003 | 2,926 | 2,925 |
| All | 21,093 | 16,524 | 6,100 | 5,851 | 5,835 |
| Within the first review | 125 | 101 | 44 | 43 | 43 |

In each interval, count an identifier once if it enters, leaves, changes name, changes type with unchanged name or changes atom alone. The 2019-20 comparison gives 15,050 checks, including 11,381 changed names. Of those, 11,017 agree after case folding. Subsequent December comparisons give 1,339 to 1,598 checks a year. From December 2025 to December 2026, 817 entered, 631 left and five retained identifiers changed name. Comparing each monthly release with the last gives 1,555 checks across 1,500 identifiers. The annual comparison misses 47 identifiers whose state agreed at both endpoints, including absence at both. See [maintenance costs](review-time.md#maintenance).

For the 125 sampled keys, `history.jsonl` records each selected row's one-based line, type, atom identifier, SHA-256 of the verbatim UTF-8 `STR` and exact agreement with the current wording. A missing selection gives `null`. The original candidate manifest and `same_in_2019` fields stay unchanged. Neither absence nor a changed atom identifies a withdrawal, replacement or change of meaning. [NLM's technical documentation §11.5](https://www.nlm.nih.gov/research/umls/rxnorm/docs/techdoc.html) describes mergers, remapping, splits and archiving.

[Nelson et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC3128404/) describe algorithmic matching and human editing in 2011. The [current production overview](https://www.nlm.nih.gov/research/umls/rxnorm/overview.html) explains how a generic product name combines ingredient, strength and dose form. Neither establishes how a particular 2026 string was written. [NLM](https://www.nlm.nih.gov/research/umls/rxnorm/docs/termsofservice.html) expressly permits copying and distribution of its public-domain normalised names and codes within and outside the US. Check authorship, supplier and contractor inputs, adaptation, database rights and [downstream obligations](https://www.nlm.nih.gov/databases/download/terms_and_conditions.html) separately. Do not substitute CC0 for that statement. [Q-POP-4](queries.md#population-and-provenance-q-pop-) remains open.

The [six-source comparison](review-time.md#what-survives-repeated-checks) applies each selection at every checked date. It compares the impact on the 20,000-meaning forecast with the separate impact on GP and emergency spelling matches. The source selections never use NHS recording frequency.

## Record the first 500 reviews

The December sample has 298 matching historical pairs in its original manifest and another 44 in the separate RxNorm comparison. Of the 500, 42 rows share a spelling elsewhere in the full pool and one has a reordered-token neighbour. These flags are for investigation. Start by tracing the 50 Orphanet keys in `trace-first.txt` back to the 2019 and current editions. They are part of the 500, so count their time once. The sample covers four existing sources. Time newly commissioned clinical work separately before estimating its throughput.

```bash
python -m tools.pilot review first-review
python -m tools.pilot review first-review --route round-1
python -m tools.pilot gaps --lang en-GB --queue english-gaps
```

1. Give the author and an independent clinician separate copies of the candidate file, the manifest, source access and **only their own blank form**, `author.tsv` or `reviewer.tsv`. Keep the alias register separately. Retain dated originals and sign-offs in an approved private location. No clinical text goes into the forms. Review the source meaning and the exact wording, including qualifiers, status, UK suitability, origin and rights. Avoid copying third-party fields.
2. Keep every row, including deferred work. Preserve `key`, `manifest_sha256` and `role`. Leave all other fields blank until assessed. Use a stable `person` alias of 2-32 lower-case letters, digits or hyphens, starting with a letter. Enter `active_seconds` for first-pass work, `rework_seconds` for extra work and `wait_seconds` for queue delay as whole numbers. Active time must be positive. Write zero where no rework or delay occurred.
3. Use one decision and reason from the table. Supply HTTPS evidence for human authorship of the meaning and wording (`authorship_url`), the right to adapt and redistribute the field (`rights_url`) and the intended meaning (`meaning_url`) for every `propose`. Record only public, stable references without personal data or credentials. Missing or doubtful evidence requires a hold. Never turn an unresolved licence question into a positive recommendation.
4. Run `review` on the returned forms. Use `--route` with a fresh name to save local key-level status, missing roles and input checksums. Have a third clinician complete `adjudicator.tsv` only for `needs_adjudication`. Resolve holds by obtaining evidence and starting a new assessment. Keep the previous files. Reconcile chains of duplicates and competing same-spelling proposals manually.

| Decision | Reason | Additional field |
| --- | --- | --- |
| `propose` | `distinct` | All three evidence URLs |
| `duplicate` | `same_meaning` | `related_key` from the verified open pool |
| `exclude` | `out_of_scope`, `obsolete`, `unsuitable` | Leave `related_key` empty |
| `hold` | `authorship`, `rights`, `unsafe`, `ambiguity`, `language`, `needs_specialist` | Leave `related_key` empty |

Every command that checks a review selection regenerates the exact UTF-8 bytes of the projection, manifest and `trace-first.txt`, including LF endings. The trace contains the first 50 sampled Orphanet rows whose identifier and wording agree at the endpoints, or all such rows if fewer. Keep an empty file where none qualify, including in the investigations pool. Preserve the originals and pin the manifest digest independently.

`review` reports `inputs_sha256` for the exact round. Retain this digest separately and replay it with `review NAME --expect SHA256`. It covers `manifest.json`, `candidates.jsonl`, `trace-first.txt`, `author.tsv`, `reviewer.tsv` and `adjudicator.tsv`, in that order. Hash each file's bytes, write each relative path, a colon, the lower-case hexadecimal digest and LF, then take SHA-256 of those UTF-8 lines. The tool rechecks the files before reporting or routing. Keep a separate frozen copy before collecting further responses. Work on an isolated copy with no concurrent writers. Checksums cannot protect against an untrusted custodian.

The tool checks form membership, role separation by alias and the [syntax of the evidence links](standard.md#provenance-register). It reports person-hours including rework, with delays separate. It cannot authenticate a reviewer, verify a link's contents or approve a meaning. Two positive assessments give a recommendation for human review under R12. A duplicate needs two assessments naming the same target. `review` never writes to `terms/`. Do not count a proposal as an accepted meaning.

A single hold takes effect immediately. The private route lists any missing assessment under `awaiting`, even on a held row. Escalate concerns without waiting for the second person. Where work must stop, preserve the incomplete round. A hold cannot be overturned by adjudication.

Each source has 125 places in the sample, but accounts for between 895 and 21,093 rows in the pool. Once every source has been sampled, both assessments have arrived for every row and all disputes and reconciliation within the sample are complete, `source_weighted_projection` estimates the recommendations and person-hours for a single pass over the pool. Multiply each source's mean per sampled row by its full row count and sum. A hold contributes time and zero recommendations. The estimate assumes reviewed rows represent their source. Further evidence, reconciliation across the full pool, new authoring, approval and maintenance can change both time and yield. Earlier output leaves this projection `null`.

Use `python -m tools.pilot plan first-review` to [estimate the time needed by role](review-time.md). Check that a specialist can keep up with the proposed review rate. Report the measured sample separately from assumptions about eventual acceptance.

`gaps` looks for the candidate wording and reordered tokens in the local validated OCT snapshot only, retaining all possible identifiers and their activity flags. It never assumes a US or unspecified English description is suitable for the UK. No match is a prompt to investigate. With the single existing concept, all 46,585 candidates across both pools require that check.

## Check authorship and rights against the sample

The [evidence inventory](../tools/pilot/evidence.py) identifies which publisher statements a person checked for which descriptions. It leaves the [clinical reviews](#record-the-first-500-reviews) and their projections unchanged. As at 23 December 2026, all 750 evidence checks were pending. One sampled NCI name has [earlier annotations crediting another source for the same wording](#trace-the-investigations-sample). All 125 sampled RxNorm rows have a separate outstanding [public-domain decision](queries.md#population-and-provenance-q-pop-).

```bash
python -m tools.pilot evidence prepare first-review evidence-first-2026
python -m tools.pilot evidence check first-review evidence-first-2026
python -m tools.pilot fetch investigations-history
python -m tools.pilot evidence prepare investigations-2026 evidence-investigations-2026 --pool investigations
python -m tools.pilot evidence check investigations-2026 evidence-investigations-2026 --pool investigations
```

Use `prepare` once per new evidence batch, with a verified review of at most 1,000 rows. Both operations repeat the source selection. For NCI they also read all four asserted OWL files. The new directory under `.private/pilot/` contains one JSON file per sampled source with the original review manifest digest, release, field, language, source keys and exact UTF-8 description hashes. For RxNorm it includes the atom and type. Keep these files private. Hashes can identify the wording. No part of this process contacts a publisher.

1. **Establish authority.** Ask who wrote the meaning and the wording, how imports, generated text, translations and edits are identified, and which keys are exceptions. Confirm database rights, attribution and permission to adapt and redistribute commercially to recipients without an account. Obtain evidence that identifies the exact release bytes and fields. An editorial policy, source licence or shared spelling cannot answer all of these questions. Follow the [R12 proposal](contributions.md#before-making-text-public).
2. **Register the originals.** In `statements.tsv` use one row per archived statement. `purpose` is `authorship`, `rights` or `both`. Record the `issuer` alias, `issued` date, `scope_sha256` from the source JSON file, [exact applicability](#when-a-publisher-confirms-only-some-records) in `applies_to`, a stable public HTTPS `url` and the exact `statement_sha256`. A private reply with no suitable public reference leaves a hold.
3. **Check each row independently.** Keep the order and first three fields in `checks.tsv`. Leave undecided responses blank. Keep issuers, clinical reviewers and evidence reviewers separate across the whole batch. Supply the evidence reviewer's `person` alias, `reviewed` date and either `recorded` with reason `checked`, or `hold` with `authorship`, `rights`, `third_party`, `exceptions` or `uncertain`. Enter `authorship_sha256` and `rights_sha256` from the applicable statements. Only a hold may omit either. A `both` statement can supply both digests. Enter `review_sha256` for a separate signed record per assessed row, including holds. Record only additional time with the same three timing fields as the clinical reviews.
4. **Verify the archive.** Use `check` with `--archive /path/to/private/archive` once there are documents. Keep each non-empty original as a regular file named by the lower-case SHA-256 of its exact bytes, without an extension. Use a separate, access-controlled directory. No symlinks for the directory or documents. Use `YYYY-MM-DD` dates. The original schema 1 `earliest` field records the edition date, or the first of the stated month. The checker also enforces the [minimum date for the pinned file](#dates-for-the-pinned-files) on statements without changing those fingerprints. Review cannot predate retrieval or a cited statement. Retain the originals, forms and aggregate output independently. Replay a frozen round with `--expect` followed by its `inputs_sha256`. This covers the source JSON files in alphabetical order, `statements.tsv`, `checks.tsv`, the original manifest and queue, and the three clinical forms, including their relative paths. Start another round for changes and keep the previous evidence.

### When a publisher confirms only some records

Check the original documents against the pinned release, language, field, keys and wording. Keep all the sampled rows, including unsupported ones. Register the part of each statement that can be positively identified in that source's private JSON inventory:

- One key: use its exact `key` including the source prefix and any leading zeroes.
- Several keys: use `keys:` followed by the full keys in ascending ASCII text order, separated by commas, without spaces, repeats or ranges. For example, `keys:EXAMPLE:10,EXAMPLE:2` illustrates the ordering with fictional keys. Each key must appear in that one frozen source selection. Use a list even if the publisher named every sampled record individually.
- Whole field: use `field` only for an explicit statement covering the field and language. If there are exceptions, identify the supported keys positively. If the scope is uncertain, leave it unclaimed and record a hold.

Register authorship and rights separately where their scopes differ. If a single document covers both on different sets, use `both` only for their confirmed intersection, or request separate statements. Never duplicate an original. The individual NCI exception requires an exact single-key statement for each purpose, even when it appears on a longer list. A single-key `both` statement can meet both requirements. Other rows may need individual investigation too.

`registered_purposes_by_source` counts each sampled key once under `both`, `authorship_only`, `rights_only` or `neither`. The two purposes may come from different originals. These are claims on file, including unreviewed and disputed claims. A reviewer still has to confirm each use of a statement. No count changes a pending decision, removes a hold or establishes that either the sample or the population qualifies. Keep the lists and results private.

### Signed source record

Use UTF-8 without a byte order mark, at most 64 KiB per review record. Join the actual values with literal tabs, retaining empty fields, and terminate each structured line with LF. Retain detached signatures separately. Keep the statement originals in their original format. The signed review has four parts:

1. First line: the literal `source`, evidence batch directory name, then the first nine `checks.tsv` fields: `key`, `description_sha256`, `scope_sha256`, `person`, `reviewed`, `decision`, `reason`, `authorship_sha256`, `rights_sha256`.
2. One line for each distinct statement cited, authorship before rights, omitting missing references on a hold. Use the exact values from `statements.tsv` in column order: `purpose`, `issuer`, `issued`, `scope_sha256`, `applies_to`, `url`, `statement_sha256`. Include a shared statement once. Include the complete `keys:` list where used. A change of scope requires a new review even for a key still covered.
3. One empty line, even if the record cites no statements.
4. Non-blank private notes explaining the decision, scope, evidence of authority, exceptions and required credit.

The inventory and [Git history checks](source-history.md) retain their original fingerprints. They check the exact trace derived from the pinned candidates separately before and after the comparison. `individual_propose_votes` counts each clinical `propose` separately. Check `without_record` and `different_references` before using any recommendation. `same_references` means both URLs matched exactly. The [checks](../tests/test_evidence.py) detect missing or changed documents and mismatches with the signed fields. The custodian still has to authenticate each person, check signatures, publication dates, the contents and applicability of each document, and any conflicts of interest. The tool neither fetches URLs nor interprets supporting notes. `recorded` cannot approve an assignment or lift the [content hold](contributions.md#current-enforcement).

## Check duplicate candidates across samples

None of the 750 sampled rows shared a spelling with another sampled row. Comparing them with **all 46,585 rows** found 52 pairs with a shared normalised spelling and one more with the same words in a different order. All 53 paired a sampled row with an unsampled one. Nine pairs crossed between pools. A comparison confined to the samples would miss every one.

| Scope | Shared spelling pairs | Additional reordered pairs | Pairs spanning the two pools |
| --- | ---: | ---: | ---: |
| Full pools | 1,293 | 18 | 68 |
| Groups containing a sampled row | 52 | 1 | 9 |

A group contains all candidates with the same sorted words. Count each unordered pair within a group once. The last column overlaps the first two. Of the 1,289 shared spellings, 1,287 occur twice and two occur three times. Each triple contributes three pairs. Across pools, 67 spellings account for the 68 pairs. Different wording can also hide a duplicate. Review meanings independently of this screen.

```bash
python -m tools.pilot reconcile first-review investigations-2026
python -m tools.pilot reconcile first-review investigations-2026 --queue reconciliation-2026
python -m tools.pilot reconcile first-review investigations-2026 --check reconciliation-2026
```

The [pair check](../tools/pilot/reconcile.py) re-verifies both samples against the pinned releases. It uses the original candidate selections, independently of their review decisions. `--queue` creates a new private directory with both manifests, verbatim source rows in `pairs.jsonl` and separate blank forms. Only groups containing a sampled row go to the panel. Check all pairs within those groups, even a pair where neither member was sampled. No row enters or leaves either original sample.

1. Have two people independently check the source meanings, including context, specificity, units and language. Distribute the manifest, `pairs.jsonl`, source access and only the relevant `author.tsv` or `reviewer.tsv`. Keep the row order and prefilled columns. Use the same alias and timing rules as for individual assessments. Keep the three pair roles separate across all pairs. The custodian must also check who took part in the individual assessments and evidence reviews.
2. For each assessed pair record `same_meaning`, `different_meanings` or `hold` in `decision`. Supply `evidence_sha256`, the lower-case digest of a distinct signed record. Leave all response fields blank for an unassessed row. Resolve a disagreement with a third person using `adjudicator.tsv`. A hold requires new evidence and fresh assessment. Once responses exist, run `--check reconciliation-2026 --archive /path/to/private/archive`. Add `--route round-1` for private key-level status and input checksums.
3. Compare the evidence and statuses with the source reviews before any proposal. Retain the original decisions. Resolve contradictory pairs, chains, possible homonyms and conflicts with existing OCT assignments manually. A cross-pool match belongs in this separate record. Do not enter the other pool's key in an individual assessment. No pair decision merges records, selects which description to use, verifies rights or changes a projection.

Use the same archive, signature, size and encoding rules as for [signed source records](#signed-source-record). A pair record has **one header line** followed by non-blank private reasons and supporting evidence. The exact tab-separated values are the literal `pair`, pair directory name, `left`, `right`, `role`, `manifest_sha256`, `person`, `decision`, then the assessment date (`YYYY-MM-DD`) and LF. Use dates on or after both source retrievals. Adjudication must be on or after both initial assessments of that pair. Verify the order of work on the same day separately.

One hold stops a pair immediately. `review.awaiting` counts outstanding assessments by role, including on held pairs. The private route lists missing roles on each incomplete pair. Record only additional effort. `review.additional_effort_by_role` separates active work, rework and delays. `review.additional_person_hours` excludes delays.

Repeat `--check` with `--expect SHA256` using its own independently retained `inputs_sha256`. This uses the [same encoding](#record-the-first-500-reviews) with paths relative to `.private/pilot/`. Include the manifest, candidates and trace for the initial pool then for investigations, followed by the pair manifest, `pairs.jsonl` and three pair forms in role order. The forms include the archived document digests. The [pair check](../tests/test_reconcile.py) rechecks the referenced files before routing. It never opens individual clinical responses.

## Triage published translations

```bash
python -m tools.pilot fetch translations
python -m tools.pilot translations --queue languages-2026 --retrieved "$(date -u +%F)"
```

Use the date the packs were downloaded. Join the eight other July 2026 [language packs](#orphanet-packs) to the 6,316 selected English Orphanet records by source identifier. Check activity and disorder level in each pack and inspect the declared language on each preferred name. Exclude English fallbacks. Quarantine unexpected control characters and outer whitespace without correcting the source. Preserve internal non-breaking spaces and flag them.

| Pack | Available for bilingual review | English fallback | Quarantined text |
| --- | ---: | ---: | ---: |
| Czech | 6,002 | 301 | 13 |
| Dutch | 6,316 | 0 | 0 |
| French | 6,316 | 0 | 0 |
| German | 6,316 | 0 | 0 |
| Italian | 6,279 | 0 | 37 |
| Polish | 6,078 | 225 | 13 |
| Portuguese | 6,299 | 0 | 17 |
| Spanish | 6,314 | 0 | 2 |
| Total | 49,920 | 526 | 82 |

Of the English records, 5,923 have a candidate in all eight other languages. Among the 49,920 names, 1,335 share the English spelling after normalisation. Check even those individually. The private `translations.jsonl` has the published wording only where it passed these checks. A bilingual clinician must verify each intended meaning and the provenance of each translation before adoption.

## How much of the recorded wording is present?

Run the aggregate comparison separately from candidate selection. The inputs are the [public NHS England usage files](coverage.md). Only inspect aggregate output. No comparator text, cross-map, ranked list or record-level gap report leaves the comparison.

```bash
python -m tools.pilot fetch gp
python -m tools.pilot overlap
python -m tools.pilot overlap --pool combined
python -m tools.pilot overlap --pool combined --sensitivity
```

Remove one final space and parenthesised suffix from each 2025-26 GP description if present, then compare the key above against each candidate pool. `combined` requires both sets of downloads. Count each GP identifier once even if multiple candidates match. The denominator and rounding assumptions are in [the coverage benchmark](coverage.md).

| Scope | Identifiers in scope | Four sources: matches | Six sources: matches | Six sources: share of identifiers |
| --- | ---: | ---: | ---: | ---: |
| All | 174,909 | 4,449 | 4,880 | 2.79% |
| Current top 20,000 | 20,000 | 798 | 883 | 4.42% |
| Disorder | 54,122 | 3,017 | 3,146 | 5.81% |
| Finding | 31,433 | 239 | 291 | 0.93% |
| Observable entity | 11,199 | Withheld | Withheld | Below 1% |
| Procedure | 36,737 | Withheld | 154 | 0.42% |

The extra volume was highly concentrated. Keep those weighted comparisons private. Even an upper limit on the matched volume can [identify individual exclusions](publication.md#check-a-change-of-selection). For disorders the six-source matches represented 33.37% of that group's estimated additions. An ambiguous spelling could distort the comparison. Spelling variants, omitted synonyms and differences in granularity hide genuine matches. Removing the suffix, folding case or sharing a spelling can introduce false matches. Only 789 of the 883 matches in the top 20,000 have just one candidate, which can still be wrong. These figures give neither a lower nor an upper bound on clinical coverage. Keep evaluation independent of authoring.

### How much does the spelling rule change the result?

The [sensitivity check](../tools/pilot/wording.py) uses the same 46,585 candidates and 174,909 GP identifiers. Each comparison removes one final suffix from the GP side. In the last two rows require exactly one candidate row and one GP identifier per normalised spelling across the entire pool and the entire GP file, before selecting a group or the most frequent identifiers. Each row is a separate test.

| Comparison | GP identifiers matched | Of the current top 20,000 |
| --- | ---: | ---: |
| Verbatim after removing the suffix | 1,530 | 96 |
| Fold case on the first character only | 4,532 | 813 |
| Fold case throughout | 4,880 | 883 |
| NFC, fold case and whitespace | 4,880 | 883 |
| Normalised, unique on both sides | 3,743 | 745 |
| Also require verbatim agreement | 869 | 43 |

Unique matches account for about 29% of disorder additions. Keep [small differences](publication.md#disclosure-review) private across the comparisons. Initial capitalisation accounts for much of the difference between verbatim and normalised matching. Preserve all qualifiers and case when reviewing, particularly units.

Even without comparing to candidates, the full GP descriptions give 330 verbatim spellings shared by 660 identifiers. After removing the suffix and normalising, 1,479 spellings belong to 2,991 identifiers accounting for 9.531% of additions. Restricting the whole calculation to the 162,569 identifiers active at year end leaves no repeated verbatim full descriptions, yet 949 spellings after suffix removal and normalisation still belong to multiple identifiers (1,903 identifiers, 7.814% of additions in this restricted population). Recalculating uniqueness in this population gives 3,636 matches.

Compare the same identifier between 2024-25 and 2025-26. Of the later file, 142,075 retained their full description verbatim. Another 34 agreed after normalisation and a further 128 after also removing the suffix. For 972, wording still differed. The remaining 31,700 identifiers were absent from the earlier file. Changed wording affected 101 of the latest top 20,000 even after the two adjustments. This comparison cannot distinguish a change of meaning from an editorial correction. [Synthetic controls](../tests/test_wording.py) exercise the distinctions.

The [five-field A&E comparison](emergency.md#how-much-of-the-wording-do-the-six-sources-share) uses the same candidates. Normalised matches accounted for about 48% of coded complaints. Even the two NHS publications can give different displays for the same identifier.

## Medicines: separate the ingredient from the presentation

```bash
python -m tools.pilot fetch dispensing
python -m tools.pilot dispensing
```

Sum `ITEMS` in [NHSBSA October 2026 Prescription Cost Analysis](https://opendata.nhsbsa.net/api/3/action/package_show?id=prescription-cost-analysis-pca-monthly-data) by original BNF presentation before any join. Compare direct and generic-equivalent keys separately to the [same month's mapping](https://opendata.nhsbsa.net/api/3/action/package_show?id=bnf-snomed-mapping). Filter to `Presentation` and `VMP`. Every original presentation contributes once per scenario. Keep absent, conflicting and multi-valued links in the denominator.

Of 120,111,024 items across 20,736 presentations and 1,779 chemical codes, 80.63% of items had a single virtual product link directly and 95.79% via the reported generic equivalent. In the latter analysis 85,296,270 items (71.01% of all items) had a single link and a virtual therapeutic moiety name with the same normalised spelling as a selected RxNorm ingredient string. This says nothing about dose, strength, form, route, availability, substitutability or safe prescribing. Never infer an exact medicine match from this test.

The [cross-setting comparison](medicines.md) instead starts from each reported product identifier and tests earlier selections against later dispensing and trust stock records.

## Source notices

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). [Terms and exceptions](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions).

NHS Business Services Authority. NHS Business Services Authority Open Data, England, October 2026. Accessed 22 December 2026. [Prescription Cost Analysis (PCA) Monthly Administrative Data](https://opendata.nhsbsa.net/dataset/prescription-cost-analysis-pca-monthly-data), NHSBSA Copyright 2021-2026. [BNF SNOMED Mapping](https://opendata.nhsbsa.net/dataset/bnf-snomed-mapping), NHSBSA Copyright 2026. [OGL v3](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Third-party rights remain with their owners. This AI-assisted analysis uses NHSBSA data and has not been reviewed or approved by NHSBSA. See the [notification request](publication.md#nhsbsa).

Disease Ontology team, Symptom Ontology and Human Disease Ontology, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) at the snapshots above. Schriml et al. [GeMInA](https://doi.org/10.1093/nar/gkp832), Nucleic Acids Research 2010;38:D754-D764 and [The Human Disease Ontology 2022 update](https://doi.org/10.1093/nar/gkab1063), 2022;50:D1255-D1261. See also Baron et al. [The DO-KB knowledgebase 2026 update](https://doi.org/10.1093/nar/gkaf1213).

### Orphanet packs

ORPHAcode.org: Data and tools to implement the Orphanet nomenclature of rare diseases. © INSERM 1999. Available on [www.orphacode.org](https://www.orphacode.org/). [Annual packs](https://www.orphacode.org/pack-nomenclature/), data versions July 2019 to July 2026. Orphanet © 2019-2026. Accessed 22-23 December 2026. [Issuer terms](https://www.orphacode.org/legal-notice/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Selected preferred names verbatim, compared synonyms and editorial fields locally and omitted other fields. The results of this AI-assisted analysis may not accurately reflect Orphanet/Orphadata data. Orphanet is not responsible for the quality of these outputs. No endorsement implied.

Each English inventory XML credits Orphanet for its own year. The eight additional 2026 language inventories credit Orphanet for 2026. Read the declared XML encoding, ISO-8859-1 for the English inventories through 2024 and UTF-8 thereafter. Preserve the original archive bytes. [The separate 2019 licence check](#check-eight-orphanet-releases) still applies.

Obtain the relevant archives separately through the credited pack page, subject to permission. The English filenames are `orpha-YEAR.zip`, the others `orpha-LANGUAGE-2026.zip` with the lower-case language code. Use the ZIPs unchanged. Store them in the private workspace with the names and digests shown by `fetch GROUP --list`. This includes `candidates`, `history-supply`, `alternatives`, `mesh`, `recognition`, `orpha-history`, `orpha-publications` and `translations`. If the exact inputs are unavailable or rights are uncertain, stop. OCT retains retrieval addresses to reproduce historical manifests and disables direct downloads of these packs as a precaution. The status of software references under the [linking terms](publication.md#other-conditions) needs clarification.

Procedure: *Orphanet nomenclature and classification of rare diseases*, version 05, June 2023, pp. 3, 6, 14-15. [Orphadata Science: Free access data from Orphanet](https://www.orphadata.com/references/). © INSERM 1999. Available on sciences.orphadata.com. Accessed 23 December 2026. The procedure has separate [website terms](https://www.orphadata.com/legal-notice/).

### Articles and other sources

[Dhombres et al.](https://doi.org/10.1186/s13023-025-03856-4), © The Author(s) 2025, PMC12239321.1. [Angin et al.](https://doi.org/10.1186/s13023-024-03030-2), © The Author(s) 2024, PMC10822150.1. Both articles: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Selected text hashed and compared locally, contributions summarised. Figures and other third-party material excluded.

[Ontology for Biomedical Investigations](https://obi-ontology.org/), OBI contributors, 12 November 2019, 14 December 2022, 18 December 2025 and 3 November 2026. [CC BY 4.0](https://github.com/obi-ontology/obi/blob/v2026-11-03/LICENSE). Bandrowski et al. [The Ontology for Biomedical Investigations](https://doi.org/10.1371/journal.pone.0154556). PLOS ONE 2016;11:e0154556. Selected labels verbatim for private comparison and review.

[NCI Thesaurus™](https://evs.nci.nih.gov/thesaurus-downloads) was originally published by the National Cancer Institute, Enterprise Vocabulary Services, Center for Biomedical Informatics and Information Technology, Maryland, USA. [Terms](https://evs.nci.nih.gov/ftp1/NCI_Thesaurus/ThesaurusTermsofUse.htm), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Selected 26.11e preferred names verbatim for private comparison and review. Compared 19.12e, 22.12d, 25.12e and the 26.11e cumulative history locally. Other fields omitted. No endorsement is implied.

**Courtesy of the U.S. National Library of Medicine.** RxNorm Current Prescribable Content, fixed December 2019 to December 2026 snapshots. These comparisons do not reflect the most current or accurate data available from NLM. This product uses publicly available data courtesy of the U.S. National Library of Medicine (NLM), National Institutes of Health, Department of Health and Human Services; NLM is not responsible for the product and does not endorse or recommend this or any other product. Nelson SJ, Zeng K, Kilbourne J, Powell T, Moore R. [Normalized names for clinical drugs: RxNorm at 6 years](https://doi.org/10.1136/amiajnl-2011-000116). J Am Med Inform Assoc. 2011 Jul-Aug;18(4):441-8.
