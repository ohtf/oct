<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Does GP frequency transfer to emergency care?

Allowing emergency care to influence **471 of 20,000 places** raised the share of coded investigations from about 80% to over 99% and coded treatments from about 83% to over 99%. The share of GP additions fell by less than 0.02 percentage point. Both selections used English 2023-24 data and were scored on 2025-26.

These are exact identifier lookups within an existing recording system. They show why the [clinical pilot](clinical-pilot.md) needs separate settings. They cannot tell us how many OCT concepts clinicians will need. Keep every comparator identifier, description and selection out of authoring. The tool emits aggregates only.

The [separate spelling test](#how-much-of-the-wording-do-the-six-sources-share) found matches for about 48% of coded chief complaints and 22.81% of first diagnoses. The results were much weaker for investigations and treatments.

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
| 5,000 by GP frequency | 95.75% | 72.43% | About 76% | 58.08% | 51.24% | About 40% | About 36% |
| 5,000 across six groups | 95.37% | 74.05% | About 92% | 93.73% | 91.90% | About 96% | About 97% |
| 5,000 across thirteen groups | 90.86% | 89.92% | About 89% | 91.42% | 89.21% | About 92% | About 93% |
| 20,000 by GP frequency | 99.30% | 94.90% | About 97% | 93.22% | 90.51% | About 80% | About 83% |
| 20,000 across eight GP groups | About 98.4% | 97.96% | About 96% | 97.18% | 96.34% | About 63% | About 65% |
| 20,000 across six groups | 99.29% | 94.98% | About 99% | 98.11% | 97.34% | Over 99% | Over 99% |
| 20,000 across thirteen groups | About 98.4% | 97.96% | About 99% | 97.90% | 97.17% | About 99% | Over 99% |

Emergency percentages use **coded counts** in the scored year. For example, the six-group selection of 20,000 matched 2,320 of 20,231 first-diagnosis identifiers. Their occurrences represent 98.11% of coded first diagnoses and **62.89% of all unplanned attendances**. No inference about the invalid or unsubmitted records is possible. Report rounded shares for the three smaller fields and keep exact changes private.

Most of the 471 replacements already appeared lower in the GP file. Moving from eight GP groups to thirteen combined groups changed 66 places and reduced the share of GP additions by less than 0.01 percentage point. These are exploratory comparisons. None of the rules considers severity or the need to distinguish similar meanings.

### Sensitivity to year

Repeat the two-year gap for all four available pairs. The earlier tests reuse historical tables and [revised GP data](coverage.md#how-often-would-a-selection-need-updating). Treat them as retrospective checks. They share years and the rules were explored on these data.

| Scored year | Places changed from GP top 20,000 to six groups | GP share lost, percentage points | Weakest emergency field by GP frequency | Weakest emergency field with six groups | Weakest GP group with six groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2022-23 | 240 | Below 0.01 | About 59% | 97.55% | 71.21% |
| 2023-24 | 251 | Below 0.01 | About 72% | 97.54% | 89.43% |
| 2024-25 | 319 | Below 0.01 | About 85% | 97.81% | 96.02% |
| 2025-26 | 471 | Below 0.02 | About 80% | 97.34% | 94.98% |

The number of first-diagnosis identifiers grew from 1,198 in 2022-23 to 5,509, 14,964 and 20,231 in successive years. A change in permitted values, coding practice or data quality can change the curve. Recheck the scope and weakest groups after each release. Use fresh sites and independently written tasks for any clinical claim.

## How much of the wording do the six sources share?

Compare the national displays in the 2025-26 CSV with the [46,585 candidate rows](pilot.md) selected independently of A&E data. Keep the changes from the two [additional sources](pilot.md#investigations-and-findings) private. Withhold counts in the three smallest fields and omit the two smallest fields altogether. Where one identifier can account for much of the volume, even an upper limit on a share can imply which entries did not match. Check [disclosure by subtraction](publication.md#disclosure-review) as well.

| 2025-26 field | Identifiers with a match / all coded identifiers | Matched counts | Share of coded counts | Share requiring uniqueness on both sides | Coded counts without a display |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chief complaint | Withheld | Withheld | About 48% | About 46% | Withheld |
| First diagnosis | 1,191 / 20,231 | 3,894,457 | 22.81% | 19.42% | 32,695 |
| Secondary diagnosis | 911 / 11,065 | 477,934 | 28.94% | 24.65% | 5,191 |

Trim the national display outside the final identifier, remove one final space-prefixed parenthesised suffix, preserve all inner qualifiers, then compare by NFC, case folding and collapsed whitespace. Count a match once per field and identifier even if several candidates match. For uniqueness require one candidate across both pools and one distinct A&E identifier for that spelling across all five fields in the year. Count repeated use of the same identifier once for this check. Missing displays (`None` or `NULL`, ignoring case) never match. Keep their counts in the coded denominator. Never fill the gap from another field or file.

Capitalisation explains much of the result. Verbatim comparison after suffix removal matched 361 first-diagnosis identifiers. Folding just the first character raised this to 1,139. Comparing 17,245 coded field-identifier pairs repeated in both annual publications for 2020-21 to 2023-24 showed widespread differences after trimming that disappeared after normalisation even with the suffix. Presentation changes alone can alter a verbatim comparison.

As a control, look up the same identifier in the [2025-26 GP file](coverage.md) with all activity flags included. The investigation identifiers agreed much more often than their displays. Matching the identifier and normalised wording after suffix removal accounted for about three quarters of coded investigations. For first diagnoses, requiring the same identifier and normalised wording in GP as well as one match in each of the three populations left 901 identifiers (18.86% of coded first diagnoses). GP and A&E reporting periods differ by four months. The two files use the same coding system and can differ in version.

### Variation between providers

Apply the national spelling result by identifier **within the same field** to [2025-26 provider counts](providers.md). These files cannot tell us what appeared on a clinician's screen. Require a lower bound of 10,000 coded counts per field and exclude `Unknown` locally. For each provider, vary the matched count and its complement to opposite ends of their published intervals.

| Field | Eligible providers | Ranks omitted at each end | Bounds on the middle shares with a normalised match |
| --- | ---: | ---: | ---: |
| Chief complaint | 158 | 39 | 35-55% |
| First diagnosis | 154 | 38 | 15-30% |
| Secondary diagnosis | 48 | 12 | 15-40% |

Order the lower limits and upper limits separately. Omit a quarter of the ranks at each end, rounding the number omitted down. Take the first remaining lower limit and the last remaining upper limit, rounding outwards to five percentage points. At least half the providers' shares must lie within these bounds. Their order can change under different rounding assumptions. Omit the interval if there are fewer than four providers. Keep local extremes private.

About one third of all unplanned attendances had a coded complaint with a normalised match. A shared spelling can refer to another meaning. A missing spelling can conceal a synonym or a difference in granularity. None of the percentages estimates clinical coverage or authorises adoption. Test the intended distinctions independently.

Check the [candidate source terms and separately obtained Orphanet packs](pilot.md#orphanet-packs) first.

```bash
python -m tools.pilot fetch candidates
python -m tools.pilot fetch investigations
python -m tools.pilot fetch emergency-wording
python -m tools.pilot emergency-wording > .private/pilot/results-emergency-wording.json
```

The [comparison](../tools/pilot/emergency_wording.py) checks the release hashes, counts and repeated displays and applies the same current candidates to all years. It no longer reports the count for the largest individual match. The remaining aggregates can still include small cells. Keep the entire output private. Use the [source notices](pilot.md#source-notices) with the results. No lists, matches or descriptions go to the authoring team.

## Reproduce

```bash
python -m tools.pilot fetch emergency
python -m tools.pilot emergency > .private/pilot/results-emergency.json
```

Python 3.13 verifies the [pinned files](../tools/pilot/releases.py). Use the annual `Attendances` rows only. The [2023-24 CSV](https://files.digital.nhs.uk/77/2ED6D3/AE_2324_ECDS_open_data_csv.csv) uses upper-case measures and grouped thousands. The [2025-26 CSV](https://files.digital.nhs.uk/C0/04ACD8/AE_2526_ECDS_open_data_csv.csv) includes three empty trailing fields. Read the final numeric parentheses as text. Require one row per identifier per field and period. Reconcile the summary rows and totals, including the shared attendance total. Check that the earlier four years agree between publications. The output includes the separate field denominators and cuts at 1,000, 5,000, 10,000, 20,000 and 50,000.

Use the CSV for identifiers. In the [2025-26 workbook](https://files.digital.nhs.uk/70/666D19/AE2526_ECDS_National_Data_Tables.xlsx), `Clinical` columns A, B, C and E give period, field, identifier and count. For 2025-26 only 28,440 of the 31,628 numeric field-identifier-count rows agreed exactly. Replacing every digit after position 15 in the CSV identifier with zero reproduced all 3,188 differences. All 24,056 numeric rows in the [previous workbook](https://files.digital.nhs.uk/C4/82ACBB/AE2425_ECDS_National_Data_Tables.xlsx) agreed with its [CSV](https://files.digital.nhs.uk/28/50A126/AE_2425_ECDS_open_data_csv.csv) for 2024-25. Never round or repair a key to force a match.

To check the [separately obtained January 2026 GPS file](coverage.md#reproduce-with-a-separately-obtained-package), add `--gps /path/to/SnomedINTL_GPSRelease_PRODUCTION_20260101T120000Z.txt` to the second command. Check both the share of identifiers and the share of coded counts. A small difference in the first can matter a great deal in the second. The lookup tests display availability in a fixed snapshot during the reporting year. Keep [field results](publication.md#disclosure-review) private.

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). [Terms and third-party exceptions](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions). Global Patient Set © 2026 International Health Terminology Standards Development Organisation (SNOMED International), [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/). SNOMED CT® was originally created by the College of American Pathologists. The comparison used the unmodified package. No comparator data are distributed.

**Courtesy of the U.S. National Library of Medicine.** RxNorm Current Prescribable Content, 7 December 2026. These comparisons do not reflect the most current or accurate data available from NLM. No endorsement implied. Retain the [source notices](pilot.md#source-notices), including the RxNorm statement and citation.
