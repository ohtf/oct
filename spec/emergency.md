<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Does GP frequency transfer to emergency care?

Allowing emergency care to influence **471 of 20,000 places** raised the share of coded investigations from 80.05% to 99.87% and coded treatments from 82.97% to 99.68%. The share of GP additions fell by 0.013 percentage points. Both selections used English 2023-24 data and were scored on 2025-26.

These are exact identifier lookups within an existing recording system. They show why the [clinical pilot](clinical-pilot.md) needs separate settings. They cannot tell us how many OCT concepts clinicians will need. Keep every comparator identifier, description and selection out of authoring. The tool emits aggregates only.

The [separate spelling test](#how-much-of-the-wording-do-the-six-sources-share) found matches for 47.78% of coded chief complaints and 22.81% of first diagnoses. It found none for investigations or treatments in six years.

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
| 5,000 across thirteen groups | 90.86% | 89.92% | 89.09% | 91.42% | 89.21% | 91.95% | 92.84% |
| 20,000 by GP frequency | 99.303% | 94.90% | 96.71% | 93.22% | 90.51% | 80.05% | 82.97% |
| 20,000 across eight GP groups | 98.426% | 97.96% | 96.21% | 97.18% | 96.34% | 62.70% | 65.13% |
| 20,000 across six groups | 99.290% | 94.98% | 98.68% | 98.11% | 97.34% | 99.87% | 99.68% |
| 20,000 across thirteen groups | 98.424% | 97.96% | 98.52% | 97.90% | 97.17% | 98.75% | 99.07% |

Emergency percentages use **coded counts** in the scored year. For example, the six-group selection of 20,000 matched 2,320 of 20,231 first-diagnosis identifiers. Their 16,753,397 occurrences represent 98.11% of coded first diagnoses and **62.89% of all unplanned attendances**. No inference about the invalid or unsubmitted records is possible.

Of the 471 places that changed from the GP top 20,000, 470 already appeared lower in the GP file. The six-group selection left 863,705 more estimated GP additions outside. Moving from eight GP groups to thirteen combined groups changed just 66 places and left 104,870 more GP additions outside. These are exploratory comparisons. None of the rules considers severity or the need to distinguish similar meanings.

### Sensitivity to year

Repeat the two-year gap for all four available pairs. The earlier tests reuse historical tables and [revised GP data](coverage.md#how-often-would-a-selection-need-updating). Treat them as retrospective checks. They share years and the rules were explored on these data.

| Scored year | Places changed from GP top 20,000 to six groups | GP share lost, percentage points | Weakest emergency field by GP frequency | Weakest emergency field with six groups | Weakest GP group with six groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2022-23 | 240 | 0.0067 | 59.09% | 97.55% | 71.21% |
| 2023-24 | 251 | 0.0070 | 72.05% | 97.54% | 89.43% |
| 2024-25 | 319 | 0.0096 | 85.45% | 97.81% | 96.02% |
| 2025-26 | 471 | 0.0132 | 80.05% | 97.34% | 94.98% |

The number of first-diagnosis identifiers grew from 1,198 in 2022-23 to 5,509, 14,964 and 20,231 in successive years. A change in permitted values, coding practice or data quality can change the curve. Recheck the scope and weakest groups after each release. Use fresh sites and independently written tasks for any clinical claim.

## How much of the wording do the six sources share?

Compare the national displays in the 2025-26 CSV with the [46,585 candidate rows](pilot.md) selected independently of A&E data. The Symptom Ontology alone matched 36 complaint identifiers accounting for 45.62% of coded complaints. The two [additional sources](pilot.md#investigations-and-findings) together added 200,788 complaint counts and 236,592 first diagnoses to the four-source result. No selected candidate shared the spelling of an investigation or treatment in any of the six annual tables, even after normalisation.

| 2025-26 field | Identifiers with a match / all coded identifiers | Matched counts | Share of coded counts | Share requiring uniqueness on both sides | Coded counts without a display |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chief complaint | 45 / 200 | 9,047,095 | 47.78% | 46.47% | 56,481 |
| First diagnosis | 1,191 / 20,231 | 3,894,457 | 22.81% | 19.42% | 32,695 |
| Secondary diagnosis | 911 / 11,065 | 477,934 | 28.94% | 24.65% | 5,191 |
| Investigation | 0 / 52 | 0 | 0% | 0% | 0 |
| Treatment | 0 / 80 | 0 | 0% | 0% | 12 |

Trim the national display outside the final identifier, remove one final space-prefixed parenthesised suffix, preserve all inner qualifiers, then compare by NFC, case folding and collapsed whitespace. Count a match once per field and identifier even if several candidates match. For uniqueness require one candidate across both pools and one distinct A&E identifier for that spelling across all five fields in the year. Count repeated use of the same identifier once for this check. Missing displays (`None` or `NULL`, ignoring case) never match. Keep their counts in the coded denominator. One identifier in 2024-25 had a display in one field but lacked it in another. Never fill the gap from another field or file.

Capitalisation explains much of the result. Verbatim comparison after suffix removal matched **202 complaint counts** and 110,679 first diagnoses. Folding just the first character raised these to 8,846,509 and 3,657,863. Of 17,245 coded field-identifier pairs repeated in both annual publications for 2020-21 to 2023-24, 150 lacked a display in both. Every other display differed after trimming, yet agreed after normalisation even with its suffix. Presentation changes alone can alter a verbatim comparison.

As a control, look up the same identifier in the [2025-26 GP file](coverage.md) with all activity flags included. All 52 investigation identifiers occurred there. Only 48 shared the same normalised wording after suffix removal, accounting for 74.79% of coded investigations. For first diagnoses, requiring the same identifier and normalised wording in GP as well as one match in each of the three populations left 901 identifiers (18.86% of coded first diagnoses). GP and A&E reporting periods differ by four months. The two files use the same coding system and can differ in version.

### Variation between providers

Apply the national spelling result by identifier **within the same field** to [2025-26 provider counts](providers.md). These files cannot tell us what appeared on a clinician's screen. Require a lower bound of 10,000 coded counts per field and exclude `Unknown` locally. For each provider, vary the matched count and its complement to opposite ends of their published intervals. Take the minimum of the lower limits and the minimum of the upper limits to bound the lowest share. Use maxima for the highest.

| Field | Eligible providers | Lowest share with a normalised match | Highest share with a normalised match |
| --- | ---: | ---: | ---: |
| Chief complaint | 158 | 2.61-2.75% | 70.53-70.94% |
| First diagnosis | 154 | 5.19-8.20% | 45.34-51.75% |
| Secondary diagnosis | 48 | 12.23-19.23% | 35.66-47.51% |

The national complaint figure hides wide differences in what providers recorded. These are approximate ranges from publication rules, with no imputation or sampling model. Only 33.96% of all unplanned attendances had a coded complaint with a normalised match. A shared spelling can refer to another meaning. A missing spelling can conceal a synonym or a difference in granularity. None of the percentages estimates clinical coverage or authorises adoption. Test the intended distinctions independently.

```bash
python -m tools.pilot fetch candidates
python -m tools.pilot fetch investigations
python -m tools.pilot fetch emergency-wording
python -m tools.pilot emergency-wording > .private/pilot/results-emergency-wording.json
```

The [comparison](../tools/pilot/emergency_wording.py) checks the release hashes, counts and repeated displays, applies the same current candidates to all years and reports aggregates only. Use the [source notices](pilot.md#source-notices) with the results. No lists, matches or descriptions go to the authoring team.

## Reproduce

```bash
python -m tools.pilot fetch emergency
python -m tools.pilot emergency > .private/pilot/results-emergency.json
```

Python 3.13 verifies the [pinned files](../tools/pilot/releases.py). Use the annual `Attendances` rows only. The [2023-24 CSV](https://files.digital.nhs.uk/77/2ED6D3/AE_2324_ECDS_open_data_csv.csv) uses upper-case measures and grouped thousands. The [2025-26 CSV](https://files.digital.nhs.uk/C0/04ACD8/AE_2526_ECDS_open_data_csv.csv) includes three empty trailing fields. Read the final numeric parentheses as text. Require one row per identifier per field and period. Reconcile the summary rows and totals, including the shared attendance total. Check that the earlier four years agree between publications. The output includes the separate field denominators and cuts at 1,000, 5,000, 10,000, 20,000 and 50,000.

Use the CSV for identifiers. In the [2025-26 workbook](https://files.digital.nhs.uk/70/666D19/AE2526_ECDS_National_Data_Tables.xlsx), `Clinical` columns A, B, C and E give period, field, identifier and count. For 2025-26 only 28,440 of the 31,628 numeric field-identifier-count rows agreed exactly. Replacing every digit after position 15 in the CSV identifier with zero reproduced all 3,188 differences, including an investigation with 6,731,070 occurrences. All 24,056 numeric rows in the [previous workbook](https://files.digital.nhs.uk/C4/82ACBB/AE2425_ECDS_National_Data_Tables.xlsx) agreed with its [CSV](https://files.digital.nhs.uk/28/50A126/AE_2425_ECDS_open_data_csv.csv) for 2024-25. Never round or repair a key to force a match.

To check the [separately obtained January 2026 GPS file](coverage.md#reproduce-with-a-separately-obtained-package), add `--gps /path/to/SnomedINTL_GPSRelease_PRODUCTION_20260101T120000Z.txt` to the second command. Exact lookup including inactive entries found 51 of the 52 investigation identifiers, accounting for **88.74%** of coded investigations. The corresponding shares were 99.66% for complaints, 98.59% for first diagnoses, 98.58% for secondary diagnoses and 99.96% for treatment. This is a fixed snapshot during the reporting year and tests display availability only.

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). [Terms and third-party exceptions](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions). Global Patient Set © 2026 International Health Terminology Standards Development Organisation (SNOMED International), [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/). SNOMED CT® was originally created by the College of American Pathologists. The comparison used the unmodified package. No comparator data are distributed.
