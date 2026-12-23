<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Community care activity

In September 2026, providers submitted about 2.53 million community care activity records with a coded observation marked valid. **At least 769,012 of those records lacked a valid value, unit or both.** Some observations need no unit. These statistics describe submitted fields. They cannot tell us what was clinically required, what the clinician saw or whether any particular terminology could express the observation.

The [Community Services Data Set](https://www.datadictionary.nhs.uk/data_sets/clinical_data_sets/community_services_data_set.html) separates a care contact from the individual activities within it. Use the `CYP202` activity table. In the [clinical pilot](clinical-pilot.md), have authors specify which parts of a task require structured values and units, which require a concept and when a field does not apply. Score the whole intended meaning. Preserve case in units and [check ambiguous descriptions](alternatives.md#repeated-and-shared-descriptions).

## What the published files can measure

Use the September data quality CSV and core data ZIP from each [NHS England publication](https://digital.nhs.uk/data-and-information/publications/statistical/community-services-statistics-for-children-young-people-and-adults). Exclude the following month's provisional file. These are repeated snapshots of submitters. Changes in participation, providers, services and software limit comparisons over time. NHS England [explains the coverage and disclosure controls](https://digital.nhs.uk/data-and-information/publications/statistical/community-services-statistics-for-children-young-people-and-adults/september-2026/data-quality-statement).

| September | Providers submitting any data | Providers reporting activities | All submitters' published activities | Valid coded procedure | Valid coded finding | Valid coded observation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [2023](https://digital.nhs.uk/data-and-information/publications/statistical/community-services-statistics-for-children-young-people-and-adults/september-2023/datasets) | 209 | 174 | 10,011,790 | 29.25% to 29.26% | 28.91% to 28.92% | 16.47% to 16.48% |
| [2024](https://digital.nhs.uk/data-and-information/publications/statistical/community-services-statistics-for-children-young-people-and-adults/september-2024/datasets) | 221 | 185 | 10,897,135 | 29.72% to 29.74% | 28.50% to 28.51% | 15.73% to 15.74% |
| [2025](https://digital.nhs.uk/data-and-information/publications/statistical/community-services-statistics-for-children-young-people-and-adults/september-2025/datasets) | 209 | 178 | 11,721,455 | 31.16% to 31.17% | 29.61% to 29.62% | 15.27% to 15.28% |
| [2026](https://digital.nhs.uk/data-and-information/publications/statistical/community-services-statistics-for-children-young-people-and-adults/september-2026/datasets) | 203 | 179 | 14,034,165 | 34.47% to 34.48% | 27.20% to 27.21% | 18.02% to 18.03% |

In 2026, 105 providers each reported at least 10,000 activities even at the lower end of the compatible counts. Of those, 39 reported zero valid coded procedures, 44 zero valid coded findings and 44 zero valid coded observations. Those groups can overlap. A zero in a submission need not mean the activity was absent from local care.

The [procedure](https://www.datadictionary.nhs.uk/data_elements/procedure_scheme_in_use__community_care_.html), [finding](https://www.datadictionary.nhs.uk/data_elements/finding_scheme_in_use__community_care_.html) and [observation](https://www.datadictionary.nhs.uk/data_elements/observation_scheme_in_use__community_care_.html) fields each have a separate scheme field. Several schemes are possible. The quality file gives counts of valid entries in each field, without saying which scheme was used. The core file gives counts by activity type. Neither of these files supplies frequencies by concept identifier for the [shared budget](settings.md).

## How often can fields coincide?

| September | At least one of the three coded fields valid | At least two valid | Coded observation, value and unit all valid | Coded observation valid but value or unit missing |
| --- | ---: | ---: | ---: | ---: |
| 2023 | 4,141,228 to 6,563,572 | 575,443 to 3,070,703 | 145,133 to 1,297,030 | 352,404 to 1,504,387 |
| 2024 | 4,709,864 to 7,212,365 | 493,106 to 3,079,061 | 122,012 to 1,256,852 | 457,538 to 1,592,503 |
| 2025 | 5,356,124 to 7,906,019 | 595,897 to 3,305,505 | 106,462 to 1,363,442 | 426,846 to 1,683,926 |
| 2026 | 6,074,298 to 9,481,382 | 1,179,606 to 4,675,855 | 67,500 to 1,760,196 | 769,012 to 2,461,795 |

The provider counts for 2026 sum to 4,838,330 valid procedures, 3,817,840 findings and 2,529,225 observations. Adding them gives 11,185,395 fields, more than the maximum 9,481,382 activities with at least one. Overlap is unavoidable under the common activity denominator. Between 43.28% and 67.56% of activity records had at least one such field.

The displayed counts of valid values and units sum separately to 2,289,080 and 1,939,460. Between 0.48% and 12.55% of activities had a valid coded observation, value and unit together. Requiring a valid observation scheme as well lowers the minimum to 29,449 activities. The minimum of 769,012 without one or both accompanying fields is at least 30.40% of the maximum 2,529,350 valid coded observations. A field marked valid need not be appropriate for the associated observation. No linked records were used.

## Method and reproduction

```bash
python -m tools.pilot fetch community
python -m tools.pilot community > .private/pilot/results-community.json
```

The [reader](../tools/pilot/community.py) checks eight [pinned files](../tools/pilot/releases.py), reporting dates, headers, submission indicators and the eight field definitions (`C202040` through `C202110` in steps of ten). The `Data Quality Measures` sheet in the linked metadata workbooks defines `Default` as a subset of `Valid`. `Default` and `Invalid` are both zero in all selected rows. The reader stops if this changes. Treat the submission indicators as flags. For field counts, keep zero as zero, allow 1 to 7 for a displayed five, and ±2 for larger multiples of five.

1. Check that the eight published denominators agree within each provider and equal its `TotalCareActivities` count in the core CSV. For each possible unrounded provider denominator `n`, intersect the possible valid count for each field with `n` minus its possible missing count. Discard `n` if any intersection is empty.
2. For any group of `k` fields, the intersection count is at least the sum of the lower counts minus `(k − 1) × n`, floored at zero. It is at most the smallest upper count. The union contains at least the largest lower count and at most the summed upper counts capped at `n`.
3. For three coded fields with exact sizes `a ≤ b ≤ c` and sum `s`, at least `max(0, b + c − n, ceil((s − n) / 2))` records have multiple fields. Two fields alone may force overlap, and each record can absorb at most two extra fields. At most `min(n, floor(s / 2), a + b)` records can have multiple fields. Evaluate the minimum at the three lower counts and the maximum at the three upper counts. For observations `o` missing a value `v` or unit `u`, the minimum is `max(0, o − min(v, u))` with low `o` and high `v, u`. The maximum is `min(o, 2n − v − u)` with high `o` and low `v, u`.
4. Combine providers one at a time. For each possible activity subtotal keep the smallest and largest running count for each measure separately. Retain only final totals consistent with the rounded all-submitter count. Compute percentages at each compatible total before taking extremes. Round displayed ranges outwards. Different extremes can require different allocations.

Step 4 assumes the quality file's submitted records and the core file's distinct activity identifiers count the same population. The published provider totals agree at all 716 provider-months with activities. Rounding explains why they need not sum to the published overall total. Dropping the overall constraint (`quality_only` in the output) changes just one count bound: the 2025 upper limit for at least one coded field increases by one. These ranges allow for rounding and unknown overlap only. They give no estimate of missing care, SNOMED CT use or OCT performance.

[Synthetic tests](../tests/test_community.py) check every pattern of four fields on three records and compare the subtotal calculation with exhaustive combinations. Independent integer optimisation over anonymous field combinations reproduced all 16 measures in each of the four months.

Community Analysis Team, NHS England. [Copyright and licensing](https://digital.nhs.uk/data-and-information/publications/statistical/community-services-statistics-for-children-young-people-and-adults/september-2026/author-copyright-licensing). Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Information standards and third-party content have [separate terms](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions).
