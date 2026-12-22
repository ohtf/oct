<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Measuring useful coverage

The most frequent 20,000 SNOMED CT identifiers in English general practice in 2024-25 accounted for an estimated **99.499% of additions in 2025-26**. For additions tagged `disorder` the same set accounted for **95.310%**. A high national share can hide gaps in a particular task.

These are measurements of the existing recording system. We have no clinically validated estimate of `oct` coverage. The purpose of this experiment is to size the review task for [R1 and R3](roadmap.md). No ranked identifiers, comparator descriptions, maps or patient records belong in this repository.

## English general practice

Freeze each set in the [2024-25 release](https://digital.nhs.uk/data-and-information/publications/statistical/mi-snomed-code-usage-in-primary-care/2024-25) before scoring the [2025-26 release](https://digital.nhs.uk/data-and-information/publications/statistical/mi-snomed-code-usage-in-primary-care/2025-26). Both years run from 1 August to 31 July. The later release covers 6,565 participating practices. The unit is a code added to a record. Patients may contribute repeatedly. The files include administrative activity and do not identify complete consultations, clinician selections, missing practices or unmet needs.

| Identifiers by overall frequency | 2025-26 share using 2025-26 ranks | 2025-26 share using 2024-25 ranks | Within `disorder`, using 2024-25 overall ranks |
| ---: | ---: | ---: | ---: |
| 100 | 55.580% | 55.433% | 0.000% |
| 1,000 | 84.666% | 84.334% | 29.775% |
| 5,000 | 96.291% | 96.123% | 72.840% |
| 10,000 | 98.582% | 98.445% | 87.105% |
| 20,000 | 99.592% | 99.499% | 95.310% |
| 50,000 | 99.953% | 99.925% | 99.287% |

The [NHS metadata](https://files.digital.nhs.uk/CF/B083A6/SNOMED_code_usage_metadata.xlsx) describe suppression and rounding. Keep both activity statuses. Reject duplicate identifiers. Sort by descending usage, then ascending identifier as text. Ties cross both 20,000 cut-offs. The sets share 19,058 identifiers. Of 174,909 distinct identifiers in 2025-26, 122,223 have numeric counts totalling 6,548,274,170; 52,686 have `*` (1 to 4). Use 2.5 as a sensitivity assumption for each `*`. This gives 6,548,405,885 estimated additions, with 6,515,578,980 inside the frozen set and 32,826,905 outside.

Vary each numeric count by ±5 and suppressed counts from 1 to 4. Use opposite extremes for the selected set and the remainder. The resulting 99.490% to 99.508% range concerns a fixed selection and those two uncertainties only. It excludes rank uncertainty, missing data and clinical errors.

### A different use of 20,000 places

Use the final parenthesised suffix of the reported description as a rough grouping. The seven named suffixes in `tools/pilot/usage.py` and a catch-all eighth group cover the whole file. `observable entity` accounts for 42.52% of additions and `disorder` for 2.51%. The latter has 54,122 distinct identifiers. Neither tag establishes clinical importance.

In a sensitivity test, give each next place to the group with the smallest share of its own prior-year volume already selected. Break ties alphabetically. Take the next highest-frequency identifier in that group. Score on the next year with the same denominator. This raises the share within `disorder` to **98.595%** and the lowest group share to **98.453%**, while overall share falls to **98.791%**. The group choice is exploratory. Treat the result as a reason to set task-specific targets and review high-consequence omissions separately.

### Reproduce

Use Python 3.13 at the checkout root. Keep comparison files local. Only aggregate statistics go to stdout.

```bash
mkdir -p .private/pilot
curl -fLsS https://files.digital.nhs.uk/9F/527A2C/SNOMED_code_usage_2024-25.txt -o .private/pilot/gp-2024-25.tsv
curl -fLsS https://files.digital.nhs.uk/A6/20567E/SNOMED_code_usage_2025-26.txt -o .private/pilot/gp-2025-26.tsv
python -m tools.pilot gp .private/pilot/gp-2024-25.tsv .private/pilot/gp-2025-26.tsv > .private/pilot/results-gp.json
```

Compare the reported SHA-256 values before comparing counts. The inputs on 22 December 2026 were `d3ee08e22be0d647d920463fde33a4896dcc4338e954c0aa567b36487c8d2b0e` and `32db7f2b7153d74c634221a24662281b9770f401f29080234a2b14383465c101`. Use `--cut` to change the size of the balanced selection.

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). See [NHS England terms, section 8](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions). Third-party rights remain separate.

## Test of clinical usefulness

Build a separate set of fictional tasks written by clinicians independently of both vocabularies. Agree required distinctions, allowable structured fields, acceptable abstentions and severity before testing. Hold out authors, sites, task families and time periods. Include uncommon, safety-critical work even if it has little weight in recording statistics.

Compare timed exact selection with expert retrieval after the time limit. Record broader, narrower, ambiguous, wrong, absent and abstained answers separately. Blind independent assessors to system and operator where possible. Report per-setting exact selection, precision, time, disagreement and unresolved harm; keep encounters, additions, episodes and dispensing items separate. Only run a comparator under appropriate permissions. A vocabulary count, shared spelling, mapped subset or clean build cannot establish clinical equivalence.
