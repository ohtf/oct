<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Which sources help with observations and procedures?

The Clinical Measurement Ontology (CMO) is worth investigating first. Only **144 of 11,199** English GP observation identifiers shared its wording in 2025-26, but those 144 accounted for **26.18% of observation additions**. The largest ten alone accounted for 17.24%. Ask the publisher to clarify rights, how the names were produced and which measurements apply to people before proposing any for review.

The [six pilot sources](pilot.md) have 46,585 rows. This separate comparison adds CMO, the Measurement Method Ontology (MMO) and the Medical Action Ontology (MAxO) for analysis only. Their 6,916 current rows have 6,901 distinct normalised spellings. The nine together have 53,501 rows and 52,123 spellings. Neither the three nor a separate Unit Ontology control enter a review queue, an estimate of candidate supply or the namespace.

## General practice

The table shows the number of GP identifiers with matching wording and the percentage of estimated additions **within each row's population**. Use [the English GP files](coverage.md#english-general-practice) with both activity states, 2.5 additions for suppressed counts and the current year's ranks. Remove one final parenthesised suffix, apply NFC, fold case and collapse whitespace. Count each GP identifier once. For uniqueness require just one GP identifier in the entire year and just one source row in the full comparison for that spelling. Calculate this before restricting to a group, rank or evidence category.

| GP population, 2025-26 | Six pilot sources | Three comparison sources | All nine | All nine, unique on both sides |
| --- | ---: | ---: | ---: | ---: |
| All 174,909 | 4,880 (1.804%) | 437 (14.048%) | 5,286 (15.849%) | 4,071 (11.429%) |
| Most frequent 20,000 | 883 (1.796%) | 206 (14.104%) | 1,082 (15.898%) | 918 (11.463%) |
| Observable entity, 11,199 | 12 (0.069%) | 156 (32.706%) | 167 (32.773%) | 143 (22.776%) |
| Procedure, 36,737 | 154 (0.094%) | 256 (0.590%) | 383 (0.676%) | 328 (0.561%) |
| Finding, 31,433 | 291 (2.743%) | 2 (below 0.001%) | 293 (2.743%) | 266 (2.628%) |
| Disorder, 54,122 | 3,146 (33.368%) | 3 (0.005%) | 3,148 (33.373%) | 2,466 (28.658%) |

