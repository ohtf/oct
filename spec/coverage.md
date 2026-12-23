<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Measuring useful coverage

The most frequent 20,000 SNOMED CT identifiers in English general practice in 2024-25 accounted for an estimated **99.499% of additions in 2025-26**. For additions tagged `disorder` the same set accounted for **95.310%**. A high national share can hide gaps in a particular task.

These are measurements of the existing recording system. We have no clinically validated estimate of `oct` coverage. The purpose of this experiment is to size the review task for [R1 and R3](roadmap.md). No ranked identifiers, comparator descriptions, maps or patient records belong in this repository. Check [permissions and disclosure across reports](publication.md) before sharing results.

The [emergency care comparison](emergency.md) uses an earlier GP baseline to avoid overlapping periods. Changing 471 of 20,000 places increased the share of coded emergency investigations from 80.05% to over 99%.

The [diagnostic centre comparison](centres.md) leaves out each centre in turn. Ten categories accounted for 92.71% of activity overall and less than half at two centres. Measure the weakest setting and test local codelists separately.

In [admitted care](hospital.md), the 1,000 most frequent main procedure categories in 2023-24 accounted for 94.92% of main episodes but only 43.33% of all procedure occurrences two years later. Use separate denominators for different recording tasks.

The [medicines test](medicines.md) compares community dispensing items with the products recorded by trusts. In the [four-setting comparison](settings.md), the first 19,316 earlier identifiers reached 95% in all 15 groups in the latest year. The previous test needed 27,034 and two earlier tests missed 95% even with every identifier.

