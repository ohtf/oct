<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# What does a hospital frequency ranking miss?

The 1,000 most frequent main procedure categories in England in 2023-24 accounted for **94.92% of episodes with a main procedure** in the 2025-26 extract. Those same categories accounted for **43.33% of procedure occurrences across all positions**. Even using every earlier category with a numeric main count raised that second share only to 48.45%.

The [admitted patient care publications](https://digital.nhs.uk/data-and-information/publications/statistical/hospital-admitted-patient-care-activity) use ICD-10 for diagnoses and OPCS-4 for procedures. This experiment tests how the choice of measure affects priorities within each classification. It uses public aggregate statistics only. No classification titles, mappings, category lists or individual records enter OCT. The counts cannot establish how many distinct clinical meanings are needed or how many a clinician can find.

## What counted

One finished consultant episode is a period of care under one consultant at one hospital. A patient may contribute several. The [metadata](https://files.digital.nhs.uk/75/F4E659/hosp-epis-stat-admi-metadata-2025-26.xlsx) distinguish day cases from other episodes ending on their start date. Bed days sum durations of episodes ending in the financial year. Neither measure is a severity score.

| 2025-26 measure | Diagnoses | Procedures | Unit |
| --- | ---: | ---: | --- |
| Primary or main position | 22,627,022 | 13,574,350 | Episodes |
| Day cases | 8,733,196 | 8,124,076 | Day case episodes, by primary or main category |
| Bed days | 45,123,255 | 25,500,051 | Days, by primary or main category |
| All positions | 173,290,954 | 43,623,371 | See below |

The [diagnosis workbook](https://files.digital.nhs.uk/93/0AF1FC/hosp-epis-stat-admi-diag-imd-2025-26-tab.xlsx) counts each diagnosis category once per episode in which it occurs. The [procedure workbook](https://files.digital.nhs.uk/42/F2F800/hosp-epis-stat-admi-proc-2025-26-tab.xlsx) counts every occurrence, including repetitions within an episode. Its 2,018 categories with a blank main count account for 21,807,553 occurrences (49.99%). Do not interpret blanks as confirmed zeroes, count auxiliary coding as separate interventions or sum these denominators.

Use only published numbers in each measure, including explicit zeroes. In the [diagnosis CSV](https://files.digital.nhs.uk/8B/C76110/hosp-epis-stat-admi-diag-2025-26.csv), 15 primary, 14 day case and no bed day counts are suppressed. In the [procedure CSV](https://files.digital.nhs.uk/F8/2E9779/hosp-epis-stat-admi-proc-2025-26.csv) the counts of suppressed cells are two, four and zero. The workbooks suppress 11 all-position diagnosis counts and no all-position procedure counts in this year. Never replace a `*` using a different table or infer a hidden count. Coding practice varies across providers.

## Freeze 1,000 places per classification

Use the [corrected 2023-24 files](https://digital.nhs.uk/data-and-information/publications/statistical/hospital-admitted-patient-care-activity/2023-24), available on 3 October 2024 before the [2025-26 period](https://digital.nhs.uk/data-and-information/publications/statistical/hospital-admitted-patient-care-activity/2025-26) began. The correction concerned the primary diagnosis columns and the unit counted in the all-procedures tables. Rank by descending numeric count, breaking ties by ascending category as text.

For the two-position rule, balance the earlier primary and all-position counts. For four measures, include earlier day cases and bed days as well. The [shared allocation rule](emergency.md#a-fixed-budget-across-settings) gives the next place to the measure with the lowest share already selected, then credits the chosen category in every measure where it appears. Ties between measures use alphabetical order: `all_positions`, `bed_days`, `day_cases`, `primary`. Every percentage below uses its own later denominator.

| Selection in 2023-24 | Places changed from primary | 2025-26 primary | Day cases | Bed days | All positions |
| --- | ---: | ---: | ---: | ---: | ---: |
| Diagnoses, primary | 0 | 87.97% | 87.90% | 83.70% | 56.72% |
| Diagnoses, all positions | 396 | 78.80% | 77.26% | 75.37% | 89.93% |
| Diagnoses, balance two | 147 | 86.08% | 85.78% | 82.47% | 86.05% |
| Diagnoses, balance four | 169 | 85.78% | 85.58% | 84.74% | 85.76% |
| Procedures, main | 0 | 94.92% | 96.13% | 91.24% | 43.33% |
| Procedures, all positions | 428 | 90.30% | 92.06% | 84.30% | 93.17% |
| Procedures, balance two | 285 | 92.46% | 93.98% | 87.67% | 92.28% |
| Procedures, balance four | 332 | 91.84% | 92.42% | 91.75% | 91.61% |

The procedure selection balancing four measures captured 39,961,271 occurrences across all positions, up from 18,902,120 for the main ranking. It captured 418,386 fewer main episodes. The [clinical pilot](clinical-pilot.md) should include secondary diagnoses and accompanying detail, with explicit rules for composition. Clinical reviewers must decide which gaps matter.

### Sensitivity to period and data source

The adjacent-year comparisons are retrospective. The [2024-25 files](https://digital.nhs.uk/data-and-information/publications/statistical/hospital-admitted-patient-care-activity/2024-25) appeared on 25 September 2025, during the following financial year. At 1,000 places the 2023-24 main procedure ranking captured 94.93% of main episodes and 43.81% of occurrences in 2024-25. The 2024-25 ranking captured 95.00% and 43.34% in 2025-26. At 5,000 places the two-year test still captured only 47.98% of occurrences by main frequency, compared with 99.77% by all-position frequency.

Check CSV primary counts against non-blank workbook main counts. In 2023-24, eight diagnosis categories occur only in the CSV primary column (all zero), two only in the workbook main column and one shared value differs. The 2025-26 workbook has one additional main diagnosis row. The 2023-24 and 2024-25 workbooks have 13 and five additional main procedure rows respectively. All other shared entries agree, including suppression markers. Switching to the workbook main ranking changes no top 1,000 membership in any year. At 2,000 and 5,000 it changes one and four places respectively for 2023-24 procedures. Keep the CSV as the primary source throughout.

## Reproduce

```bash
python -m tools.pilot fetch hospital
python -m tools.pilot hospital > .private/pilot/results-hospital.json
```

Python 3.13 checks the [12 pinned downloads](../tools/pilot/releases.py). In each CSV use category `DIAG_4_01` or `OPERTN_4_01`, `FCE_SUM`, `FCE_DAY_CASES` and `FCE_BED_DAYS`, accepting the published column variants. Insert the missing decimal point after character three in the 2023-24 CSVs. Retain only full matches to `[A-Z][0-9]{2}[.][0-9A-Z]`. This omits two special procedure keys in the 2024-25 CSV and one irregular all-position diagnosis row in each of the first two workbooks. Read columns A, H and I on the four-character all-positions sheet. Check the shape, unique categories and non-negative counts. The JSON includes all three year pairs at 100, 500, 1,000, 2,000 and 5,000 places, along with the exclusions and cross-checks.

Contains information from NHS England, licensed under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). [Terms and third-party exceptions](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions). No rights to redistribute either classification are assumed.
