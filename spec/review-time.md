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

## Can the sources supply 20,000 meanings?

At a 75% yield, the central case needs at least **26,667 input rows**. RxNorm accounts for 21,093 of the 46,585 rows and its US public-domain status is outside the [provisional licence list](standard.md#provenance-register). Without it the other five sources would fall 1,175 candidates short at that yield. If the pilot required identical identifiers and wording in 2019 across all six sources, it would fall 953 candidates short.

```bash
python -m tools.pilot fetch candidates
python -m tools.pilot fetch investigations
python -m tools.pilot plan --supply --target 20000
python -m tools.pilot fetch rxnorm-history
python -m tools.pilot plan --supply --rxnorm-history --target 20000 --reserve-percent 20
```

| Alternative selection | Rows | Distinct spellings | Yield required for 20,000 | Extra rows at 75% yield |
| --- | ---: | ---: | ---: | ---: |
| All six sources | 46,585 | 45,294 | 42.93% | 0 |
| Exclude RxNorm clinical drug names (`SCD`) | 34,445 | 33,154 | 58.06% | 0 |
| Also exclude multiple ingredient names (`MIN`) | 33,483 | 32,192 | 59.73% | 0 |
| Exclude RxNorm | 25,492 | 24,203 | 78.46% | 1,175 |
| Exclude both US English sources | 20,771 | 19,546 | 96.29% | 5,896 |
| Same identifier and wording in 2019, original checks excluding RxNorm | 19,614 | 18,642 | Impossible | 7,053 |
| Same identifier and wording in 2019, all six sources | 25,714 | 24,740 | 77.78% | 953 |
| CC0 sources only | 13,363 | 13,308 | Impossible | 13,304 |

Each row can supply at most one new meaning in this calculation. Divide the target by the row count for the required yield. A value above 100% is impossible. Round the target divided by assumed yield up to a whole row before subtracting the available rows. The selections overlap. Keep the two review samples separate. The calculations use no sample decisions.

The `SCD` and `MIN` exclusions test how dependent the estimate is on composite names. The `en-US` filter removes RxNorm and NCI Thesaurus. The other four sources specify English without a UK suitability guarantee. The original [2019 test](pilot.md#investigations-and-findings) excludes RxNorm. `--rxnorm-history` adds a separate estimate with [6,100 exact RXCUI and name matches](pilot.md#check-19-rxnorm-releases), preserving the original review. None of these tests clears any description for use. Distinct spellings count normalised strings. Synonyms, homonyms, conflicting sources, missing qualifications and clinical scope all affect the number of usable meanings. Measure the time to [commission and review original descriptions](authoring.md) separately.

## Replace assumptions with timed evidence

The two [samples](pilot.md) deliberately oversample small sources. Check `review` for missing assessments, holds, unresolved disputes, active time, rework and delay. `plan QUEUE` rechecks the original source files, queue and returned forms. `review.projected_full_pool` in its output stays `null` until every source is sampled and all rows have a disposition. The first 500 and the separate 250 were still pending on 23 December 2026.

For a completed review the projection multiplies each source's mean time per sampled row in each role by that source's full population. It includes rework and rejected or held rows. Apply the same capacity limits to one pass over that pool, including the sample. Waiting time is recorded separately, since different people can wait concurrently. The projected recommendations still need human approval. Keep commissioned work and each source pool separate. Never use a forecast as permission to issue identifiers.

### How sensitive is a projection to the sample?

The first queue leaves 40,272 rows unsampled. Holding all other decisions fixed, changing one recommendation would move the projected count by 168.744 rows for RxNorm, 99.744 for Disease Ontology, 50.528 for Orphanet and 7.16 for Symptom Ontology. The separate investigations queue leaves 5,563 rows unsampled. Its weights are 37.768 for NCI and 8.736 for OBI. These are the source sizes divided by the 125 places per source.

`review.sampling` also answers a design question: how variable could a source-weighted percentage be **if** the same numbers were drawn by independent simple random sampling without replacement within each source, with one fixed binary outcome per row? For source size `N`, sample size `n`, total pool size `T` and `h = floor(N/2)`, the maximum contribution to variance is `h × (N − h) × (N − n) / (T² × n × (N − 1))`. A census contributes zero. If any source is absent from the sample, report `null`. Otherwise sum the contributions, take the square root and multiply by 100.

That hypothetical maximum standard error is 2.77 percentage points for the 500 and 3.67 for the 250. The actual queues use fixed hash order. Decisions can depend on [neighbouring candidates](pilot.md#check-duplicate-candidates-across-samples), and a rights issue can affect an entire source. The calculation gives no confidence interval for these queues, acceptance, safety or clinical coverage. Pre-register fresh probability samples and the handling of dependencies before making statistical claims.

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
| RxNorm, consecutive Decembers | 1,339 to 15,050 | 1,453 | 121.08 h | 242.17 h | 484.33 h |
| RxNorm, every month of 2026 | One year | 1,555 | 129.58 h | 259.17 h | 518.33 h |

Use `--rxnorm-history` as above for the last two rows. At ten minutes a check the monthly comparison would take 35% of the reserve. The exceptional 2019-20 change in capitalisation would require a separate plan for bulk review. Only the counts were measured. These rows test separate assumptions. Do not add them, extrapolate Orphanet turnover to other sources or convert a comparator rank change into an OCT authoring task. No assigned concept can be deleted because a source entry leaves a selection.

## Independent evaluation

Use the [120-task clinical pilot](clinical-pilot.md) to measure missed meanings, retrieval, disagreement and time. At successive sizes, measure additional tasks supported per 100 person-hours by setting. Use new tasks and check case mix before comparing.

For illustration, a later paired evaluation of 1,000 tasks in each of six settings, with two assessors spending three minutes per attempt, would take 1,200 assessment hours. Auditing all of a hypothetical 10% high-risk subset of 20,000 acceptances and 10% of the remainder at five minutes each adds 317 hours. Running those two activities sequentially at the same total weekly capacity takes the central estimate to 21.0 months, or 25.5 months with a 20% reserve. This assumes equally available independent assessors. It excludes task writing, selection, expert searches, adjudication of study disputes and remediation. The example is a workload calculation. The clinical and statistical leads must agree the study size and decision criteria.