NHS Business Services Authority. NHS Business Services Authority Open Data, England, [October 2021 to October 2025](settings.md#medicines-sources), accessed 23 December 2026. [Prescription Cost Analysis (PCA) Monthly Administrative Data](https://opendata.nhsbsa.net/dataset/prescription-cost-analysis-pca-monthly-data), NHSBSA Copyright 2021-2026. [Provisional Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/secondary-care-medicines-data-indicative-price) and [Finalised Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/finalised-secondary-care-medicines-data-scmd-with-indicative-price). Third-party rights remain with their owners. This AI-assisted analysis uses NHSBSA data and has not been reviewed or approved by NHSBSA. See the [notification request](publication.md#nhsbsa).

## English general practice

Freeze each set in the [2024-25 release](https://digital.nhs.uk/data-and-information/publications/statistical/mi-snomed-code-usage-in-primary-care/2024-25) before scoring the [2025-26 release](https://digital.nhs.uk/data-and-information/publications/statistical/mi-snomed-code-usage-in-primary-care/2025-26). Both years run from 1 August to 31 July. The later release covers 6,565 participating practices. The unit is a code added to a record. Patients may contribute repeatedly. The files include administrative activity and do not identify complete consultations, clinician selections, missing practices or unmet needs.

| Identifiers by overall frequency | 2025-26 share using 2025-26 ranks | 2025-26 share using 2024-25 ranks | Within `disorder`, using 2024-25 overall ranks |
| ---: | ---: | ---: | ---: |
| 100 | 55.580% | 55.433% | Below 1% |
| 1,000 | 84.666% | 84.334% | 29.775% |
| 5,000 | 96.291% | 96.123% | 72.840% |
| 10,000 | 98.582% | 98.445% | 87.105% |
| 20,000 | 99.592% | 99.499% | 95.310% |
| 50,000 | 99.953% | 99.925% | 99.287% |

The [NHS metadata](https://files.digital.nhs.uk/CF/B083A6/SNOMED_code_usage_metadata.xlsx) describe suppression and rounding. Keep both activity statuses. Reject duplicate identifiers. Sort by descending usage, then ascending identifier as text. Ties cross both 20,000 cut-offs. The sets share 19,058 identifiers. Of 174,909 distinct identifiers in 2025-26, 122,223 have numeric counts totalling 6,548,274,170; 52,686 have `*` (1 to 4). Use 2.5 as a sensitivity assumption for each `*`. This gives 6,548,405,885 estimated additions, with 6,515,578,980 inside the frozen set and 32,826,905 outside.

Vary each numeric count by ±5 and suppressed counts from 1 to 4. Use opposite extremes for the selected set and the remainder. The resulting 99.490% to 99.508% range concerns a fixed selection and those two uncertainties only. It excludes rank uncertainty, missing data and clinical errors.

### A different use of 20,000 places

Decode the description column of the tab-separated file before comparing wording or grouping by its final parenthesised suffix. Where the field is quoted, remove the enclosing quotes and decode doubled quotes. Reject malformed quoting and quoted identifiers, counts or flags. Across 1,028,041 rows in seven releases, 113 descriptions used quoting. Reading the outer quotes as text would put 85 rows in the wrong group, including ten rows accounting for 964,642.5 estimated additions in 2025-26. Overall frequency ranks are unaffected.

The seven named suffixes in [the reader](../tools/pilot/usage.py) and a catch-all eighth group cover the whole file. `observable entity` accounts for 42.52% of additions and `disorder` for 2.51%. The latter has 54,122 distinct identifiers. Neither tag establishes clinical importance.

In a sensitivity test, give each next place to the group with the smallest share of its own prior-year volume already selected. Break ties alphabetically. Take the next highest-frequency identifier in that group. Score on the next year with the same denominator. This raises the share within `disorder` to **98.595%** and the lowest group share to **98.451%**, while overall share falls to **98.791%**. The group choice is exploratory. Treat the result as a reason to set task-specific targets and review high-consequence omissions separately.

Removing the suffix and folding case and whitespace can make different identifiers look alike. The [spelling comparison](pilot.md#how-much-does-the-spelling-rule-change-the-result) measures how often this occurs and the effect of requiring a single match on both sides. Keep GP descriptions out of OCT authoring.

### Reproduce

Use Python 3.13 at the checkout root. Keep comparison files local. Only aggregate statistics go to stdout.

```bash
python -m tools.pilot fetch gp
python -m tools.pilot gp .private/pilot/gp-2024-25.tsv .private/pilot/gp-2025-26.tsv > .private/pilot/results-gp.json
```

Compare the reported SHA-256 values before comparing counts. The inputs on 22 December 2026 were `d3ee08e22be0d647d920463fde33a4896dcc4338e954c0aa567b36487c8d2b0e` and `32db7f2b7153d74c634221a24662281b9770f401f29080234a2b14383465c101`. Use `--cut` to change the size of the balanced selection.

## How often would a selection need updating?

Across six consecutive annual tests the previous year's most frequent 20,000 accounted for **96.571% to 99.548%** of additions. The annual top sets contained 25,536 different identifiers between them. A review budget based only on the latest year would miss the variation.

```bash
python -m tools.pilot fetch gp-series
python -m tools.pilot gp-series > .private/pilot/results-gp-series.json
```

The [pinned files](../tools/pilot/releases.py) start in August 2019. [NHS England](https://digital.nhs.uk/data-and-information/publications/statistical/mi-snomed-code-usage-in-primary-care) reports forward mapping of earlier Read data, retrospective revisions through 2022-23 and changing participation. The [metadata](https://files.digital.nhs.uk/CF/B083A6/SNOMED_code_usage_metadata.xlsx) list two suppliers until 2020-21 and three thereafter. These are retrospective tests on the revised files. The figures cannot isolate changes in clinical need from changes in recording, classification or suppliers.

| Scored year | Previous year's top 20,000 | 2019-20 top 20,000 | Absent from the whole previous file | Entering the top 20,000 since last year | First time in any top 20,000 since the series began |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2020-21 | 96.571% | 96.571% | 3.027% | 1,180 | 1,180 |
| 2021-22 | 98.296% | 96.031% | 0.186% | 1,381 | 1,244 |
| 2022-23 | 99.526% | 97.398% | 0.046% | 1,109 | 799 |
| 2023-24 | 99.330% | 96.879% | 0.194% | 1,149 | 997 |
| 2024-25 | 99.548% | 96.835% | 0.026% | 1,016 | 616 |
| 2025-26 | 99.499% | 96.457% | 0.017% | 942 | 700 |

Percentages use **all estimated additions in the scored year**. The last two columns count identifiers. Each annual selection uses the same tie rule as the two-year test. In 2024-25 the last three places came from 31 equal counts. Choosing any three changes the next year's share only within 99.498635% to 99.498755%. This test varies membership at the published tie separately from the rounding test above.

In 2025-26, just 37 of the 942 entrants were absent from the previous file. The other 905 had already been used less often. Keeping the union of all six earlier top sets (24,836 identifiers) would have captured 99.607% of 2025-26 additions. Retaining 2019-20 alone would have left 232,003,805 outside. A change of rank provides no evidence of a new meaning or a reason to retire an existing concept.

The JSON includes the first rank in the previous file at which cumulative **next-year** volume met each percentage. This is a retrospective size estimate. `null` means even the entire earlier file missed that target. No previous-year cut reached 99% in 2020-21. The 2025-26 test needed 13,301 for 99%, 20,032 for 99.5% and 43,458 for 99.9%. Even balancing the eight groups failed to give consistently high shares: the 2021-22 `regime/therapy` share was 55.562% with balancing and 55.797% without. Test the weakest settings independently and budget for ongoing re-evaluation.

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). See [NHS England terms, section 8](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions). Third-party rights remain separate.

## Exact identifier lookup in GPS

Can the free [Global Patient Set](https://www.snomed.org/gps) display the identifiers in the GP files? The January 2026 release contained 378,553 active and 51,121 inactive identifiers. An exact lookup found 149,798 of 174,909 distinct 2025-26 GP identifiers (85.64%). Together they accounted for **46.045% of estimated additions** (46.040% to 46.051% under the same suppression and rounding assumptions). The previous year's figure against this same snapshot was 46.168%.

| Status in January 2026 GPS | Distinct GP identifiers, 2025-26 | Estimated additions | Share |
| --- | ---: | ---: | ---: |
| Active | 138,338 | 2,756,080,650 | 42.088% |
| Inactive | 11,460 | 259,145,437.5 | 3.957% |
| Absent | 25,111 | 3,533,179,797.5 | 53.955% |

The two editions and dates differ. GPS activity is the state in that file, irrespective of activity in the UK at the time of use. Absence says nothing about the availability of a differently coded equivalent meaning. Among GP additions with the indicated suffix, the shares with any GPS entry were 97.261% for `disorder`, 74.733% for `finding`, 43.129% for `procedure` and 30.280% for `observable entity`. These are exact lookups using the groups already in the NHS file. No relationships were inferred.

Of the 25,111 missing identifiers, 24,788 had [partition `10`](https://docs.snomed.org/snomed-ct-specifications/snomed-ct-release-file-specification/snomed-ct-identifiers/6.5-partition-identifier), indicating extension origin. They accounted for 99.99% of the missing volume. A further 9,153 extension-origin identifiers **were** present. Use file membership for the comparison. The partition alone cannot identify the issuing country, current edition or activity.

### Reproduce with a separately obtained package

Read the [licensing and scope notes](snomed-convergence.md). Obtain the [production package](https://forums.snomed.org/t/2026-snomed-ct-global-patient-set-gps-production-release/1064) directly from SNOMED International. Keep its contents and notices outside the checkout. With the GP files above, pass the original, extracted tab-separated file:

```bash
python -m tools.pilot gps /path/to/SnomedINTL_GPSRelease_PRODUCTION_20260101T120000Z.txt
```

The command checks SHA-256 `1455ba7d8ca93fd3df15d58cee225dd1a262cd358ac70c7d322e56b195aae909`, requires one row per identifier and retains only identifier and status for comparison. It never downloads GPS. It returns only aggregates. Never direct unmatched identifiers or comparator descriptions into the authoring queue.

Global Patient Set © 2026 International Health Terminology Standards Development Organisation (SNOMED International), [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/). SNOMED CT® was originally created by the College of American Pathologists. This comparison used the unmodified January 2026 file and does not distribute the data.

## Test of clinical usefulness

The [study protocol and local tools](clinical-pilot.md) cover allocation, blinded assessment, adjudication and scoring in six settings. Only synthetic metadata has been tested.

Build a separate set of fictional tasks written by clinicians independently of both vocabularies. Agree required distinctions, allowable structured fields, acceptable abstentions and severity before testing. Hold out authors, sites, task families and time periods. Include uncommon, safety-critical work even if it has little weight in recording statistics.

Compare timed exact selection with expert retrieval after the time limit. Record broader, narrower, ambiguous, wrong, absent and abstained answers separately. Blind independent assessors to system and operator where possible. Report per-setting exact selection, precision, time, disagreement and unresolved harm; keep encounters, additions, episodes and dispensing items separate. Only run a comparator under appropriate permissions. A vocabulary count, shared spelling, mapped subset or clean build cannot establish clinical equivalence.
