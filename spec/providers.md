<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# National and local A&E coverage

The [15-group ranking](settings.md) needed **19,000 to 20,000 places** for 95% of coded activity in every national group in the latest comparison. Even **50,000 places** in the same order fell short of 95% of coded chief complaints at some eligible A&E providers. That one field has just 200 reported identifiers across England. A late place in a national ranking can matter a great deal locally.

These are exact identifier matches in existing records. The ranks depend on the order, the data and the choice of providers. They cannot tell us how many OCT concepts to commission. Test local variation, unfamiliar providers and changing field definitions in the [clinical pilot](clinical-pilot.md). Keep comparator lists out of clinical authoring.

## Which providers fall below 95%?

Use GP and emergency data for 2023-24, community dispensing and provisional trust stock data for October 2024. Score 2025-26 with October 2025 medicines and finalised stock. Keep the [same periods, units and ranking rules](settings.md#allocate-20000-places). Compare three selections of 20,000 places:

1. **GP frequency** alone.
2. **Balanced** across eight GP groups, five emergency fields and two medicines measures.
3. **Three fields first**: take all 277 distinct identifiers in the earlier chief complaint, investigation and treatment fields. Fill the remaining places from the balanced order, skipping those already included. This changed 94 places. The idea came from seeing local variation in the scored data. Treat it as exploratory.

Include each known provider code with at least 10,000 coded counts in the field even at the lower ends of the published intervals. The same providers count for every selection within a field and year. Each cell counts providers **below** 95%, with a range where rounding or suppression leaves uncertainty.

| 2025-26 field | Eligible providers | GP frequency | Balanced | Three fields first |
| --- | ---: | ---: | ---: | ---: |
| Chief complaint | 158 | 18 | 19 | 9 to 12 |
| First diagnosis | 154 | 75 to 130 | 17 to 42 | 17 to 42 |
| Secondary diagnosis | 48 | 40 to 48 | 10 to 40 | 10 to 40 |
| Investigation | 146 | 124 | 11 | 0 |
| Treatment | 152 | 114 | 2 | 0 |

The balanced selection matched about 98% of coded investigations nationally, but 11 providers fell below 95%. Taking the three fields first brought every eligible provider above 95% for investigations. Complaints still fell short at several providers. The earlier and later complaint fields had 148 and 200 distinct identifiers respectively. A service can depend on identifiers that were absent or less frequent in the earlier field. The tables do not explain why. Keep local extremes private. Even a [five-point band](publication.md#check-a-change-of-selection) can single out a site.

Nationally, putting the three fields first added over a million investigation matches and over half a million treatment matches. The change cost less than 0.1 percentage point each for GP additions, secondary diagnosis counts, dispensing items and stock pairs. Each measure has its own [denominator](settings.md). The 15 national groups still needed 19,000 to 20,000 places for 95%. Keep exact changes private, including when comparing this rule with the [field specification](etos.md).

### How much of the earlier order would each field need?

For each provider find the first rank where its upper share reaches 95% and separately the first where its lower share reaches 95%. Take the maximum of each across eligible providers in the field. Keep those ranks private. Even a band of several thousand places can contain a single identifier from the field. Compare two fixed budgets instead:

| 2025-26 field, balanced order | 20,000 places | 50,000 places |
| --- | --- | --- |
| Chief complaint | Falls short | Falls short |
| First diagnosis | Falls short | Falls short |
| Secondary diagnosis | Falls short | Uncertain |
| Investigation | Falls short | Reaches 95% |
| Treatment | Falls short | Reaches 95% |

“Falls short” means at least one eligible provider's upper limit is below 95%. “Reaches 95%” means every lower limit reaches that level. Otherwise the result is uncertain. Even the entire order could not demonstrate the threshold for either diagnosis field in 2025-26.

In each of the three earlier years, 50,000 places sufficed for complaints. At 20,000 places, in each of the four scored years, taking the three fields first brought every eligible provider to at least 95% for investigations and treatment. It did not consistently achieve that for complaints. The earlier three fields used 267, 272, 269 and 277 distinct identifiers respectively. Provider codes and eligible populations can change. These are repeated national comparisons with later years, without holding out whole providers from the baseline.

## What transfers from other providers?

Without the scored provider's earlier A&E data, identifiers seen elsewhere two years earlier covered at least 95% of coded investigations and treatments at **every eligible provider** in both tests. For chief complaints, 1 to 2 providers fell short in 2024-25 and 101 in 2025-26.

For each field in isolation, leave one provider code out of the earlier year. Take every identifier recorded in that field by any other known provider, including suppressed counts. Keep shared identifiers. Score that selection at the omitted provider two years later. Repeat with the same priority identifiers and fill to 20,000 distinct places by earlier national GP frequency. No provider-level exclusion is possible in the GP totals. The table counts providers below 95%, using the eligibility and bounds above.

| Field | 2024-25 eligible | Elsewhere in 2022-23 | Then fill from GP | 2025-26 eligible | Elsewhere in 2023-24 | Then fill from GP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Chief complaint | 149 | 1 to 2 | 0 | 158 | 101 | 4 |
| First diagnosis | 152 | 20 to 22 | 5 to 19 | 154 | 4 to 23 | 2 to 23 |
| Secondary diagnosis | 54 | 10 | 5 to 10 | 48 | 1 to 17 | 1 to 17 |
| Investigation | 141 | 0 | 0 | 146 | 0 | 0 |
| Treatment | 144 | 0 | 0 | 152 | 0 | 0 |

Each test has its own selection. The five rows do not share one budget. For 2025-26 the earlier complaint selection contained the same 148 identifiers whichever provider was left out. Nationally they matched about 87% of coded complaints. Putting those 148 first changed 34 places from GP frequency and reached about 99% nationally. There were 66 complaint identifiers absent two years earlier and 14 earlier ones absent later. The coded share fell from 81.09% in 2024-25 to 71.08% in 2025-26 as invalid counts rose from 340,100 to 2,795,003. The tables cannot explain these changes.

In another test the [field specification](etos.md) improved the fit to local recording compared with earlier use alone. This test uses no diagnosis specification. Keep the small fields' results private when comparing with the standard.

Compare a provider's own earlier field with other providers' earlier records only where that provider code had a coded value in both years. For first diagnoses in 2025-26 the same 146 providers had 43 to 61 shortfalls using their own history alone and 4 to 23 using the other providers. For complaints the figures were 97 and 96 of 150. A provider code does not guarantee the same site or service mix. Across all fields, 15 of 185 known codes in 2025-26 were absent in 2023-24. The [November 2023 expansion of permitted diagnoses](https://digital.nhs.uk/data-and-information/data-collections-and-data-sets/data-sets/emergency-care-data-set-ecds/ecds-guidance) falls inside the baseline year. It concerned diagnoses, a separate field from complaints.

Run just this [comparison](../tools/pilot/transfer.py) with the eight files (272 MB) below. They are a subset of the main provider downloads. The [tests](../tests/test_transfer.py) include missing histories, shared identifiers, different fields and suppressed counts.

```bash
python -m tools.pilot fetch provider-transfer
python -m tools.pilot provider-transfer > .private/pilot/results-transfer.json
```

Use the provider CSVs only. Comparing the distinct numeric identifiers in column C of sheets 7 to 11 of the [2020-21](https://files.digital.nhs.uk/19/784CD0/AE2021%20Provider%20Level%20Tables.xlsx) and [2021-22](https://files.digital.nhs.uk/20/3F977C/AE2122%20Provider%20Level%20Tables.xlsx) provider workbooks against the national CSV by field found 5 and 13 missing field-identifier pairs respectively. In every case an extra identifier matched the missing one up to digit 15 with zeroes thereafter. The second workbook had one more unexplained secondary diagnosis identifier. Do not repair identifiers to extend the comparison.

## Would one selection match both fields on the same attendance?

Consider chief complaint and first diagnosis only. Each field accounts for the same 26,639,584 unplanned attendances in the [national tables](emergency.md#what-counted), including invalid and unsubmitted entries. Assume one slot per field on each attendance and consistent allocation to the reporting provider. Other fields can repeat. We have no linked records and make no independence assumption.

For the balanced 20,000, the national counts alone bound the number matching both fields between 8.2 million and 16.6 million attendances. For the lower bound add the two matched counts and subtract the number of attendances. For the upper bound take the smaller matched count. Provider counts narrow this range to **10.1 million to 15.2 million**, again rounded outwards. Even taking every identifier, the share of attendances with both fields coded lies between 41% and 59%.

| Selection | Both matched, all attendances | Both matched, among those with both coded |
| --- | ---: | ---: |
| 5,000 balanced | 19% to 48% | 39% to 93% |
| 10,000 balanced | 32% to 54% | 74% to 98% |
| 20,000 by GP frequency | 35% to 56% | 84% to 99% |
| 20,000 balanced | 38% to 57% | 90% to 100% |
| 20,000 with three fields first | 39% to 58% | 92% to 100% |
| 50,000 balanced | 40% to 59% | 97% to 100% |

The bounds are conservative, rounded outwards to whole percentage points. An upper end of 100% need not mean that a complete match is possible. The bounds do not measure a whole attendance, establish whether any missing information was clinically necessary or prove a difference where ranges overlap. Even among attendances with both fields coded, the available data cannot establish a 95% match for the balanced 20,000.

## Method and reproduction

```bash
python -m tools.pilot fetch providers
python -m tools.pilot providers > .private/pilot/results-providers.json
```

The [Python 3.13 command](../tools/pilot/providers.py) checks [27 pinned downloads](../tools/pilot/releases.py) totalling 1.90 GB, including the provider CSVs for [2022-23, corrected v3](https://digital.nhs.uk/data-and-information/publications/statistical/hospital-accident--emergency-activity/2022-23), [2023-24](https://digital.nhs.uk/data-and-information/publications/statistical/hospital-accident--emergency-activity/2023-24), [2024-25](https://digital.nhs.uk/data-and-information/publications/statistical/hospital-accident--emergency-activity/2024-25) and [2025-26](https://digital.nhs.uk/data-and-information/publications/statistical/hospital-accident--emergency-activity/2025-26). The output contains aggregate counts and bounds only. `provider_thresholds` also reports 90%. In the alternative order the initial three fields sort by identifier as text. No later counts enter the order.

1. Read only the five provider field breakdowns. Use organisation code within each year. In 2022-23 exclude `ENG` and allow the missing final parenthesis on four fields. Use `GEOGRAPHY_LEVEL=Provider` thereafter. Discard descriptions. Keep `Unknown` in the national intersection calculation only. Use the clinical fields themselves for totals. The separate provider `Total` rows have different coverage.
2. Apply [NHS England's suppression rules](https://digital.nhs.uk/data-and-information/publications/statistical/hospital-accident--emergency-activity/supporting-information): `*` spans 1 to 7. Positive numbers rounded to five span the displayed value minus two to plus two. Add lower and upper counts separately. Check every identifier, invalid and unsubmitted count against the national figure and reconcile the two attendance ranges within each provider. Never infer an individual hidden value.
3. For each field, split coded counts into matched `H` and missed `M`. The provider share lies between `H.low / (H.low + M.high)` and `H.high / (H.high + M.low)`. Compare without rounding. Count how many upper shares fall below 95% and how many lower shares do. The eligible sets differ by field. Never add those counts.
4. For two fields, define events `A` and `B` as a match in the respective field. Include invalid and unsubmitted counts in the complements. Within each provider at least `max(0, A.low − complement(B).high, B.low − complement(A).high)` must be in both. Apply this rule also to each of the other three cells by complementing one or both events. Sum each cell minimum over providers. For national matched margins `a`, `b`, total `T` and unknown intersection `j`, the cells are `j`, `a − j`, `b − j`, `T − a − b + j`. Require each to meet its minimum. Cap `j` at the sum of the smaller of the two upper matched counts at each provider.
5. Repeat for both coded, giving range `C`. Among those attendances the number missing at least one match is at most the sum of the two national missed coded counts. Its lower bound sums, over providers, the larger of zero and either field's lower missed count minus the other field's upper uncoded count. Divide the larger bound by `C.low` and the smaller by `C.high`, subtract from one and intersect with `j.low / C.high` to `j.high / C.low`. Omit if `C.low` is zero. [Synthetic tests](../tests/test_providers.py) check the bounds against known combinations.

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). [Terms and exceptions](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions).

NHS Business Services Authority. NHS Business Services Authority Open Data, England, [October comparisons](settings.md#medicines-sources), accessed 23 December 2026. [Prescription Cost Analysis (PCA) Monthly Administrative Data](https://opendata.nhsbsa.net/dataset/prescription-cost-analysis-pca-monthly-data), NHSBSA Copyright 2021-2026. [Provisional Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/secondary-care-medicines-data-indicative-price) and [Finalised Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/finalised-secondary-care-medicines-data-scmd-with-indicative-price). Third-party rights remain with their owners. This AI-assisted analysis uses NHSBSA data and has not been reviewed or approved by NHSBSA. See the [notification request](publication.md#nhsbsa).
