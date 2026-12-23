<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Can the six sources supply UK laboratory wording?

Only **nine of 112 distinct spellings** in three Scottish Government laboratory lists matched a [candidate](pilot.md). Most occurred in RxNorm. A word in a medicines catalogue may refer to a substance where a clinician needs to specify a request or a result. A missing spelling may reflect an abbreviation. None of the nine matches establishes equivalence.

Use these reports to plan independent review of laboratory work. Keep their wording outside both candidate pools. They have no stable per-entry identifiers, no attestation covering authorship of individual descriptions and no basis for weighting each entry by use. Some entries group multiple tests. Review the requested procedure, specimen, reported quantity, result and units separately in the [clinical pilot](clinical-pilot.md).

## What the lists measure

The [National Demand Optimisation Group](https://www.gov.scot/publications/national-demand-optimisation-group-ndog-phase-3-report/pages/5/) explains the selection. Specialist networks chose tests where variation in requesting was suspected or important. The Atlas used reported requesting data from Scottish health boards. The selection cannot establish which observations were most frequently recorded.

| Scottish Government publication | Entries | Distinct spellings | With abbreviation markup |
| --- | ---: | ---: | ---: |
| [Phase II, Table 1, 22 November 2019](https://www.gov.scot/publications/demand-optimisation-laboratory-medicine-phase-ii-report/pages/5/) | 70 | 69 | 38 |
| [Phase III, Appendix B, 24 March 2021](https://www.gov.scot/publications/national-demand-optimisation-group-ndog-phase-3-report/pages/10/) | 70 | 70 | 36 |
| [Phase IV, Annex G, 11 October 2021](https://www.gov.scot/publications/national-demand-optimisation-group-ndog-demand-optimisation-laboratory-medicine-phase-iv-report/pages/14/) | 25 | 25 | 8 |

The two 70-entry lists share only 42 normalised spellings. Each shares seven with the later blood sciences list. Four spellings occur in all three, 44 in two and 64 in one. Variation in naming, scope and granularity makes it unsafe to infer additions or withdrawals from these differences.

## Reproduce

Check the [candidate source terms and separately obtained Orphanet packs](pilot.md#orphanet-packs) first.

```bash
python -m tools.pilot fetch candidates
python -m tools.pilot fetch investigations
python -m tools.pilot fetch laboratories
python -m tools.pilot laboratories
```

The [release register](../tools/pilot/releases.py) pins each HTML section by its boundaries, byte count and SHA-256. Bytes outside those sections varied across downloads on 23 December 2026. The fetch also checks the modification date and OGL notice. Review the publication, third-party rights and extraction again if the checks fail. Only aggregate results leave the [comparison](../tools/pilot/laboratories.py).

1. Take the 21, 15, 30 and four non-empty cells in the four columns of Table 1. Retain repeated entries. Take the 70 paragraphs of Appendix B. For Annex G, omit Level 1 totals. Require identical visible entries and abbreviation flags in Levels 2 and 3. Count those 25 entries once.
2. Decode entities, strip surrounding whitespace and read the visible text including inline abbreviations. Ignore `title` attributes. Apply NFC, Unicode case folding and whitespace folding. Count an entry once even if several rows match. Repeat across the union, counting each spelling once. No synonym expansion, inferred maps or generated descriptions.
3. Exclude [Annex F](https://www.gov.scot/publications/national-demand-optimisation-group-ndog-demand-optimisation-laboratory-medicine-phase-iv-report/pages/13/). Its histopathology measures include requests, blocks, specimens and slides. The [Phase V dashboard](https://www.gov.scot/publications/national-demand-optimisation-group-ndog-demand-optimisation-laboratory-medicine-phase-v-final-report-june-2022/pages/8/) has its own scope and access arrangements. No dashboard data were used.

## Other UK leads

- The [2009 list attributed to Public Health England](https://www.gov.uk/guidance/public-health-laboratories-general-clinical-laboratory-tests) has 95 bullet points, including 12 under food, water and environmental testing. Some bullets identify specimens or groups. The page advises checking local availability. Do not count the other 83 as current clinical tests.
- The indexed abstract of the [Scottish study](https://doi.org/10.1016/j.jbi.2024.104771) reports 180 test codes and the [index entry for the corrigendum](https://europepmc.org/article/MED/40796442) reports 182. Both give 98.7% of test records in the SHARE study. The [full correction notice](https://doi.org/10.1016/j.jbi.2025.104891) was unavailable for verification. This study uses a different population and unit. The [software](https://github.com/HicResearch/ScottishLabData) uses Read and SNOMED CT. Its software licence does not settle rights in the underlying terminologies.
- Keep the [national laboratory catalogue](https://isd.digital.nhs.uk/trud/users/guest/filters/0/categories/1/items/77/licences), [South West London Pathology database](https://www.swlpath.nhs.uk/terms-of-use/) and [genomic test directory v9.2](https://www.england.nhs.uk/wp-content/uploads/2018/08/rare-and-inherited-disease-national-genomics-test-directory-v9.2.xlsx) out of authoring. The directory expressly reserves all rights. Check the [Read pathology subset](https://isd.digital.nhs.uk/trud/users/guest/filters/0/categories/38/items/23/licences) separately. Resolve [TRUD's account requirement](https://isd.digital.nhs.uk/trud/users/guest/filters/0/licence/1) and archive-specific exclusions before relying on onward redistribution.

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Scottish Government, Crown copyright, HTML publications above (ISBN 9781839603396, 9781800044913 and 9781802013313). [Third-party exclusions](https://www.gov.scot/crown-copyright/). See the [six sources and notices](pilot.md#source-notices) for candidate provenance and limitations.

**Courtesy of the U.S. National Library of Medicine.** RxNorm Current Prescribable Content, 7 December 2026. These comparisons do not reflect the most current or accurate data available from NLM. No endorsement implied. Retain the [RxNorm statement and citation](pilot.md#articles-and-other-sources).
