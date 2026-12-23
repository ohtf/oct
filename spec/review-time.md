<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# How long would review take?

The central scenario needs **75 person-hours to review 500 candidates**. With four people each working 20 productive hours a week, it takes 6.3 months to reach 5,000 accepted meanings and 16.0 months to reach 20,000, including three months for preparation. A five-hour weekly limit on adjudication extends the latter to **49.4 months**. No OCT clinical review has measured these rates. No target size establishes useful coverage.

These figures assume adoption from existing sources. [Commissioning a quarter of the meanings](#when-clinicians-write-original-descriptions) would require eight people at the same hours per person to keep that pace under the separate-team assumptions below.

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

## When clinicians write original descriptions

What if 5,000 of the 20,000 meanings need [independent human authorship](authoring.md)? The central example then needs **5,370 person-hours**. With seven people the writing takes longest, giving 22.3 months including setup. With eight, the second writer brings this down to 16.0 months. Sharing the original 80 hours a week between eight people at ten hours each would take 29.1 months.

```bash
python -m tools.pilot plan-mix --people 8
python -m tools.pilot plan-mix --target 5000 --original-percent 25 --people 8
python -m tools.pilot plan-mix --original-percent 0 --source-rows 25492 --people 8
python -m tools.pilot plan-mix --original-percent 25 --people 8 --within-months 12 --adoption-adjudication-hours 5
```

The [calculation](../tools/pilot/mix.py) uses assumptions only. It reads no private submissions. The three rosters stay separate throughout:

1. **Adoption** uses the existing scenario: two independent assessments and access to a third person for disagreements. At least three people when this route is used.
2. **Writers** work independently of the sources, reviewers and evaluation. Allow an illustrative 12 minutes per commissioned slot, including time spent on withdrawals and rework. Assume 10% withdrawn. At least one writer for any original work.
3. **Panel** members independently assess each submitted original twice, at three minutes per reviewer. A third person resolves 20% of submissions at ten minutes each. Assume 75% of submissions eventually yield distinct accepted meanings. At least three people, who may rotate roles between drafts. Keep evaluation staff separate.

| Original share of 20,000 | Total person-hours | Adoption / writers / panel, eight people | Months with eight | Minimum people within 12 months |
| ---: | ---: | --- | ---: | ---: |
| 0% | 4,000 | 8 / 0 / 0 | 9.5 | 6 |
| 25% | 5,370 | 3 / 2 / 3 | 16.0 | 11 |
| 50% | 6,741 | 3 / 2 / 3 | 22.3 | 11 |
| 75% | 8,111 | 3 / 2 / 3 | 32.0 | 14 |
| 100% | 9,481 | 0 / 5 / 3 | 18.5 | 15 |

The jump at 100% occurs because the entire adoption team can then be dropped and three additional writers recruited. The 100% case takes more total work. The model fixes the mix before scheduling. Choose what needs writing from independent clinical evidence. No percentage in the table was measured.

For 25%, divide 5,000 by 0.75 for about 6,667 submissions and again by 0.90 for about 7,407 commissioned slots. Expected effort is 1,481 writer hours, 667 hours across two reviewers and 222 panel adjudication hours. The other 15,000 meanings require 20,000 adoption candidates and 3,000 hours including 667 for adjudication. The model uses fractional expected counts. An actual commissioning plan needs whole slots and contingency. For 5,000 meanings at the same mix, allow 1,343 person-hours, or 6.3 months with eight people.

Set `--original-percent` to the minimum required share, rounded up to a whole meaning. Repeat to compare mixes. If `--source-rows` is supplied, cap the adopted count at the available rows times the assumed yield, rounded down. Fill any remaining shortfall with original work. For example, 25,492 potential rows without RxNorm at 75% yield could supply 19,119 meanings. Even with a zero minimum original share this would leave **881 original meanings**, about 1,305 commissioned slots. Zero available rows forces all work down the original route. Neither a licence nor a count of source rows shows how much of the intended scope is available.

Use `--scenario` to vary adoption assumptions and the panel's reviewer and dispute minutes together. Vary `--minutes-per-slot`, `--withdrawal-percent` and `--original-yield` separately. At 25% original and eight people, six minutes per slot gives 12.8 months and 24 minutes gives 22.3 months. Reserving 20% of capacity with the default 12 minutes gives 19.3 months. Limiting the adoption team's adjudication to five hours a week without a reserve gives 37.8 months, even with enough writers.

### How staffing affects elapsed time

The default is four people, 20 hours per person per week, 46 weeks per year, three months of setup and no reserve. Fewer than seven people cannot staff both routes under this rule. The output gives `null` for unavailable schedules. Increase `--people` or change hours or scope explicitly. It would be possible to design different arrangements with different safeguards. The [independence requirements](authoring.md) need human agreement.

Allocate the minimum team sizes, then each spare person to the team with the most remaining hours per person. To shorten that longest duration, any better allocation must give that team at least one more person. Repeat until all people are allocated. Teams work in parallel, assuming a steady flow of batches and no handover delays. Apply separate weekly adjudication caps (`--adoption-adjudication-hours`, `--panel-adjudication-hours`) inside the two review teams. The longest of the team times and the two required adjudication times determines the schedule. Zero capacity blocks a route with disputes. The [tests](../tests/test_mix.py) compare this calculation with every small staffing split.

For `--within-months`, subtract setup, convert to working weeks and calculate how many people each team needs, rounding up and respecting the role minima. At 25% original, finishing within 12 months would need at least five people for adoption, three writers and three panel members, including about 19.3 and 6.4 weekly adjudication hours in the respective review teams. If an adjudication cap precludes that pace, the minimum staffing result is `null`. More general reviewers alone cannot fix the delay. Recruitment, handover, unresolved rights, cross-team reconciliation beyond the assumed effort and [independent evaluation](#independent-evaluation) can all extend the timetable.

Test the model on the first 30 commissioned slots. Under these assumptions they would need six writing hours and a further 3.6 panel hours for 27 submissions, including disputes. Time that separately from the 75 hours for 500 adoption candidates, 37.5 hours for the separate 250 and any extra work to [reconcile the 53 pairs](pilot.md#check-duplicate-candidates-across-samples). No one has yet measured these rates.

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

Across [four settings](settings.md#what-if-every-assignment-is-permanent), the latest annual 20,000 gained 1,161 identifiers. Of those, 263 returned after an absence and 898 were first selections, including 121 absent from every earlier ranking file. Record first selections, returns, withdrawals and actual clinical changes separately when timing maintenance.

The [NCI Thesaurus comparison](pilot.md#trace-the-investigations-sample) illustrates what a release comparison can miss. Between 29 December 2025 and 30 November 2026, checking entries, exits and renamed identifiers would give 155 checks. Including the 160 unchanged names and types with later `modify` events gives 315 distinct checks. At ten minutes each that would take 52.5 hours instead of 25.8. This covers just the screened selection and the specified interval. An event can concern an unrelated field.

## Independent evaluation

Use the [120-task clinical pilot](clinical-pilot.md) to measure missed meanings, retrieval, disagreement and time. At successive sizes, measure additional tasks supported per 100 person-hours by setting. Use new tasks and check case mix before comparing.

For illustration, a later paired evaluation of 1,000 tasks in each of six settings, with two assessors spending three minutes per attempt, would take 1,200 assessment hours. Auditing all of a hypothetical 10% high-risk subset of 20,000 acceptances and 10% of the remainder at five minutes each adds 317 hours. Running those two activities sequentially at the same total weekly capacity takes the central estimate to 21.0 months, or 25.5 months with a 20% reserve. This assumes equally available independent assessors. It excludes task writing, selection, expert searches, adjudication of study disputes and remediation. The example is a workload calculation. The clinical and statistical leads must agree the study size and decision criteria.
