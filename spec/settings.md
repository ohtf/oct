<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# One selection for four settings

In the latest English comparison, the first **19,316 distinct identifiers** in an earlier ranking accounted for at least 95% of later coded activity in each of 15 groups. The previous comparison needed 27,034. In two older comparisons even the complete earlier set fell short. A single year's result is a poor basis for promising a replacement vocabulary.

This tests exact identifier reuse within existing systems. An OCT concept might express more or less than one of these identifiers. The [candidate pools](pilot.md) have a different mix, and treating descriptions as equivalent on spelling alone would be unsafe. Use these budgets to decide what to test in the [independent clinical study](clinical-pilot.md). They cannot convert a [review rate](review-time.md) into a date for competitive clinical coverage.

The same ranking fell short for [mental health secondary diagnoses](mental-health.md). A separate retrospective test covers five settings and 18 groups. The new presenting complaint field had no history in its first year.

## Allocate 20,000 places

Rank on [GP record additions and five emergency fields in 2023-24](emergency.md#a-fixed-budget-across-settings), [community dispensing items](https://opendata.nhsbsa.net/dataset/prescription-cost-analysis-pca-monthly-data) and [provisional trust stock records](https://opendata.nhsbsa.net/dataset/secondary-care-medicines-data-indicative-price) in October 2024. Score GP and emergency care in 2025-26, dispensing and [finalised stock](https://opendata.nhsbsa.net/dataset/finalised-secondary-care-medicines-data-scmd-with-indicative-price) in October 2025. The GP and emergency baseline publications appeared in 2024. NHSBSA dates the earlier monthly files to 17 and 18 December 2024. All precede 1 April 2025, the start of the earliest scored period. The final October 2024 stock file dates from 19 July 2025, so keep it out of the main ranking.

Compare GP frequency alone with three ways of balancing the earlier counts:

- **13 groups**: [eight GP suffixes](coverage.md#a-different-use-of-20000-places) and five [emergency fields](emergency.md#what-counted).
- **8 groups**: GP as one group, the five emergency fields, community items (PCA) and organisation-product pairs (SCMD).
- **15 groups**: the eight GP suffixes, five emergency fields, PCA and SCMD.

At each step take the group with the lowest fraction of its own earlier counts included so far. Take its most frequent remaining identifier. Break ties by ascending group name, then by identifier as text. Use `GP` or the lower-case suffixes, the published emergency field names, `PCA` and `SCMD`. Charge one place per distinct identifier and credit every group containing it. Never add the denominators. Use the published GP counts with 2.5 for suppressed rows, coded emergency counts, items with a numeric product identifier and all stock pairs for ranking. Include both actual and virtual products as reported, without maps. Count zero and negative stock rows once each. See [product levels](medicines.md).

| Places | Earlier ranking | GP additions | Weakest GP group | Weakest coded emergency field | All items | All stock pairs | Lowest stock share at 1,000+ products |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 15 groups | 38.72% | 34.27% | 25.65% | 65.38% | 37.98% | 20-25% |
| 5,000 | 15 groups | 82.07% | 79.55% | 79.24% | 77.40% | 81.94% | 65-70% |
| 10,000 | 15 groups | 92.25% | 91.40% | 90.63% | 90.90% | 92.01% | 80-85% |
| 20,000 | GP frequency | 99.30% | 94.90% | 80.05% | 71.11% | 19.77% | 10-15% |
| 20,000 | 13 groups | 98.42% | 97.96% | 97.17% | 79.95% | 28.65% | 15-20% |
| 20,000 | 8 groups | 98.40% | 88.83% | 95.70% | 97.67% | 97.81% | 90-95% |
| 20,000 | 15 groups | 97.35% | 96.75% | 95.89% | 96.77% | 96.76% | 90-95% |
| 50,000 | 15 groups | 99.40% | 99.03% | 98.64% | 98.48% | 98.73% | 95-100% |

The 20,000 across 15 groups included 12,894 identifiers seen only in the earlier GP or emergency files, 3,085 only in the earlier medicines files and 4,021 in both. Overall 8,554 identifiers occurred in both sets of earlier files. Just 413 did so in the later files. Treat this change as a reason to recheck recording practice and the scope of each extract. The files do not explain the cause.

The same selection matched 97.08% of coded chief complaints nationally, but [19 of 158 eligible emergency providers](providers.md) fell below 95%. Compare the effect of putting three small fields first and the bounds on matching two fields in one attendance.

That selection matched 6,375,026,905 of 6,548,405,885 estimated GP additions and 16,536,265 of 17,075,799 coded first diagnoses. Those diagnoses represent **62.07% of all unplanned attendances**. It matched 115,658,822 of 119,525,468 items, including 18,022 without a usable identifier in the denominator, and 312,539 of 322,993 stock pairs. Restricting stock to positive quantities gave 96.78%. The last column compares 134 of 193 organisations. The national figure counts all of them. No file measures whether a whole encounter could be recorded.

## How small could the selection be?

For each goal find the shortest prefix of the earlier 15-group order that meets it separately in **every** scored group. These thresholds use coded counts, so PCA uses 119,507,446 items. The goal and the number of places are exploratory choices informed by the scored data. A prefix is a particular selection, with no claim that its size is optimal.

| Share in every group | Earlier ranking on later counts | Minimum possible with hindsight, lower bound | Constructed with hindsight, upper bound |
| ---: | ---: | ---: | ---: |
| 80% | 5,793 | 4,232 | 4,443 |
| 90% | 9,538 | 7,612 | 7,877 |
| 95% | 19,316 | 12,370 | 12,749 |
| 98% | 36,677 | 21,088 | 21,821 |
| 99% | Unreachable | 30,108 | 31,209 |

All 189,698 earlier identifiers together reached 98.824% of coded items. No rearrangement can recover items with identifiers missing from those files. Even using the later counts to choose freely among all 218,626 later identifiers, 20,000 places could not meet 98% in all 15 groups. Both bounds apply only to these counts, group definitions, exact identities and suppression assumptions. Neither is a bound on OCT size.

To reproduce the hindsight calculation:

1. For each group, express counts in half units and round the required count up to a multiple of their greatest common divisor. Sort that group's counts largest first. Record the shortest prefix reaching the requirement and its last count `b`.
2. Divide the group's counts and requirement by `b`. Sum the resulting weights for each identifier across groups. Any feasible selection must have total weight at least the sum of the weighted requirements, since it must meet each one separately. The largest `k` combined weights give the most weight possible in `k` places. The first `k` reaching the sum is a lower bound. Take the larger of this and the largest single-group prefix length. This counts overlaps without assuming all groups are disjoint. Use exact integers with a common denominator.
3. For an upper bound, apply the balancing rule directly to the scored counts. Stop at the first prefix reaching the goal in every group. This gives one feasible selection. The [synthetic tests](../tests/test_settings.py) check both bounds against exhaustive selection on small inputs.

## Earlier periods and revisions

Repeat the same rule at 20,000 places across 15 groups. For a scored year starting in `Y`, use GP and emergency data starting in `Y−2` and medicines in October `Y−1`. Score medicines in October `Y`. The periods overlap between tests. The older tests use retrospective files, including revised GP and emergency series. The portal dates the provisional October 2021 stock file to March 2025. These are checks on sensitivity to year and publication version.

| Scored year | GP additions | Weakest GP group | Weakest coded emergency field | All items | Final stock pairs | Provisional stock pairs | Places for 95% on all 15, final stock |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2022-23 | 96.28% | 69.87% | 96.10% | 96.39% | 62.46% | 96.99% | Unreachable |
| 2023-24 | 96.70% | 90.30% | 96.02% | 49.00% | 62.99% | 63.24% | Unreachable |
| 2024-25 | 96.62% | 87.45% | 96.33% | 97.54% | 96.68% | 96.77% | 27,034 |
| 2025-26 | 97.35% | 96.75% | 95.89% | 96.77% | 96.76% | 96.79% | 19,316 |

The stock columns score the **same frozen selection**. In October 2022, 106,066 provisional pairs had a [partition `00`](coverage.md#exact-identifier-lookup-in-gps) product identifier. The final file created in July 2025 had none. Only 65.18% of final pairs used a product identifier in the provisional file for that same month. If the final October 2022 data had been used retrospectively for the following year's ranking, 1,384 of 20,000 places would change and final stock coverage would rise from 62.99% to 97.14%. In the latest comparison, substituting the final baseline changed 32 places and gave 96.89%.

[NHS England moved core virtual product identifiers to the UK extension in 2023](https://digital.nhs.uk/services/terminology-and-classifications/uk-medicines-terminology-futures/changes-to-digital-terminologies/virtual-medicinal-products-changing-from-snomed-core-code-to-snomed-uk-extension). In PCA, 49,483,183 October 2022 items used partition `00` and none did in October 2023. Only 50.39% of all October 2023 items used a product identifier seen in October 2022 PCA. Checking the BNF presentation field separately gave 98.73%. [BNF codes also change](https://www.nhsbsa.nhs.uk/bnf-code-changes-january-2023). These checks apply no replacement map and cannot say which products or meanings persisted. Pin releases and investigate changes before treating a lost match as a new clinical need.

## What if every assignment is permanent?

The four annual selections of 20,000 used **24,516 distinct identifiers**. The annual selection is a measure of priority. An identifier leaving it remains available for historical use. Count a return separately from a first selection. To check whether an entrant appeared before, search all the earlier ranking files in this experiment, including records below the cut. Select before scoring each round. An earlier scoring period can later become a ranking input under the fixed time gaps above.

| Scored year | Entering | Returning | First selected | Of these, absent from every earlier ranking file | Distinct to date |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2022-23 | 20,000 | 0 | 20,000 | No earlier file | 20,000 |
| 2023-24 | 1,365 | 0 | 1,365 | 104 | 21,365 |
| 2024-25 | 2,440 | 187 | 2,253 | 1,375 | 23,618 |
| 2025-26 | 1,161 | 263 | 898 | 121 | 24,516 |

Of the 1,375 first seen and selected in the third comparison, 1,348 appeared in that ranking's medicines files. In the final comparison, 1,021 of the 4,516 earlier selections outside the annual 20,000 were absent from all four current ranking inputs. Absence from these files cannot establish withdrawal. The comparisons include the product identifier changes and revisions above.

### Spend the same number of places at different times

Compare these ways of covering the latest counts. For staged or incremental selection, retain all previously chosen identifiers, including those absent from the next ranking files. Recalculate each group's share on the latest available ranking inputs, giving every retained identifier credit wherever it occurs. Apply the [same balancing rule](#allocate-20000-places) for the next batch of distinct identifiers. For a fixed control, take the same total number of places from the first ranking alone.

| Selection scored in 2025-26 | Places scored | GP additions | Weakest GP group | Weakest coded A&E field | All items | All stock pairs | Weakest coded group |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed at the start | 20,000 | 94.530% | 84.734% | 91.601% | 42.305% | 60.439% | 42.311% |
| Add 5,000 in each of four rounds | 20,000 | 97.053% | 96.444% | 95.537% | 94.878% | 96.559% | 94.892% |
| Latest annual selection alone | 20,000 | 97.352% | 96.746% | 95.887% | 96.765% | 96.763% | 95.887% |
| Union of all four annual selections | 24,516 | 97.607% | 97.056% | 95.979% | 97.010% | 97.529% | 95.979% |
| Start at 20,000, then add 250 a year | 20,750 | 95.139% | 86.640% | 91.751% | 86.204% | 83.824% | 83.824% |
| Start at 20,000, then add 500 a year | 21,500 | 95.685% | 94.535% | 92.708% | 89.062% | 93.947% | 89.075% |
| Start at 20,000, then add 1,000 a year | 23,000 | 97.243% | 96.401% | 95.827% | 95.043% | 96.798% | 95.057% |
| Fixed at the start | 23,000 | 95.239% | 85.585% | 92.881% | 42.844% | 60.959% | 42.851% |
| Start at 20,000, then add 2,000 a year | 26,000 | 97.985% | 97.361% | 96.718% | 97.311% | 97.484% | 96.718% |

The last column uses coded items. At 1,000 additions a year it reached 95% only in the last comparison. In order, the minima were 62.46%, 49.05%, 86.79% and 95.06%. Staging 5,000 a year left less available early on. Its first round reached 50.76% of stock pairs compared with 62.46% at 20,000. These alternatives differ in when work is done. They give no optimum annual rate, measure of clinical utility or conversion to OCT [review hours](review-time.md#maintenance). Keep the assignment history independent of current use.

## Reproduce

```bash
python -m tools.pilot fetch settings
python -m tools.pilot settings > .private/pilot/results-settings.json
python -m tools.pilot maintenance > .private/pilot/results-maintenance.json
```

Use Python 3.13. The [register](../tools/pilot/releases.py) pins 23 public files (1.71 GB). The [comparison](../tools/pilot/settings.py) reads them locally, checks the earlier emergency counts across releases and emits aggregates only. The NHSBSA portal totals agreed with the downloads for all five PCA item totals and all ten SCMD counts of pairs, organisations, distinct products, negative rows and zero rows. `holdouts` uses the scored start year. Keep all identifiers, source descriptions, selections and maps out of authoring.

With `--gps /path/to/SnomedINTL_GPSRelease_PRODUCTION_20260101T120000Z.txt` the second command also checks the [separately obtained January 2026 Global Patient Set](coverage.md#reproduce-with-a-separately-obtained-package) against the latest scored files. Even including inactive entries, exact lookup fell short of 1% of identifiers in each October 2025 product file. This tests a different edition and month. It cannot establish whether another identifier could express a related meaning.

The [maintenance comparison](../tools/pilot/maintenance.py) reuses the same files. `static` uses the first 20,000, `annual` uses that year's 20,000, `retained` scores their union to date and `staged` adds 5,000 each round. For `add_N` compare `initial_N` at the same cumulative size. The first round starts with empty history. See [synthetic cases](../tests/test_maintenance.py).

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). [Terms and exceptions](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions).

Global Patient Set © 2026 International Health Terminology Standards Development Organisation (SNOMED International), [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/). SNOMED CT® was originally created by the College of American Pathologists. The comparison used the unmodified package. No comparator data are distributed.

### Medicines sources

NHS Business Services Authority. NHS Business Services Authority Open Data, England. Each October from 2021 to 2025, accessed 23 December 2026:

- [Prescription Cost Analysis (PCA) Monthly Administrative Data](https://opendata.nhsbsa.net/dataset/prescription-cost-analysis-pca-monthly-data). NHSBSA Copyright 2021-2026.
- [Provisional Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/secondary-care-medicines-data-indicative-price).
- [Finalised Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/finalised-secondary-care-medicines-data-scmd-with-indicative-price).

[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Third-party rights remain with their owners. This AI-assisted analysis uses NHSBSA data and has not been reviewed or approved by NHSBSA. See the [notification request](publication.md#nhsbsa).
