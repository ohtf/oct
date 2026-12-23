<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Does a national selection work at each diagnostic centre?

Ten categories selected using other centres accounted for 92.71% of diagnostic activity across 171 centres in England, yet **two centres recorded less than half of their activity in those ten**. Taking each centre's own previous activity into account raised the overall share to 96.60% and the minimum above 60%. Those local selections needed all 22 categories between them.

This is a test of how well frequency transfers between sites. The 22 categories in NHS England's [Community Diagnostic Centre (CDC) management information](https://www.england.nhs.uk/statistics/statistical-work-areas/diagnostics-waiting-times-and-activity/cdc-management-information/) group many tests, procedures and pathways. They describe CDC programme-funded activity. No patient records, individual test results or OCT descriptions enter this comparison.

## Leave out each centre in turn

1. Take the [2025-26 provider CSV](https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2026/06/CDC-Activity-by-Provider-2025-26_Closedown.csv): 8,767,646 counts, 171 centre codes. The final file dates from 11 June 2026. Score July to October 2026, the four subsequent whole months in the [October return](https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2026/12/CDC-Activity-by-Provider-2026-27_October.csv). Both files use monthly reporting.
2. For each centre in the scored period, remove that centre code's entire earlier year. Rank the categories elsewhere by count, breaking ties by ascending numeric category ID. The five cuts below happened to give the same membership as the national ranking for every centre. Each selection was made independently of the scored counts.
3. Repeat with the centre's earlier counts first. Break ties and fill unused places using the other centres' ranking. The four codes absent from the earlier file use just that ranking. Changes in site codes or names can affect the comparison.
4. For each rule, divide the count in selected categories by the site's total. Report the median and a band for the minimum across centres separately from the overall share, which divides the sum of selected counts by all 3,566,207 reported counts. Each centre has the same number of places. The distinct categories used across all sites can differ.

| Places per centre | Rule | Overall | Median centre | Lowest centre | Centres below 50% | Distinct categories used |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 3 | Elsewhere | 53.36% | 50.47% | Below 10% | 84 | 3 |
| 3 | Local | 66.63% | 69.56% | Below 10% | 13 | 18 |
| 5 | Elsewhere | 77.18% | 79.50% | Below 10% | 23 | 5 |
| 5 | Local | 83.11% | 87.87% | 20-30% | 3 | 20 |
| 10 | Elsewhere | 92.71% | 94.56% | Below 10% | 2 | 10 |
| 10 | Local | 96.60% | 99.64% | 60-70% | 0 | 22 |
| 15 | Elsewhere | 98.28% | 99.57% | 70-80% | 0 | 15 |
| 15 | Local | 99.44% | 100% | 80-90% | 0 | 22 |
| 20 | Elsewhere | 99.88% | 100% | Over 95% | 0 | 20 |
| 20 | Local | 99.99% | 100% | Over 95% | 0 | 22 |

At ten places, 128 centres gained, six lost and 37 had the same share. The local selections captured 138,460 additional counts. Restricting the assessment to the 156 centres with unchanged code and name and activity in all 16 months gave 92.56% and 96.46%. Among the 122 reporting in each scored month and at least 10,000 counts in those four months, the minima were in the 50-60% and 60-70% bands. Both checks keep the entire baseline for ranking. Absence of a row gives no information about services that were unavailable or went unreported.

Excluding each centre's **entire region** from the baseline changed the three-place selection for 45 centres, taking the overall share from 53.36% to 51.61%. The other four cuts were unchanged. No retained centre code changed region. Four centre codes disappeared and four entered, so even leaving out a code cannot guarantee an unfamiliar service. The longer April to October period includes months before the final baseline was available. Across its 6,088,316 counts, ten places accounted for 92.82% using other centres and 96.94% using local history.

For OCT, test local [codelists](codelists.md) alongside a broader namespace. Measure retrieval separately in the [clinical pilot](clinical-pilot.md), including sites with no earlier activity. A local list needs an explicit way to search outside it. The comparison cannot predict how much such a list will help users or determine how many meanings the namespace needs.

## Check the units

Six categories starting with “Other” accounted for 880,980 counts (24.70%) in the four months. The [2025-26 test type workbook](https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2025/06/CDC-Diagnostic-test-types-20250609.xlsx) lists 109 rows under 22 category IDs and the [2026-27 workbook](https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2026/06/CDC-Diagnostic-test-types-2026-27.xlsx) lists 145 under 21. In the latter, ID 16 has no row, though it contributes 859,328 counts (24.10%) in July to October. Use the activity file for the denominator. Agreement on a category name does not establish unchanged composition or the clinical detail needed for a laboratory report.

## Reproduce

```bash
python -m tools.pilot fetch centres
python -m tools.pilot centres
```

The Python 3.13 command checks the [pinned files](../tools/pilot/releases.py), unique centre, category and month combinations, positive counts and consistent category names ignoring case. Results contain no individual centre results or selected lists. As a separate check, sum `Sum of Metric_Value` by month and ID across centres. All 418 cells over 19 months, including the unscored April to June 2026, agreed with the [October national time series](https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2026/12/CDC-Activity-Timeseries_October.xlsx), as did all monthly totals.

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). NHS England, Community Diagnostic Centre management information, provider activity for 2025-26 and 2026-27 to October. [Terms and third-party exceptions](https://www.england.nhs.uk/terms-and-conditions/).
