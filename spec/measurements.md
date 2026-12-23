<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Which sources help with observations and procedures?

The Clinical Measurement Ontology (CMO) is worth investigating first. Only **144 of 11,199** English GP observation identifiers shared its wording in 2025-26, but those 144 accounted for **26.18% of observation additions**. Ten accounted for most of that volume. Ask the publisher to clarify rights, how the names were produced and which measurements apply to people before proposing any for review.

The [six pilot sources](pilot.md) have 46,585 rows. This separate comparison adds CMO, the Measurement Method Ontology (MMO) and the Medical Action Ontology (MAxO) for analysis only. Their 6,916 current rows have 6,901 distinct normalised spellings. The nine together have 53,501 rows and 52,123 spellings. Neither the three nor a separate Unit Ontology control enter a review queue, an estimate of candidate supply or the namespace.

## General practice

The table counts distinct GP identifiers with matching wording. Use [the English GP files](coverage.md#english-general-practice) with both activity states, 2.5 additions for suppressed counts and the current year's ranks. Remove one final parenthesised suffix, apply NFC, fold case and collapse whitespace. Count each GP identifier once. For uniqueness require just one GP identifier in the entire year and just one source row in the full comparison for that spelling. Calculate this before restricting to a group, rank or evidence category.

| GP population, 2025-26 | Six pilot sources | Three comparison sources | All nine | All nine, unique on both sides |
| --- | ---: | ---: | ---: | ---: |
| All 174,909 | 4,880 | 437 | 5,286 | 4,071 |
| Most frequent 20,000 | 883 | 206 | 1,082 | 918 |
| Observable entity, 11,199 | Below 25 | 150-200 | 150-200 | 100-150 |
| Procedure, 36,737 | 154 | 256 | 383 | 328 |
| Finding, 31,433 | 291 | Below 25 | 250-300 | 250-300 |
| Disorder, 54,122 | 3,146 | Below 25 | 3,100-3,200 | 2,400-2,500 |

The [rounding and suppression test](coverage.md#english-general-practice) leaves the CMO share at 26.18% to two decimal places. Almost all matches depended on the treatment of initial capitalisation. With the same 2026 source held fixed, normalised matches ranged from 25.82% to 28.49% in the seven annual files starting in 2019. This uses later material retrospectively.

Across all nine sources the matching observations represented about 33% of observation additions, or about 23% when requiring uniqueness. A few observations shared wording with the MAxO pattern file. The separate 573 Unit Ontology names matched 47 GP identifiers. Never infer a test, result or unit from a shared spelling. Keep [small differences, concentrated volumes and overlaps](publication.md#disclosure-review) private.

## How much depends on the evidence rule?

Compare four snapshots for each source. Require the same active native identifier and verbatim name in **all four** for the stability check. Exclude historical CMO names with surrounding whitespace (49 in 2019, one in 2025) and MAxO classes with several names (12 in 2022). Never trim or choose one. The current release reader remains strict.

| Source | Snapshot dates, in order | Current | Stable | Current marker | Stable with marker, no hold flag | Also no direct reference flag |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| CMO | 2019-12-14, 2022-10-22, 2025-12-06, 2026-11-28 | 4,133 | 2,998 | 4,040 | 2,880 | 1,709 |
| MMO | 2019-03-23, 2022-12-10, 2025-12-20, 2026-10-10 | 853 | 663 | 826 | 615 | 571 |
| MAxO | 2019-11-22, 2022-12-19, 2025-04-24, 2026-01-15 | 1,930 | 327 | 897 | 157 | 78 |

- For CMO and MMO a marker means both `created_by` and `creation_date` are present and non-blank. [The same marker can survive a change of name](#does-the-creator-marker-follow-the-wording).
- For [MAxO](https://doi.org/10.1016/j.medj.2023.10.003) the exact identifier and name must occur in exactly one of the [editor file](https://github.com/monarch-initiative/MAxO/blob/v2026-01-15/src/ontology/maxo-edit.owl) (902), [pattern definitions](https://github.com/monarch-initiative/MAxO/blob/v2026-01-15/src/patterns/definitions.owl) (938) or [template](https://github.com/monarch-initiative/MAxO/blob/v2026-01-15/src/ontology/components/maxo-template.owl) (90). Of 919 native editor labels, 902 matched active names, 900 of those had a class declaration there and 897 also had an ORCID-shaped creator assertion on that subject. Only the last group has the marker. The [editing guide](https://github.com/monarch-initiative/MAxO/blob/v2026-01-15/src/ontology/README-editors.md) describes class generation from patterns. An identifier for a creator does not authenticate a person or establish authorship of the wording.
- Apply the [investigations hold flags](pilot.md#investigations-and-findings) to the current name. Separately flag any direct `xref` or `property_value: skos:` entry. A reference does not prove copying. Its absence does not exclude sources in definitions, inherited wording or other rights.

For CMO alone, uniqueness reduced the 144 matches to 132 (about 23% of observation additions). Requiring stability, the marker and no hold flag left about 12% of observation additions, with or without uniqueness. Also excluding direct reference flags left 33 unique matches. These are sensitivity tests. No rule establishes human authorship, approval, unchanged meaning or a bound on clinical coverage.

### Does the creator marker follow the wording?

In a separate check of the eight RGD files, 271 marked CMO identifiers and 22 marked MMO identifiers had a different comparable name at an earlier date. Of those, **216 and 13** respectively retained both fields verbatim through at least one difference. All 271 and 22 retained their date and the same creator string ignoring case. Ask for the naming decision and subsequent edits even when both fields agree.

To repeat the check, use the [historical name exclusions](#how-much-depends-on-the-evidence-rule) above. For each marked current identifier, compare its unmodified `name` with each earlier comparable name on the same identifier. Count it once if any differs. Among these, count the identifiers where at least one differing name also has exactly the current `created_by` and `creation_date`. Separately check all comparable earlier markers after lowercasing the creator only. This tests the annotation, without assuming who an alias represents.

Of the 1,709 CMO and 571 MMO records in the final column, 1,490 and 512 respectively still had non-empty reference lists after the quoted definition in the current `def` field. [Shimoyama et al.](https://doi.org/10.3389/fgene.2012.00087) describe consulting existing ontologies, protocols, vendor catalogues and publications. [Smith et al.](https://doi.org/10.1186/2041-1480-4-26) describe reviewing requested wording and manually writing definitions. These sources concern human and animal research. Trace the preferred name separately from its definition, then check whether the meaning fits the intended clinical use.

## Emergency care and laboratory lists

Apply the [same A&E comparison](emergency.md#how-much-of-the-wording-do-the-six-sources-share) to all five national fields in 2025-26, keeping missing displays in each coded denominator. Across nine sources the first and secondary diagnosis shares were about 23% and 29% respectively. Keep investigation and treatment results private.

Across nine sources fewer than 10% of the [112 Scottish laboratory spellings](laboratories.md) matched. Prioritise independently commissioned work on procedures and findings. Test method, specimen, unit, scale and whether a user is asking for a test or recording a result in the [clinical pilot](clinical-pilot.md).

The separate [alternative description test](alternatives.md#emergency-care-and-laboratory-lists) includes wording from a pattern file. Check the source of each alternative independently of the preferred name.

## Reproduce privately

```bash
python3.13 -m tools.pilot fetch candidates
python3.13 -m tools.pilot fetch investigations
python3.13 -m tools.pilot fetch measurements
python3.13 -m tools.pilot measurements > .private/pilot/results-measurements.json
```

The [register](../tools/pilot/releases.py) pins 39 files and sections across the three groups. Obtain the [Orphanet packs separately](pilot.md#orphanet-packs). Only `fetch` downloads data. The [comparison](../tools/pilot/measurements.py) returns aggregates with digests. Keep source records and all comparator wording, rankings and possible links out of authoring. [Synthetic cases](../tests/test_measurements.py) cover collisions, concentration, historical exclusions and evidence. Counts for different sources overlap and cannot be added.

## Sources and rights

RGD [CMO](https://github.com/rat-genome-database/CMO-Clinical-Measurement-Ontology/tree/49cbae146962de0a3e3e32ab3e99ed86fcd9feb4) and [MMO](https://github.com/rat-genome-database/MMO-Measurement-Method-Ontology/tree/f0a8ba9b9847650af96ebf0392507b6906ea90b1) ontology download files, versions above. [Rat Genome Database](https://rgd.mcw.edu/), Medical College of Wisconsin, Milwaukee, Wisconsin. © Medical College of Wisconsin. Accessed 23 December 2026. The eight files agreed byte for byte after decompression with the corresponding [measurement](https://download.rgd.mcw.edu/ontology/clinical_measurement/) and [method](https://download.rgd.mcw.edu/ontology/measurement_method/) archives. Use the pinned dates, including November's CMO. Compared selected names, markers and references locally. [No warranty](https://rgd.mcw.edu/wg/disclaimer) or endorsement.

The current files and RGD notice specify [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The OBO Foundry entries for [CMO](https://github.com/OBOFoundry/OBOFoundry.github.io/blob/a0fd34a5235bb242379d6bb13062ffcde7422e66/ontology/cmo.md) and [MMO](https://github.com/OBOFoundry/OBOFoundry.github.io/blob/a0fd34a5235bb242379d6bb13062ffcde7422e66/ontology/mmo.md) say CC0. The catalogue added this in [June](https://github.com/OBOFoundry/OBOFoundry.github.io/commit/35f980e7a633e5b4352d4cc34658528c43468848) and [July](https://github.com/OBOFoundry/OBOFoundry.github.io/commit/56683965e05e1137673c5f8cb4a96aa0364388e4) 2018. Both repositories added a CC BY 4.0 file on 31 October 2022 ([CMO](https://github.com/rat-genome-database/CMO-Clinical-Measurement-Ontology/commit/d8953f794163a18a61c7c7a18f6189a394c0c2ab), [MMO](https://github.com/rat-genome-database/MMO-Measurement-Method-Ontology/commit/fd3ac07228d943ddbda45093f3cfe8c5ddf07676)).

None of the six selected earlier OBO files has an embedded notice. A separate check of the headers before `[Term]` in every top-level `.obo` file in the two pinned repository trees (29 CMO, 19 MMO) found `terms:license` identifying CC BY 4.0 from 6 May 2026 in both. The preceding files, dated 25 and 18 April respectively, lack it. This dates changes in documentation. Ask RGD which grants covered the exact files and upstream contributions before considering adoption.

MAxO contributors, [Medical Action Ontology](https://github.com/monarch-initiative/MAxO/tree/v2026-01-15), releases above, [CC BY 4.0](https://github.com/monarch-initiative/MAxO/blob/v2026-01-15/LICENSE). Unit Ontology contributors, [12 October 2026](https://github.com/bio-ontology-research-group/unit-ontology/tree/v2026-10-12), [CC BY 4.0](https://github.com/bio-ontology-research-group/unit-ontology/blob/v2026-10-12/LICENSE.md). Accessed 23 December 2026. Selected native names, checked evidence and normalised spelling locally. No source records distributed. See also the [six source notices](pilot.md#source-notices).

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Contains public sector information licensed under the Open Government Licence v3.0. Scottish Government, Crown copyright, [publications and third-party exclusions](laboratories.md). See [NHS England terms and exceptions](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions).

**Courtesy of the U.S. National Library of Medicine.** RxNorm Current Prescribable Content, 7 December 2026. These comparisons do not reflect the most current or accurate data available from NLM. No endorsement implied. Retain the [RxNorm statement and citation](pilot.md#articles-and-other-sources).
