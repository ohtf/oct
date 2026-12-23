<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# How long would review take?

The central scenario needs **75 person-hours to review 500 candidates**. With four people each working 20 productive hours a week, it takes 6.3 months to reach 5,000 accepted meanings and 16.0 months to reach 20,000, including three months for preparation. A five-hour weekly limit on adjudication extends the latter to **49.4 months**. No OCT clinical review has measured these rates. No target size establishes useful coverage.

## Test the assumptions

Run from the checkout with Python 3.13. The first three examples need no downloads. Only the last two read [private review forms](pilot.md#record-the-first-500-reviews). These commands write nothing to the namespace.

```bash
python -m tools.pilot plan
python -m tools.pilot plan --target 5000 --target 20000 --reserve-percent 20
python -m tools.pilot plan --adjudication-hours 5
python -m tools.pilot plan first-review
python -m tools.pilot plan investigations-2026 --pool investigations
```

Each scenario assumes enough candidates for the stated target. A candidate can be rejected after consuming effort. Count an accepted meaning once, after evidence, licensing, clinical review, duplicate reconciliation and approval. A recommendation alone does not qualify. A 50,000-meaning scenario would require additional sources or independent authoring even if every row in the two existing pools qualified.

| Assumption | Author minutes | Reviewer minutes | Adjudication | Acceptance | Hours for 20,000 | Months for 5,000 | Months for 20,000 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Clear evidence | 2 | 2 | 10% × 5 min | 90% | 1,667 | 4.4 | 8.4 |
| Central | 4 | 3 | 20% × 10 min | 75% | 4,000 | 6.3 | 16.0 |
| Specialist | 8 | 6 | 30% × 20 min | 60% | 11,111 | 12.1 | 39.2 |

For target `N`, assume `N / acceptance fraction` reviews. Multiply by mean person-minutes, including the fraction requiring adjudication times its extra minutes, and divide by 60. The [WHO and SNOMED mapping pilot](https://pmc.ncbi.nlm.nih.gov/articles/PMC11258399/) reported independent agreement of 75.5% and 79.2% depending on direction. That was a different exercise. Neither those figures nor the [screen for shared spellings](pilot.md#how-much-of-the-recorded-wording-is-present) measure the OCT acceptance rate.

The model assumes a cross-trained team, parallel work at full utilisation and three different people for disputed candidates. Use whole numbers for `--people` (3 to 10,000), `--hours-per-week` per person (1 to 168), `--weeks-per-year` (1 to 52, default 46), `--setup-months` (0 to 120), `--target` (1 to 1 billion) and `--reserve-percent` (0 to 99). The reserve reduces hours available for new work. Recruitment, legal advice, engineering, translation, ontology development and deployment assurance need separate budgets.

Adjudication comes from the available hours. `--adjudication-hours` caps the team's weekly contribution to that role after reserve. The schedule uses the longer of total hours divided by team capacity and adjudication hours divided by that cap. Zero capacity gives `null` when disputes require work. Without a cap the central 20,000 case needs about 1,778 author hours, 1,333 review hours and 889 adjudication hours, including **17.8 hours of adjudication per working week** to keep pace. The estimate ignores handover delays, specialist queues and rework beyond the assumed minutes.

## Replace assumptions with timed evidence

The two [samples](pilot.md) deliberately oversample small sources. Check `review` for missing assessments, holds, unresolved disputes, active time, rework and delay. `plan QUEUE` rechecks the original source files, queue and returned forms. `review.projected_full_pool` in its output stays `null` until every source is sampled and all rows have a disposition. The first 500 and the separate 250 were still pending on 23 December 2026.

For a completed review the projection multiplies each source's mean time per sampled row in each role by that source's full population. It includes rework and rejected or held rows. Apply the same capacity limits to one pass over that pool, including the sample. Waiting time is recorded separately, since different people can wait concurrently. The projected recommendations still need human approval. Keep commissioned work and each source pool separate. Never use a forecast as permission to issue identifiers.

## Maintenance

```bash
python -m tools.pilot fetch orpha-history
python -m tools.pilot fetch gp-series
python -m tools.pilot plan --history --reserve-percent 20
```

The optional check repeats the [Orphanet comparison](pilot.md#check-eight-orphanet-releases) and [GP rank turnover](coverage.md#how-often-would-a-selection-need-updating) on pinned files. A 20% reserve gives 736 person-hours per year and increases central time for 20,000 to 19.3 months.

| Separate pressure on capacity | Annual counts observed | Latest count | At 5 minutes each | At 10 minutes each | At 20 minutes each |
| --- | ---: | ---: | ---: | ---: | ---: |
| Orphanet entries, exits, renamed or changed type only | 181 to 442 | 429 | 35.75 h | 71.5 h | 143 h |
| Entrants to GP top 20,000 | 942 to 1,381 | 942 | 78.5 h | 157 h | 314 h |

Only the counts were measured. These rows test separate assumptions. Do not add them, extrapolate Orphanet turnover to other sources or convert a comparator rank change into an OCT authoring task. No assigned concept can be deleted because a source entry leaves a selection.

## Independent evaluation

Use the [120-task clinical pilot](clinical-pilot.md) to measure missed meanings, retrieval, disagreement and time. At successive sizes, measure additional tasks supported per 100 person-hours by setting. Use new tasks and check case mix before comparing.

For illustration, a later paired evaluation of 1,000 tasks in each of six settings, with two assessors spending three minutes per attempt, would take 1,200 assessment hours. Auditing all of a hypothetical 10% high-risk subset of 20,000 acceptances and 10% of the remainder at five minutes each adds 317 hours. Running those two activities sequentially at the same total weekly capacity takes the central estimate to 21.0 months, or 25.5 months with a 20% reserve. This assumes equally available independent assessors. It excludes task writing, selection, expert searches, adjudication of study disputes and remediation. The example is a workload calculation. The clinical and statistical leads must agree the study size and decision criteria.
