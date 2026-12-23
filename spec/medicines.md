<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Can community dispensing predict the products recorded by trusts?

The most frequent 5,000 product identifiers in English community dispensing in June 2026 accounted for **98.86% of October items** and **40.52% of October trust stock records**. Giving both settings a say in those 5,000 places yielded 94.94% and 94.68% respectively. Even the complete June community set missed more than half the October stock records.

Test medicines separately in each setting. An exact identifier lookup says nothing about prescribing safety, availability, substitution, the distinctions a clinician needs or which descriptions OCT can adopt. A stock record here is one organisation reporting one virtual product in a month. There is no common unit of clinical activity across the two files.

The [four-setting comparison](settings.md) shares places with general practice and emergency care. The [earlier years](settings.md#earlier-periods-and-revisions) show how a change to product identifiers or a retrospective revision can alter apparent coverage.

## One selection, two measures

Use the [NHS Business Services Authority (NHSBSA) Prescription Cost Analysis monthly data](https://opendata.nhsbsa.net/dataset/prescription-cost-analysis-pca-monthly-data) (PCA) for items dispensed in the community in England and submitted for reimbursement. This includes appliances and dressings. Use [provisional Secondary Care Medicines Data](https://opendata.nhsbsa.net/dataset/secondary-care-medicines-data-indicative-price) (SCMD), published for NHS England, for pharmacy stock control across trusts, including community and mental health services. Hospital prescriptions dispensed in the community are outside SCMD. These are management information releases.

| Measure | June 2026 | October 2026 |
| --- | ---: | ---: |
| All PCA items | 110,615,727 | 120,111,024 |
| Items with a numeric product identifier | 110,592,943 | 120,088,002 |
| Distinct PCA product identifiers | 34,545 | 34,555 |
| SCMD organisation codes | 193 | 193 |
| SCMD virtual products | 8,366 | 8,336 |
| Organisation-product pairs | 316,808 | 320,992 |
| Of those, pairs with negative quantities | 2,381 | 2,280 |
| Product identifiers in both settings that month | 1,923 | 1,945 |

1. Keep each product identifier as text. Count `ITEMS` by the reported PCA `SNOMED_CODE` at both actual medicinal product (AMP) and virtual medicinal product (VMP) levels. Leave blanks and entries marked `-1` out of ranking and in the all-items denominator. Count each distinct `ODS_CODE` and `VMP_SNOMED_CODE` pair in SCMD once regardless of quantity or direction. Reject repeated pairs and inconsistent quantity signs. Do not add quantities with different units or use indicative cost as a measure of use.
2. Rank the June identifiers by items, by number of reporting organisations, or by [balancing](emergency.md#a-fixed-budget-across-settings) the two shares. For the latter, give the next place to the setting with the smaller selected share of its own June counts. Use numeric-identifier items for the PCA ranking denominator. On ties prefer community, then ascending identifier as text. A shared identifier takes one place. Stop when the budget or the earlier set runs out.
3. Freeze each selection and check exact membership in October. The percentages below divide by **all** October items and **all** October pairs. The final column gives the median within-organisation share in five-point bands among the 133 organisations reporting at least 1,000 products in October. Keep [local extremes](publication.md#check-a-change-of-selection) private. Some of the smaller organisations reported only one product. All 193 contribute to the national percentages. There are 191 organisation codes in common between months.

| Places | June rule | October items | October pairs | Median share at 1,000+ products |
| ---: | --- | ---: | ---: | ---: |
| 1,000 | Community | 84.03% | 24.64% | 20-25% |
| 1,000 | Balanced | 66.53% | 43.99% | 40-45% |
| 5,000 | Community | 98.86% | 40.52% | 35-40% |
| 5,000 | Stock | 72.98% | 96.71% | 95-100% |
| 5,000 | Balanced | 94.94% | 94.68% | 95-100% |
| 10,000 | Community | 99.46% | 43.56% | 40-45% |
| 10,000 | Balanced | 99.14% | 98.94% | 95-100% |
| 20,000 | Community | 99.61% | 45.59% | 40-45% |
| 20,000 | Balanced | 99.82% | 99.61% | 95-100% |
| 34,545 | All community | 99.64% | 46.41% | 40-45% |
| 40,988 | Union | 99.90% | 99.69% | 95-100% |

At 20,000 places the balanced selection matched 246,659 more items and 173,405 more pairs than the community selection. It included 6,191 identifiers absent from June PCA. The improvement on both measures in this one comparison may depend on changes between months. Neither ranking uses later counts. Restricting October scoring to the 318,712 positive pairs gave 40.53% for the community top 5,000 and 94.70% for the balanced 5,000. A negative quantity cannot be interpreted as a new issue.

## What if the product levels were closer?

The [monthly BNF SNOMED mapping](https://opendata.nhsbsa.net/dataset/bnf-snomed-mapping) distinguishes actual and virtual products and their packs. Never collapse an actual product into a virtual one in the primary comparison. Repeat the rankings and scoring separately with two exploratory PCA views:

- `virtual` keeps the reported identifier only if that month's mapping says VMP. June had 2,181 such identifiers. Together they matched 99.64% of October VMP items, 73.16% of **all** October items and 46.41% of October stock pairs.
- `with_generic` keeps those VMPs and counts an AMP towards a VMP only when its BNF code agrees with the mapping, its original presentation has one reported generic-equivalent key and that key has exactly one VMP. The 5,697 resulting June identifiers matched 95.80% of all October items and 71.87% of October stock pairs. This is an administrative link. The [separate presentation-level analysis](pilot.md#medicines-separate-the-ingredient-from-the-presentation) starts from BNF codes even when a VMP was directly reported.

Of October's items, 88,190,326 reported a VMP. A further 26,883,425 had an AMP with one qualifying link. The remaining 5,037,273 items had blanks, inconsistent BNF codes, conflicting generic keys, multiple links or no link. Keep all SCMD pairs even when the corresponding VMP is absent from the monthly map.

## Reproduce

```bash
python -m tools.pilot fetch medicines
python -m tools.pilot medicines > .private/pilot/results-medicines.json
```

Python 3.13 verifies [six pinned CSV files](../tools/pilot/releases.py). The [comparison](../tools/pilot/medicines.py) emits aggregate results only. `pca.percent` uses items eligible in that view. Use `pca.percent_of_all_items` for the table. Check `places` for an exhausted selection. Keep all inputs, product lists, maps and organisation results outside authoring. The NHSBSA data portal totals for both months agreed with the downloaded PCA item counts and SCMD pair, organisation, distinct product and negative row counts.

The portal records creation of both June activity files on 21 August and the June map on 18 September, before the October recording period. It dates the October files to 16 and 18 December respectively. These are retrospective comparisons of the files available on 23 December 2026. Creation dates do not prove that all earlier bytes were unchanged. SCMD is subject to [annual revision](https://opendata.nhsbsa.net/dataset/finalised-secondary-care-medicines-data-scmd-with-indicative-price). Two months cannot establish seasonality or future performance.

NHS Business Services Authority. NHS Business Services Authority Open Data, England, June and October 2026:

- [Prescription Cost Analysis (PCA) Monthly Administrative Data](https://opendata.nhsbsa.net/dataset/prescription-cost-analysis-pca-monthly-data). NHSBSA Copyright 2021-2026. October accessed 22 December, June accessed 23 December 2026.
- [BNF SNOMED Mapping](https://opendata.nhsbsa.net/dataset/bnf-snomed-mapping). NHSBSA Copyright 2026. October accessed 22 December, June accessed 23 December 2026.
- [Provisional Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/secondary-care-medicines-data-indicative-price). Both months accessed 23 December 2026.

[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Third-party rights remain with their owners. This AI-assisted analysis uses NHSBSA data and has not been reviewed or approved by NHSBSA. See the [notification request](publication.md#nhsbsa).
