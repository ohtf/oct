<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Can the field specification predict local use?

For the [balanced 20,000](settings.md), the lowest matched share of coded complaints at an eligible A&E provider in 2025-26 was between 30% and 35%. Giving priority to three fields in a **2024 specification** changed 102 places and raised that minimum **above 99%**. Frequency alone put some of these identifiers far down the list.

This is an exploratory test of exact identifier lookup in the same recording system that the specification governs. It tests the value of knowing the permitted scope of a field. It cannot tell us how clinicians would describe these events independently, what was left unrecorded or how many OCT concepts they would need. Keep the specification, all selections and all comparator wording out of authoring.

## Three fields in isolation

Use the [NHS England Enhanced Technical Output Specification (ETOS)](https://digital.nhs.uk/data-and-information/data-collections-and-data-sets/data-sets/emergency-care-data-set-ecds/ecds-guidance) for the Emergency Care Data Set. The final entries on the first worksheet are dated 24 January 2024 for 4.0.7 and 4 March 2025 for 4.0.8. NHS England gives 1 April 2025 as the implementation date of 4.0.8. Apply the dates in each workbook to whole reporting years. Test 4.0.7 again a year later **without** updating it. Use only the complaint, investigation and treatment sheets. The much larger Diagnosis Max specification is separate.

Score each field against its own sheet. Test 4.0.7 on 2024-25 and both versions on 2025-26. In all three tests each field matched over 99% of coded occurrences nationally and at least 95% at every [eligible provider](providers.md#which-providers-fall-below-95). Keep small differences, exact membership and their complements private.

Quarantine the whole cell when identifier text fails a check, including for a trailing space. Keep diagnostic comparisons separate. Verify the original with the publisher before relying on it.

## One budget across four settings

Give one place to each distinct qualifying identifier across the three sheets, in ascending text order. Fill to 20,000 from the [15-group ranking](settings.md#allocate-20000-places) for the earlier period, skipping duplicates. Score the same selection everywhere, including diagnoses. The [provider comparison](providers.md#method-and-reproduction) gives the intervals and the rule for inclusion. Report only whether the lower bound of the lowest local complaint share exceeded 99%.

| Scored year | ETOS | Priority places | Changed from balanced | Lowest complaint share | Places for 95% across all 15 national groups |
| --- | --- | ---: | ---: | ---: | ---: |
| 2024-25 | 4.0.7 | 354 | 116 | Over 99% | 27,129 |
| 2025-26 | 4.0.7 | 322 | 102 | Over 99% | 19,423 |
| 2025-26 | 4.0.8 | 331 | 108 | Over 99% | 19,429 |

For 2025-26, both specifications added over half a million complaint matches against the balanced 20,000. Under 4.0.8, compared with the balanced selection:

- Matches increased by over a million investigations and half a million treatments. The coded complaint share exceeded 99%. Only [71.08% of all attendances had a coded complaint](emergency.md#what-counted).
- Matches fell by an estimated 1,070,052.5 GP additions, 21,147 dispensing items and 50 stock pairs. The respective shares were 97.336%, 96.747% and 96.748%. Each has its own denominator.
- First diagnosis matches increased by 12,396 and secondary diagnosis matches by 84. Between 17 and 41 of 154 providers still fell below 95% for first diagnoses, and 9 to 40 of 48 for secondary diagnoses. Among attendances with both complaint and first diagnosis coded, between 95.27% and 99.62% matched both. Across **all** attendances, that range was 40.03% to 57.30%. These are [bounds from separate counts](providers.md#would-one-selection-match-both-fields-on-the-same-attendance), with no linked records.

The field choices followed inspection of the scored data. Repeat on a future period with the selection rule fixed in advance. For the [independent clinical pilot](clinical-pilot.md), commission tasks at different sites and test the effect of structured fields separately from search. Do not derive those tasks from a comparator.

## Reproduce privately

Obtain the unchanged [4.0.7](https://digital.nhs.uk/binaries/content/assets/website-assets/data-and-information/datasets/ecds/ecds_etos_v4.0.7.xlsx) and [4.0.8](https://digital.nhs.uk/binaries/content/assets/website-assets/data-and-information/datasets/ecds/ecds_etos_v4.0.8.xlsx) workbooks separately, subject to applicable terms. Supply one or both. Only the first command downloads data. It uses the same 27 statistical inputs as the provider comparison.

```bash
python -m tools.pilot fetch providers
python -m tools.pilot etos /path/to/ecds_etos_v4.0.7.xlsx /path/to/ecds_etos_v4.0.8.xlsx > .private/pilot/results-etos.json
```

The [Python 3.13 comparison](../tools/pilot/etos.py) checks the SHA-256 of each workbook before reading cells. Read column I as exact text on sheets 22, 44 and 46. Check `Valid_From` and `Valid_To` in Q/R for complaint and P/Q otherwise. Include dates from 1 April to 31 March inclusive. A blank end date is open. Historical rows with no start all ended before the test years. Stop on a partial year, unexpected malformed value, duplicate within a field, numeric identifier or formula. [Tests](../tests/test_etos.py) use synthetic workbooks. The output contains aggregate results only.

NHS England Information Standards are excluded from the Open Government Licence. See [sections 8.3 to 8.5](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions) on copying, reuse, restrictions on adaptation and third-party rights. No standard or terminology data are distributed. SNOMED CT® is a registered trademark of SNOMED International. This comparison carries no endorsement.

Statistical data: Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

NHS Business Services Authority. NHS Business Services Authority Open Data, England, [October comparisons](settings.md#medicines-sources), accessed 23 December 2026. [Prescription Cost Analysis (PCA) Monthly Administrative Data](https://opendata.nhsbsa.net/dataset/prescription-cost-analysis-pca-monthly-data), NHSBSA Copyright 2021-2026. [Provisional Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/secondary-care-medicines-data-indicative-price) and [Finalised Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/finalised-secondary-care-medicines-data-scmd-with-indicative-price). Third-party rights remain with their owners. This AI-assisted analysis uses NHSBSA data and has not been reviewed or approved by NHSBSA. See the [notification request](publication.md#nhsbsa).
