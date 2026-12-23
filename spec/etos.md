<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Can the field specification predict local use?

Earlier recording frequency can miss local needs. In the [shared budget of 20,000](settings.md), giving priority to three fields in a **2024 specification** improved the fit to later A&E recording. Frequency alone put some of these identifiers far down the list. The effect on local results was large despite changing fewer than 1% of places.

This is an exploratory test of exact identifier lookup in the same recording system that the specification governs. It tests the value of knowing the permitted scope of a field. It cannot tell us how clinicians would describe these events independently, what was left unrecorded or how many OCT concepts they would need. Keep the specification, all selections and all comparator wording out of authoring.

## Three fields in isolation

Use the [NHS England Enhanced Technical Output Specification (ETOS)](https://digital.nhs.uk/data-and-information/data-collections-and-data-sets/data-sets/emergency-care-data-set-ecds/ecds-guidance) for the Emergency Care Data Set. The final entries on the first worksheet are dated 24 January 2024 for 4.0.7 and 4 March 2025 for 4.0.8. NHS England gives 1 April 2025 as the implementation date of 4.0.8. Apply the dates in each workbook to whole reporting years. Test 4.0.7 again a year later **without** updating it. Use only the complaint, investigation and treatment sheets. The much larger Diagnosis Max specification is separate.

Score each field against its own sheet. Test 4.0.7 on 2024-25 and both versions on 2025-26. Keep the individual sheets' results private. Even reporting a threshold for one small field can reveal inclusion of particular entries when a few account for much of the volume. The shared selection below can draw on other fields and earlier data too.

Quarantine the whole cell when identifier text fails a check, including for a trailing space. The reader checks the expected number and form of exceptions in the pinned edition. It retains the dates for counting exclusions, discards the malformed text and makes no attempt to match a corrected value. The former single-cell comparison is omitted even from new local results. Verify the original with the publisher before relying on it.

## One budget across four settings

Give one place to each distinct qualifying identifier across the three sheets, in ascending text order. Fill to 20,000 from the [15-group ranking](settings.md#allocate-20000-places) for the earlier period, skipping duplicates. Score the same selection everywhere, including diagnoses. The [provider comparison](providers.md#method-and-reproduction) gives the intervals and the rule for inclusion.

In each test the priority set used between 300 and 400 places and changed between 100 and 150 places from the balanced selection. The 2025-26 results illustrate two limits:

- With the 2025 specification, changes in matched shares of GP additions, dispensing items, stock pairs and coded diagnoses were each below 0.1 percentage point. Each has its own denominator. For first diagnoses, some eligible providers still fell below 95%.
- Across **all** unplanned attendances the share matching both complaint and first diagnosis lay between 40% and 58% with the 2025 specification. These are [bounds from separate counts](providers.md#would-one-selection-match-both-fields-on-the-same-attendance), rounded outwards, with no linked records. Only [71.08% of all attendances had a coded complaint](emergency.md#what-counted).

Keep the field results, local extremes and joint threshold ranks private. Even for a combined selection, a reader could use a known earlier ranking to narrow down what came from the standard. Compare each edition with [putting three fields first](providers.md#which-providers-fall-below-95) and the [mental health priorities](mental-health.md) in the same disclosure review.

The field choices followed inspection of the scored data. Repeat on a future period with the selection rule fixed in advance. For the [independent clinical pilot](clinical-pilot.md), commission tasks at different sites and test the effect of structured fields separately from search. Do not derive those tasks from a comparator.

## Reproduce privately

Obtain the unchanged [4.0.7](https://digital.nhs.uk/binaries/content/assets/website-assets/data-and-information/datasets/ecds/ecds_etos_v4.0.7.xlsx) and [4.0.8](https://digital.nhs.uk/binaries/content/assets/website-assets/data-and-information/datasets/ecds/ecds_etos_v4.0.8.xlsx) workbooks separately, subject to applicable terms. Supply one or both. Only the first command downloads data. It uses the same 27 statistical inputs as the provider comparison.

```bash
python -m tools.pilot fetch providers
python -m tools.pilot etos /path/to/ecds_etos_v4.0.7.xlsx /path/to/ecds_etos_v4.0.8.xlsx > .private/pilot/results-etos.json
```

The [Python 3.13 comparison](../tools/pilot/etos.py) checks the SHA-256 of each workbook before reading cells. Read column I as exact text on sheets 22, 44 and 46. Check `Valid_From` and `Valid_To` in Q/R for complaint and P/Q otherwise. Include dates from 1 April to 31 March inclusive. A blank end date is open. Historical rows with no start all ended before the test years. Stop on a partial year, unexpected malformed value, duplicate within a field, numeric identifier or formula. [Tests](../tests/test_etos.py) use synthetic workbooks. The aggregate output includes exact counts. Keep it in the restricted workspace for [disclosure review](publication.md#check-a-change-of-selection).

NHS England Information Standards are excluded from the Open Government Licence. See [sections 8.3 to 8.5](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions) on copying, reuse, restrictions on adaptation and third-party rights. No standard or terminology data are distributed. SNOMED CT® is a registered trademark of SNOMED International. This comparison carries no endorsement.

Statistical data: Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

NHS Business Services Authority. NHS Business Services Authority Open Data, England, [October comparisons](settings.md#medicines-sources), accessed 23 December 2026. [Prescription Cost Analysis (PCA) Monthly Administrative Data](https://opendata.nhsbsa.net/dataset/prescription-cost-analysis-pca-monthly-data), NHSBSA Copyright 2021-2026. [Provisional Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/secondary-care-medicines-data-indicative-price) and [Finalised Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/finalised-secondary-care-medicines-data-scmd-with-indicative-price). Third-party rights remain with their owners. This AI-assisted analysis uses NHSBSA data and has not been reviewed or approved by NHSBSA. See the [notification request](publication.md#nhsbsa).
