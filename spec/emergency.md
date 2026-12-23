<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Does GP frequency transfer to emergency care?

Allowing emergency care to influence **471 of 20,000 places** raised the share of coded investigations from 80.05% to 99.87% and coded treatments from 82.97% to 99.68%. The share of GP additions fell by 0.013 percentage points. Both selections used English 2023-24 data and were scored on 2025-26.

These are exact identifier lookups within an existing recording system. They show why the [clinical pilot](clinical-pilot.md) needs separate settings. They cannot tell us how many OCT concepts clinicians will need. Keep every comparator identifier, description and selection out of authoring. The tool emits aggregates only.

## What counted

The [Emergency Care Data Set (ECDS) national tables](https://digital.nhs.uk/data-and-information/publications/statistical/hospital-accident--emergency-activity/2025-26) describe unplanned A&E attendances in England. The [metadata](https://files.digital.nhs.uk/D2/087EB2/AE_2526_Metadata.xlsx) identify five clinical fields using SNOMED CT. Use each field's own total. Several investigations, treatments or secondary diagnoses can appear for a single attendance. Never sum the five fields or add them to GP activity.

| 2025-26 field | Identifiers | Coded count | Invalid | Not submitted | Field total | Coded share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Chief complaint | 200 | 18,935,483 | 2,795,003 | 4,909,098 | 26,639,584 | 71.08% |
| First diagnosis | 20,231 | 17,075,799 | 1,551,643 | 8,012,142 | 26,639,584 | 64.10% |
| Secondary diagnosis | 11,065 | 1,651,354 | 184,598 | No row | 1,835,952 | 89.95% |
| Investigation | 52 | 59,794,972 | 361,825 | 6,928,465 | 67,085,262 | 89.13% |
| Treatment | 80 | 34,485,779 | 678,423 | 6,301,497 | 41,465,699 | 83.17% |

“Coded” means a published numeric identifier. Absence of a `Not Submitted` row gives no evidence of complete submission. A count can include a recording that no intervention was indicated. A small number of investigation categories cannot test the detail needed to report laboratory results. The tables do not identify the combinations recorded in a single attendance. The [provider comparison](providers.md) bounds the overlap of chief complaint and first diagnosis.

## A fixed budget across settings

Use the [2023-24 GP publication](https://digital.nhs.uk/data-and-information/publications/statistical/mi-snomed-code-usage-in-primary-care/2023-24) (August to July) and [2023-24 ECDS publication](https://digital.nhs.uk/data-and-information/publications/statistical/hospital-accident--emergency-activity/2023-24) (April to March). Both were published in 2024 before either scored period began. Skipping a year avoids a four-month overlap between a GP baseline and the following emergency year. The [previous-year GP-only test](coverage.md) has a more recent baseline.

Compare four allocation rules. Take the most frequent GP identifiers, balance the [eight GP suffix groups](coverage.md#a-different-use-of-20000-places), balance the whole GP file with five emergency fields, or balance all thirteen groups separately. For each balanced selection:

1. Give the next place to the group with the lowest share of its own baseline count already included. Break ties by ascending group name, using the original emergency field names, `GP` or the lower-case suffixes.
2. Take its highest-count remaining identifier, breaking ties by ascending identifier as text. Count suppressed GP values as 2.5.
3. Charge one place and update **every** group containing the identifier. Stop at the budget. Freeze membership before scoring the later year.

| Selection | GP additions | Weakest GP group | Chief complaint | First diagnosis | Secondary diagnosis | Investigation | Treatment |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5,000 by GP frequency | 95.75% | 72.43% | 75.92% | 58.08% | 51.24% | 39.73% | 36.12% |
| 5,000 across six groups | 95.37% | 74.05% | 92.14% | 93.73% | 91.90% | 95.82% | 97.25% |
| 5,000 across thirteen groups | 90.87% | 89.92% | 89.09% | 91.41% | 89.21% | 91.95% | 92.84% |
| 20,000 by GP frequency | 99.303% | 94.90% | 96.71% | 93.22% | 90.51% | 80.05% | 82.97% |
| 20,000 across eight GP groups | 98.426% | 97.96% | 96.21% | 97.18% | 96.34% | 62.70% | 65.13% |
| 20,000 across six groups | 99.290% | 94.98% | 98.68% | 98.11% | 97.34% | 99.87% | 99.68% |
| 20,000 across thirteen groups | 98.425% | 97.96% | 98.52% | 97.90% | 97.17% | 98.75% | 99.07% |

Emergency percentages use **coded counts** in the scored year. For example, the six-group selection of 20,000 matched 2,320 of 20,231 first-diagnosis identifiers. Their 16,753,397 occurrences represent 98.11% of coded first diagnoses and **62.89% of all unplanned attendances**. No inference about the invalid or unsubmitted records is possible.

Of the 471 places that changed from the GP top 20,000, 470 already appeared lower in the GP file. The six-group selection left 863,705 more estimated GP additions outside. Moving from eight GP groups to thirteen combined groups changed just 66 places and left 89,890 more GP additions outside. These are exploratory comparisons. None of the rules considers severity or the need to distinguish similar meanings.

### Sensitivity to year

Repeat the two-year gap for all four available pairs. The earlier tests reuse historical tables and [revised GP data](coverage.md#how-often-would-a-selection-need-updating). Treat them as retrospective checks. They share years and the rules were explored on these data.

| Scored year | Places changed from GP top 20,000 to six groups | GP share lost, percentage points | Weakest emergency field by GP frequency | Weakest emergency field with six groups | Weakest GP group with six groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2022-23 | 240 | 0.0067 | 59.09% | 97.55% | 71.21% |
| 2023-24 | 251 | 0.0070 | 72.05% | 97.54% | 89.45% |
| 2024-25 | 319 | 0.0096 | 85.45% | 97.81% | 96.02% |
| 2025-26 | 471 | 0.0132 | 80.05% | 97.34% | 94.98% |

The number of first-diagnosis identifiers grew from 1,198 in 2022-23 to 5,509, 14,964 and 20,231 in successive years. A change in permitted values, coding practice or data quality can change the curve. Recheck the scope and weakest groups after each release. Use fresh sites and independently written tasks for any clinical claim.

## Reproduce

```bash
python -m tools.pilot fetch emergency
python -m tools.pilot emergency > .private/pilot/results-emergency.json
```

Python 3.13 verifies the [pinned files](../tools/pilot/releases.py). Use the annual `Attendances` rows only. The [2023-24 CSV](https://files.digital.nhs.uk/77/2ED6D3/AE_2324_ECDS_open_data_csv.csv) uses upper-case measures and grouped thousands. The [2025-26 CSV](https://files.digital.nhs.uk/C0/04ACD8/AE_2526_ECDS_open_data_csv.csv) includes three empty trailing fields. Read the final numeric parentheses as text. Require one row per identifier per field and period. Reconcile the summary rows and totals, including the shared attendance total. Check that the earlier four years agree between publications. The output includes the separate field denominators and cuts at 1,000, 5,000, 10,000, 20,000 and 50,000.

Use the CSV for identifiers. In the [2025-26 workbook](https://files.digital.nhs.uk/70/666D19/AE2526_ECDS_National_Data_Tables.xlsx), `Clinical` columns A, B, C and E give period, field, identifier and count. For 2025-26 only 28,440 of the 31,628 numeric field-identifier-count rows agreed exactly. Replacing every digit after position 15 in the CSV identifier with zero reproduced all 3,188 differences, including an investigation with 6,731,070 occurrences. All 24,056 numeric rows in the [previous workbook](https://files.digital.nhs.uk/C4/82ACBB/AE2425_ECDS_National_Data_Tables.xlsx) agreed with its [CSV](https://files.digital.nhs.uk/28/50A126/AE_2425_ECDS_open_data_csv.csv) for 2024-25. Never round or repair a key to force a match.

To check the [separately obtained January 2026 GPS file](coverage.md#reproduce-with-a-separately-obtained-package), add `--gps /path/to/SnomedINTL_GPSRelease_PRODUCTION_20260101T120000Z.txt` to the second command. Exact lookup including inactive entries found 51 of the 52 investigation identifiers, accounting for **88.74%** of coded investigations. The corresponding shares were 99.66% for complaints, 98.59% for first diagnoses, 98.58% for secondary diagnoses and 99.96% for treatment. This is a fixed snapshot during the reporting year and tests display availability only.

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). [Terms and third-party exceptions](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions). Global Patient Set © 2026 International Health Terminology Standards Development Organisation (SNOMED International), [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/). SNOMED CT® was originally created by the College of American Pathologists. The comparison used the unmodified package. No comparator data are distributed.
