<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# One selection for four settings

In the latest English comparison, the first **19,318 distinct identifiers** in an earlier ranking accounted for at least 95% of later coded activity in each of 15 groups. The previous comparison needed 27,034. In two older comparisons even the complete earlier set fell short. A single year's result is a poor basis for promising a replacement vocabulary.

This tests exact identifier reuse within existing systems. An OCT concept might express more or less than one of these identifiers. The [candidate pools](pilot.md) have a different mix, and treating descriptions as equivalent on spelling alone would be unsafe. Use these budgets to decide what to test in the [independent clinical study](clinical-pilot.md). They cannot convert a [review rate](review-time.md) into a date for competitive clinical coverage.

## Allocate 20,000 places

Rank on [GP record additions and five emergency fields in 2023-24](emergency.md#a-fixed-budget-across-settings), [community dispensing items](https://opendata.nhsbsa.net/dataset/prescription-cost-analysis-pca-monthly-data) and [provisional trust stock records](https://opendata.nhsbsa.net/dataset/secondary-care-medicines-data-indicative-price) in October 2024. Score GP and emergency care in 2025-26, dispensing and [finalised stock](https://opendata.nhsbsa.net/dataset/finalised-secondary-care-medicines-data-scmd-with-indicative-price) in October 2025. The GP and emergency baseline publications appeared in 2024. NHSBSA dates the earlier monthly files to 17 and 18 December 2024. All precede 1 April 2025, the start of the earliest scored period. The final October 2024 stock file dates from 19 July 2025, so keep it out of the main ranking.

Compare GP frequency alone with three ways of balancing the earlier counts:

- **13 groups**: [eight GP suffixes](coverage.md#a-different-use-of-20000-places) and five [emergency fields](emergency.md#what-counted).
- **8 groups**: GP as one group, the five emergency fields, community items (PCA) and organisation-product pairs (SCMD).
- **15 groups**: the eight GP suffixes, five emergency fields, PCA and SCMD.

At each step take the group with the lowest fraction of its own earlier counts included so far. Take its most frequent remaining identifier. Break ties by ascending group name, then by identifier as text. Use `GP` or the lower-case suffixes, the published emergency field names, `PCA` and `SCMD`. Charge one place per distinct identifier and credit every group containing it. Never add the denominators. Use the published GP counts with 2.5 for suppressed rows, coded emergency counts, items with a numeric product identifier and all stock pairs for ranking. Include both actual and virtual products as reported, without maps. Count zero and negative stock rows once each. See [product levels](medicines.md).

| Places | Earlier ranking | GP additions | Weakest GP group | Weakest coded emergency field | All items | All stock pairs | Lowest stock share at 1,000+ products |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 15 groups | 38.72% | 34.27% | 25.65% | 65.38% | 37.98% | 24.16% |
| 5,000 | 15 groups | 82.07% | 79.08% | 79.24% | 77.40% | 81.93% | 68.44% |
| 10,000 | 15 groups | 92.26% | 91.37% | 90.63% | 90.90% | 92.01% | 83.54% |
| 20,000 | GP frequency | 99.30% | 94.90% | 80.05% | 71.11% | 19.77% | 12.05% |
| 20,000 | 13 groups | 98.42% | 97.96% | 97.17% | 79.95% | 28.65% | 17.69% |
| 20,000 | 8 groups | 98.40% | 88.83% | 95.70% | 97.67% | 97.81% | 94.94% |
| 20,000 | 15 groups | 97.35% | 96.75% | 95.89% | 96.77% | 96.76% | 92.74% |
| 50,000 | 15 groups | 99.40% | 99.02% | 98.64% | 98.48% | 98.73% | 97.13% |

The 20,000 across 15 groups included 12,894 identifiers seen only in the earlier GP or emergency files, 3,085 only in the earlier medicines files and 4,021 in both. Overall 8,554 identifiers occurred in both sets of earlier files. Just 413 did so in the later files. Treat this change as a reason to recheck recording practice and the scope of each extract. The files do not explain the cause.

The same selection matched 97.08% of coded chief complaints nationally, but [19 of 158 eligible emergency providers](providers.md) fell below 95%. Compare the effect of putting three small fields first and the bounds on matching two fields in one attendance.

That selection matched 6,375,137,005 of 6,548,405,885 estimated GP additions and 16,536,265 of 17,075,799 coded first diagnoses. Those diagnoses represent **62.07% of all unplanned attendances**. It matched 115,658,822 of 119,525,468 items, including 18,022 without a usable identifier in the denominator, and 312,539 of 322,993 stock pairs. Restricting stock to positive quantities gave 96.78%. The last column compares 134 of 193 organisations. The national figure counts all of them. No file measures whether a whole encounter could be recorded.

## How small could the selection be?

For each goal find the shortest prefix of the earlier 15-group order that meets it separately in **every** scored group. These thresholds use coded counts, so PCA uses 119,507,446 items. The goal and the number of places are exploratory choices informed by the scored data. A prefix is a particular selection, with no claim that its size is optimal.

| Share in every group | Earlier ranking on later counts | Minimum possible with hindsight, lower bound | Constructed with hindsight, upper bound |
| ---: | ---: | ---: | ---: |
| 80% | 5,792 | 4,232 | 4,444 |
| 90% | 9,539 | 7,612 | 7,876 |
| 95% | 19,318 | 12,366 | 12,744 |
| 98% | 36,675 | 21,083 | 21,815 |
| 99% | Unreachable | 30,098 | 31,199 |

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
| 2023-24 | 96.70% | 90.31% | 96.02% | 49.00% | 62.99% | 63.24% | Unreachable |
| 2024-25 | 96.62% | 87.45% | 96.33% | 97.54% | 96.68% | 96.77% | 27,034 |
| 2025-26 | 97.35% | 96.75% | 95.89% | 96.77% | 96.76% | 96.79% | 19,318 |

The stock columns score the **same frozen selection**. In October 2022, 106,066 provisional pairs had a [partition `00`](coverage.md#exact-identifier-lookup-in-gps) product identifier. The final file created in July 2025 had none. Only 65.18% of final pairs used a product identifier in the provisional file for that same month. If the final October 2022 data had been used retrospectively for the following year's ranking, 1,384 of 20,000 places would change and final stock coverage would rise from 62.99% to 97.14%. In the latest comparison, substituting the final baseline changed 31 places and gave 96.89%.

[NHS England moved core virtual product identifiers to the UK extension in 2023](https://digital.nhs.uk/services/terminology-and-classifications/uk-medicines-terminology-futures/changes-to-digital-terminologies/virtual-medicinal-products-changing-from-snomed-core-code-to-snomed-uk-extension). In PCA, 49,483,183 October 2022 items used partition `00` and none did in October 2023. Only 50.39% of all October 2023 items used a product identifier seen in October 2022 PCA. Checking the BNF presentation field separately gave 98.73%. [BNF codes also change](https://www.nhsbsa.nhs.uk/bnf-code-changes-january-2023). These checks apply no replacement map and cannot say which products or meanings persisted. Pin releases and investigate changes before treating a lost match as a new clinical need.

## Reproduce

```bash
python -m tools.pilot fetch settings
python -m tools.pilot settings > .private/pilot/results-settings.json
```

Use Python 3.13. The [register](../tools/pilot/releases.py) pins 23 public files (1.71 GB). The [comparison](../tools/pilot/settings.py) reads them locally, checks the earlier emergency counts across releases and emits aggregates only. The NHSBSA portal totals agreed with the downloads for all five PCA item totals and all ten SCMD counts of pairs, organisations, distinct products, negative rows and zero rows. `holdouts` uses the scored start year. Keep all identifiers, source descriptions, selections and maps out of authoring.

With `--gps /path/to/SnomedINTL_GPSRelease_PRODUCTION_20260101T120000Z.txt` the second command also checks the [separately obtained January 2026 Global Patient Set](coverage.md#reproduce-with-a-separately-obtained-package) against the latest scored files. Including inactive entries, it contained **none of the 33,655 October 2025 PCA product identifiers or 8,405 final SCMD product identifiers**. This tests exact lookup in a different edition and month. It cannot establish whether another identifier could express a related meaning.

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). [Terms and exceptions](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions). NHS Business Services Authority Open Data, England, PCA and provisional and finalised SCMD, October 2021 to October 2025, accessed 23 December 2026. NHSBSA Copyright 2021-2026 (PCA). Third-party rights remain with their owners. This AI-assisted analysis uses NHSBSA data and has not been reviewed or approved by NHSBSA. Contact NHSBSA Data Services before publishing as requested by the publisher.

Global Patient Set © 2026 International Health Terminology Standards Development Organisation (SNOMED International), [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/). SNOMED CT® was originally created by the College of American Pathologists. The comparison used the unmodified package. No comparator data are distributed.
