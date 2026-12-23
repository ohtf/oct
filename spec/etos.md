<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Can the field specification predict local use?

The [balanced 20,000](settings.md) matched at most 32.51% of coded complaints at the worst covered A&E provider in 2025-26. Giving priority to three fields in a **2024 specification** changed 102 places and raised that minimum to at least **99.75%**. Every priority identifier was already somewhere in the earlier data. Frequency alone put some of them far down the list.

This is an exploratory test of exact identifier lookup in the same recording system that the specification governs. It tests the value of knowing the permitted scope of a field. It cannot tell us how clinicians would describe these events independently, what was left unrecorded or how many OCT concepts they would need. Keep the specification, all selections and all comparator wording out of authoring.

## Three fields in isolation

Use the [NHS England Enhanced Technical Output Specification (ETOS)](https://digital.nhs.uk/data-and-information/data-collections-and-data-sets/data-sets/emergency-care-data-set-ecds/ecds-guidance) for the Emergency Care Data Set. The final entries on the first worksheet are dated 24 January 2024 for 4.0.7 and 4 March 2025 for 4.0.8. NHS England gives 1 April 2025 as the implementation date of 4.0.8. Apply the dates in each workbook to whole reporting years. Test 4.0.7 again a year later **without** updating it. Use only the complaint, investigation and treatment sheets. The much larger Diagnosis Max specification is separate.

Each cell gives the number of distinct identifiers passing the date and text checks, then the number of **coded occurrences missed** nationally in that field. Score each field against its own sheet.

| Scored year | ETOS | Chief complaint | Investigation | Treatment |
| --- | --- | ---: | ---: | ---: |
| 2024-25 | 4.0.7 | 225 / 0 | 49 / 0 | 80 / 0 |
| 2025-26 | 4.0.7 | 194 / 94,712 | 49 / 12,437 | 79 / 1 |
| 2025-26 | 4.0.8 | 199 / 23 | 52 / 0 | 80 / 0 |

In 2024-25, 150 of the 225 complaint identifiers had a reported count. In 2025-26 the older specification alone matched 99.500% of coded complaints nationally and at least 95.22% at each of 158 [eligible providers](providers.md#which-providers-fall-below-95). Each of the three fields reached at least 95% at every eligible provider in all three tests.

In 4.0.8 the complaint sheet has a trailing ASCII space in cell `I165` after 16 digits. Quarantine the whole cell. The one unmatched identifier in this field, accounting for 23 complaints, would give that exact text if followed by a space. The diagnostic counts it separately. No change to the standard, match, mapping or clinical interpretation follows.

## One budget across four settings

Give one place to each distinct qualifying identifier across the three sheets, in ascending text order. Fill to 20,000 from the [15-group ranking](settings.md#allocate-20000-places) for the earlier period, skipping duplicates. Score the same selection everywhere, including diagnoses. The [provider comparison](providers.md#method-and-reproduction) gives the intervals and the rule for inclusion. Percentages for local minima are rounded outwards.

| Scored year | ETOS | Priority places | Changed from balanced | Lowest complaint share | Places for 95% across all 15 national groups |
| --- | --- | ---: | ---: | ---: | ---: |
| 2024-25 | 4.0.7 | 354 | 116 | 100% | 27,129 |
| 2025-26 | 4.0.7 | 322 | 102 | 99.75% to 99.76% | 19,425 |
| 2025-26 | 4.0.8 | 331 | 108 | 99.99% to 100% | 19,431 |

For 2025-26, priority under 4.0.7 added 551,971 complaint matches against the balanced 20,000 and left 1,350 outside. The updated specification left 23 outside. Under 4.0.8, compared with the balanced selection:

- Matches increased by 553,298 complaints, 1,376,920 investigations and 572,382 treatments. The coded complaint share was 99.999879%. Only [71.08% of all attendances had a coded complaint](emergency.md#what-counted).
- Matches fell by an estimated 1,066,572.5 GP additions, 21,147 dispensing items and 50 stock pairs. The respective shares were 97.338%, 96.747% and 96.748%. Each has its own denominator.
- First diagnosis matches increased by 12,310 and secondary diagnosis matches by 61. Between 17 and 41 of 154 providers still fell below 95% for first diagnoses, and 9 to 40 of 48 for secondary diagnoses. Among attendances with both complaint and first diagnosis coded, between 95.27% and 99.62% matched both. Across **all** attendances, that range was 40.03% to 57.30%. These are [bounds from separate counts](providers.md#would-one-selection-match-both-fields-on-the-same-attendance), with no linked records.

The field choices followed inspection of the scored data. Repeat on a future period with the selection rule fixed in advance. For the [independent clinical pilot](clinical-pilot.md), commission tasks at different sites and test the effect of structured fields separately from search. Do not derive those tasks from a comparator.

## Reproduce privately

Obtain the unchanged [4.0.7](https://digital.nhs.uk/binaries/content/assets/website-assets/data-and-information/datasets/ecds/ecds_etos_v4.0.7.xlsx) and [4.0.8](https://digital.nhs.uk/binaries/content/assets/website-assets/data-and-information/datasets/ecds/ecds_etos_v4.0.8.xlsx) workbooks separately, subject to applicable terms. Supply one or both. Only the first command downloads data. It uses the same 27 statistical inputs as the provider comparison.

```bash
python -m tools.pilot fetch providers
python -m tools.pilot etos /path/to/ecds_etos_v4.0.7.xlsx /path/to/ecds_etos_v4.0.8.xlsx > .private/pilot/results-etos.json
```

The [Python 3.13 comparison](../tools/pilot/etos.py) checks the SHA-256 of each workbook before reading cells. Read column I as exact text on sheets 22, 44 and 46. Check `Valid_From` and `Valid_To` in Q/R for complaint and P/Q otherwise. Include dates from 1 April to 31 March inclusive. A blank end date is open. Historical rows with no start all ended before the test years. Stop on a partial year, unexpected malformed value, duplicate within a field, numeric identifier or formula. [Tests](../tests/test_etos.py) use synthetic workbooks. The output contains aggregate results only.

NHS England Information Standards are excluded from the Open Government Licence. See [sections 8.3 to 8.5](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions) on copying, reuse, restrictions on adaptation and third-party rights. No standard or terminology data are distributed. SNOMED CT® is a registered trademark of SNOMED International. This comparison carries no endorsement.

Statistical data: Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). NHS Business Services Authority Open Data, England, PCA and provisional and finalised SCMD, October 2021 to October 2025, accessed 23 December 2026. NHSBSA Copyright 2021-2026 (PCA). Third-party rights remain with their owners. This AI-assisted analysis uses NHSBSA data and has not been reviewed or approved by NHSBSA. Contact NHSBSA Data Services before publishing as requested by the publisher.