CMO matched 728,913,060 of 2,784,512,742.5 estimated observation additions. The [rounding and suppression test](coverage.md#english-general-practice) gives 26.1769% to 26.1779% rounded outwards. Requiring verbatim agreement after suffix removal left only one identifier with 1,870 additions. Folding the first character alone recovered all 144. With the same 2026 source held fixed, normalised matches ranged from 25.82% to 28.49% in the seven annual files starting in 2019. This uses later material retrospectively.

MMO matched no observations and 0.255% of procedure additions. MAxO matched 0.408% of procedures. Its apparent 8.1843% of observation additions fell to 0.0005% with two-sided uniqueness. Seven observations sharing wording with MAxO's pattern file accounted for 8.1818 percentage points. None of the seven passed the uniqueness test. The separate 573 Unit Ontology names matched 47 GP identifiers, including no observations, and only 0.0020% of all additions. Never infer a test, result or unit from a shared spelling.

## How much depends on the evidence rule?

Compare four snapshots for each source. Require the same active native identifier and verbatim name in **all four** for the stability check. Exclude historical CMO names with surrounding whitespace (49 in 2019, one in 2025) and MAxO classes with several names (12 in 2022). Never trim or choose one. The current release reader remains strict.

| Source | Snapshot dates, in order | Current | Stable | Current marker | Stable with marker, no hold flag | Also no direct reference flag |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| CMO | 2019-12-14, 2022-10-22, 2025-12-06, 2026-11-28 | 4,133 | 2,998 | 4,040 | 2,880 | 1,709 |
| MMO | 2019-03-23, 2022-12-10, 2025-12-20, 2026-10-10 | 853 | 663 | 826 | 615 | 571 |
| MAxO | 2019-11-22, 2022-12-19, 2025-04-24, 2026-01-15 | 1,930 | 327 | 897 | 157 | 78 |

- For CMO and MMO a marker means both `created_by` and `creation_date` are present and non-blank. [Smith et al.](https://doi.org/10.1186/2041-1480-4-26) describe manually written definitions and use in animal research in 2013. Neither establishes who wrote a current name or whether its meaning fits UK clinical care.
- For [MAxO](https://doi.org/10.1016/j.medj.2023.10.003) the exact identifier and name must occur in exactly one of the [editor file](https://github.com/monarch-initiative/MAxO/blob/v2026-01-15/src/ontology/maxo-edit.owl) (902), [pattern definitions](https://github.com/monarch-initiative/MAxO/blob/v2026-01-15/src/patterns/definitions.owl) (938) or [template](https://github.com/monarch-initiative/MAxO/blob/v2026-01-15/src/ontology/components/maxo-template.owl) (90). Of 919 native editor labels, 902 matched active names, 900 of those had a class declaration there and 897 also had an ORCID-shaped creator assertion on that subject. Only the last group has the marker. The [editing guide](https://github.com/monarch-initiative/MAxO/blob/v2026-01-15/src/ontology/README-editors.md) describes class generation from patterns. An identifier for a creator does not authenticate a person or establish authorship of the wording.
- Apply the [investigations hold flags](pilot.md#investigations-and-findings) to the current name. Separately flag any direct `xref` or `property_value: skos:` entry. A reference does not prove copying. Its absence does not exclude sources in definitions, inherited wording or other rights.

For CMO alone, uniqueness reduced the 144 matches to 132 (22.7593%). Requiring stability, the marker and no hold flag left 108 (12.4280%), or 102 (12.3730%) with uniqueness. Also excluding direct reference flags left 33 unique matches (1.0296%). These are sensitivity tests. No rule establishes human authorship, approval, unchanged meaning or a bound on clinical coverage.

## Emergency care and laboratory lists

Apply the [same A&E comparison](emergency.md#how-much-of-the-wording-do-the-six-sources-share) to all five national fields in 2025-26, keeping missing displays in each coded denominator. The three sources added five of 52 investigation identifiers (546,472 of 59,794,972 counts, 0.914%) and two of 80 treatments (23,182 of 34,485,779, 0.067%). Only two investigations remained unique (242,035 counts, 0.405%). None of the three matched a chief complaint. Across nine sources, the first and secondary diagnosis shares were 22.81% and 29.01% respectively.

MMO matched one of the [112 Scottish laboratory spellings](laboratories.md), already in the six-source result. CMO, MAxO and the unit control matched none. The combined result stayed at nine. Prioritise independently commissioned work on procedures and findings. Test method, specimen, unit, scale and whether a user is asking for a test or recording a result in the [clinical pilot](clinical-pilot.md).

The separate [alternative description test](alternatives.md#emergency-care-and-laboratory-lists) matched five further investigations, accounting for 24.98% of coded counts. One match in the MAxO pattern file accounted for 11.69 percentage points alone. Check the source of each alternative independently of the preferred name.

## Reproduce privately

```bash
python3.13 -m tools.pilot fetch candidates
python3.13 -m tools.pilot fetch investigations
python3.13 -m tools.pilot fetch measurements
python3.13 -m tools.pilot measurements > .private/pilot/results-measurements.json
```

The [register](../tools/pilot/releases.py) pins 39 files and sections across the three downloads. Only `fetch` downloads data. The [comparison](../tools/pilot/measurements.py) returns aggregates with digests. Keep source records and all comparator wording, rankings and possible links out of authoring. [Synthetic cases](../tests/test_measurements.py) cover collisions, concentration, historical exclusions and evidence. Counts for different sources overlap and cannot be added.

## Sources and rights

Rat Genome Database contributors, [CMO](https://github.com/rat-genome-database/CMO-Clinical-Measurement-Ontology/tree/49cbae146962de0a3e3e32ab3e99ed86fcd9feb4) and [MMO](https://github.com/rat-genome-database/MMO-Measurement-Method-Ontology/tree/f0a8ba9b9847650af96ebf0392507b6906ea90b1), versions above. The eight files agreed byte for byte after decompression with the corresponding [measurement](https://download.rgd.mcw.edu/ontology/clinical_measurement/) and [method](https://download.rgd.mcw.edu/ontology/measurement_method/) archives. Use the pinned dates, including November's CMO. The 2026 release headers and repository licences state [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The OBO Foundry entries for [CMO](https://github.com/OBOFoundry/OBOFoundry.github.io/blob/a0fd34a5235bb242379d6bb13062ffcde7422e66/ontology/cmo.md) and [MMO](https://github.com/OBOFoundry/OBOFoundry.github.io/blob/a0fd34a5235bb242379d6bb13062ffcde7422e66/ontology/mmo.md) say CC0. The earlier files inspected have no embedded licence statement. Resolve this discrepancy with the publisher for each applicable version before considering adoption.

MAxO contributors, [Medical Action Ontology](https://github.com/monarch-initiative/MAxO/tree/v2026-01-15), releases above, [CC BY 4.0](https://github.com/monarch-initiative/MAxO/blob/v2026-01-15/LICENSE). Unit Ontology contributors, [12 October 2026](https://github.com/bio-ontology-research-group/unit-ontology/tree/v2026-10-12), [CC BY 4.0](https://github.com/bio-ontology-research-group/unit-ontology/blob/v2026-10-12/LICENSE.md). Accessed 23 December 2026. Selected native names, checked evidence and normalised spelling locally. No source records distributed. See also the [six source notices](pilot.md#source-notices).

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Contains public sector information licensed under the Open Government Licence v3.0. Scottish Government, Crown copyright, [publications and third-party exclusions](laboratories.md). See [NHS England terms and exceptions](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions).
