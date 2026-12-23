<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Mental health recording

The [balanced 20,000 identifiers](settings.md) reached 95% in each of 15 national groups in the latest comparison. They missed **every reported SNOMED CT presenting complaint** in the Mental Health Services Data Set (MHSDS). Giving priority to earlier mental health recording changed 97 places and brought all 18 groups above 95% in 2025-26. The same rule missed every presenting complaint a year earlier, when the field was new.

This is a retrospective test of exact identifiers. It uses restricted groups of diagnoses, recorded inconsistently. It cannot establish clinical coverage, completeness of care records or the number of concepts OCT needs. Ask clinicians to include changes of setting and of recording task in the [independent study](clinical-pilot.md). Keep all comparator content and selections out of authoring.

The [community care activity comparison](community.md) concerns a separate dataset. Its field counts cannot supply another identifier ranking.

## Which people are represented?

In [NHS England's exploratory analysis](https://digital.nhs.uk/supplementary-information/2026/mental-health-services-dataset---exploratory-analysis-of-diagnosis-recording-2016-17-to-2025-26), Table 1 counts 4,471,798 people in contact with services in 2025-26. Of these **348,199 (7.79%)** had a diagnosis recorded during the year across coding schemes, or 345,171 (7.72%) after excluding unknowns. The larger figure of 851,467 includes earlier diagnoses. The [MHSDS FAQ](https://digital.nhs.uk/data-and-information/publications/statistical/mental-health-services-monthly-statistics/mhsds-faq) explains why a diagnosis may be absent. No prevalence estimate follows.

Use the published counts directly. In the original Table 1 `V36` references `K43` instead of `K36` and `V43` divides by `J15`, the previous year's contact count. Recalculate with `K36/K33` and `K43/K33`. The note for “any diagnosis” names primary, provisional and secondary diagnoses. [Presenting complaint replaced provisional diagnosis in April 2024](https://digital.nhs.uk/data-and-information/find-data-and-publications/statement-of-administrative-sources/methodological-changes/the-move-to-version-6-of-mhsds). Treat it separately. A presenting complaint need not be a diagnosis.

Tables 2, 3a, 3b and 4 report people separately for each identifier. A person can appear in several rows. Count **person-identifier pairs within a field and year**. NHS England restricted the tables to mental health and general conditions. Use only the sections marked `SNOMED` with recognised identifiers. Leave other schemes and the unrecognised submissions in Table 5 outside the comparison. Each percentage range below is rounded outwards.

| 2025-26 field | People across schemes, excluding unknowns | Positive SNOMED identifiers | Of which suppressed | Reported SNOMED pairs | Possible share of field's people in those rows |
| --- | ---: | ---: | ---: | ---: | ---: |
| Primary diagnosis | 299,016 | 195 | 122 | 61,651 to 62,279 | 15.21% to 20.83% |
| Secondary diagnosis | 102,152 | 785 | 520 | 31,046 to 33,580 | 3.03% to 32.88% |
| Presenting complaint | 23,496 | 5 | 0 | 7,612 to 7,630 | 27.80% to 32.48% |

For the last column assume each row belongs to the corresponding Table 1 population. At least the lower count in the largest row must be represented. At most the sum of upper counts or the field's population could be represented, whichever is smaller. The workbook cannot resolve overlap. The comparison below concerns only the pairs, even when the match rate is 100%.

## Does the earlier ranking transfer?

Use the [same earlier ranking and periods](settings.md#allocate-20000-places). Score each mental health field for April to March. Include a suppressed cell as 1 to 4, a published 5 as 5 to 7, a larger count as the published value ±2 and zero as zero. For the lower share use low counts among matches and high counts among misses. Reverse those choices for the upper share. These ranges allow for disclosure control only.

| Scored year | Primary diagnosis | Secondary diagnosis | Provisional diagnosis | Presenting complaint |
| --- | ---: | ---: | ---: | ---: |
| 2022-23 | 80.84% to 85.81% | 73.52% to 83.57% | 52.73% to 52.79% | No field |
| 2023-24 | 75.45% to 80.41% | 77.80% to 85.55% | 51.36% to 51.42% | No field |
| 2024-25 | 89.20% to 92.73% | 80.93% to 84.25% | No field | 0% |
| 2025-26 | 98.46% to 98.90% | 85.29% to 87.86% | No field | 0% |

In 2025-26 the selection matched 110 of the 195 primary diagnosis identifiers. One identifier accounted for 73.05% to 73.80% of primary pairs. Removing its row from both sides of the comparison left 94.20% to 95.84%. Of 785 secondary diagnosis identifiers, 577 matched. Even **all 189,698 distinct identifiers** in the earlier four settings accounted for only 92.81% to 92.88% of presenting complaint pairs. Increasing the budget alone cannot fill this gap.

The [January 2026 Global Patient Set](coverage.md#exact-identifier-lookup-in-gps) contained every identifier with a positive count in these three sections in 2025-26. Requiring active status in that release left 192 primary diagnosis identifiers (96.54% to 96.60% of pairs), 776 secondary (99.72% to 99.83%) and four presenting complaints (92.81% to 92.88%). A cross-edition lookup says nothing about the status or suitability of the identifier in the UK at the time of use.

## One budget for five settings

Reserve a place for each distinct identifier with a positive **numeric** count in the previous year in a continuing mental health field. Compare including `*` as well. Give a new field no history. In another comparison also reserve the three [A&E specification fields](etos.md) valid for the whole scored year. Deduplicate the priority identifiers and sort them as text. Fill the remaining places from the earlier 15-group order, skipping identifiers already selected. Credit each identifier across all fields. Never add the volumes.

| Priority for 2025-26 | Reserved | Changed at 20,000 | Primary pairs | Secondary pairs | Presenting complaint pairs | Places for 95% across 18 groups |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| None | 0 | 0 | 98.46% to 98.90% | 85.29% to 87.86% | 0% | Unreachable |
| Mental health, numeric | 305 | 97 | 99.56% to 99.88% | 97.31% to 98.87% | 100% | 19,415 |
| Mental health, including suppressed | 802 | 301 | 99.79% to 99.95% | 98.58% to 99.54% | 100% | 19,625 |
| Numeric and ETOS 4.0.7 | 607 | 197 | 99.56% to 99.87% | 97.33% to 98.88% | 100% | 19,520 |
| Numeric and ETOS 4.0.8 | 616 | 203 | 99.56% to 99.87% | 97.34% to 98.88% | 100% | 19,526 |

The last column gives the shortest prefix of each fixed order meeting 95% in each coded group. Vary GP counts as in the [GP sensitivity test](coverage.md#english-general-practice) and MHSDS cells as above. Find the first rank where the upper share reaches 95% and the first where the lower share does. Include unranked observations in the denominator. Take the maximum across groups, leaving the result undefined if any group falls short. For each finite result here the two ranks agree. A threshold describes one ordering and uses the scored counts to choose where to stop.

At 20,000 with numeric counts and ETOS 4.0.7 the same selection matched 97.31% of estimated GP additions, 96.73% in the weakest GP group, 95.94% in the weakest coded A&E field, 96.73% of all dispensing items and 96.72% of stock pairs. Every [eligible A&E provider](providers.md#which-providers-fall-below-95) reached 99.75% for coded chief complaints and 98.56% for investigations. Between 17 and 41 of 154 providers still fell below 95% for first diagnoses. The lowest first diagnosis share was at most 83.31%.

**This is not a prospective forecast.** All previous-year MHSDS counts come from a single publication on 11 November 2026. Only one transition has history for the new field. In 2024-25 the numeric rule plus ETOS 4.0.7 matched just 84.17% to 87.07% of secondary pairs and no presenting complaints at 20,000. Neither that year nor either earlier test reached 95% across all 18 groups even at the end of the order. Repeat the test on new data with the rule specified in advance.

## Reproduce privately

Use the unchanged [November 2026 workbook](https://digital.nhs.uk/supplementary-information/2026/mental-health-services-dataset---exploratory-analysis-of-diagnosis-recording-2016-17-to-2025-26) obtained separately. `fetch settings` suffices for the basic comparison. To include the [ETOS workbooks](etos.md#reproduce-privately), use `fetch providers`. The [GPS release](coverage.md#reproduce-with-a-separately-obtained-package) is also optional.

```bash
python -m tools.pilot fetch settings
python -m tools.pilot mental-health /path/to/mhsds-recording.xlsx
python -m tools.pilot fetch providers
python -m tools.pilot mental-health /path/to/mhsds-recording.xlsx \
  --etos /path/to/ecds_etos_v4.0.7.xlsx /path/to/ecds_etos_v4.0.8.xlsx \
  --gps /path/to/SnomedINTL_GPSRelease_PRODUCTION_20260101T120000Z.txt \
  > .private/pilot/results-mental-health.json
```

The [reader](../tools/pilot/mental.py) checks the workbook SHA-256 (`4a7a6b3f7bd3e818a93c5963eeb127ba8b8074d2a0ace810b370400b071a6b8d`), sheet and field headings, dated columns and identifier sections. Accept exact positive integer keys up to 15 digits in numeric cells and longer keys only as text. Check concept partitions and reject formulas and repeated identifiers within a field. The code ignores descriptions, including a missing display. [Synthetic tests](../tests/test_mental.py) cover suppression, changed fields, conflicting denominators and the shared budget.

Statistical data: Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). [Terms and exceptions](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions). Information standards and third-party terminology have separate rights. NHS Business Services Authority Open Data, England, PCA and provisional and finalised SCMD, October 2021 to October 2025, accessed 23 December 2026. NHSBSA Copyright 2021-2026 (PCA). This AI-assisted analysis uses NHSBSA data and has not been reviewed or approved by NHSBSA. Contact NHSBSA Data Services before publishing as requested by the publisher.

Global Patient Set © 2026 International Health Terminology Standards Development Organisation (SNOMED International), [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/). SNOMED CT® was originally created by the College of American Pathologists. The comparison used the unmodified package. No comparator data are distributed.
