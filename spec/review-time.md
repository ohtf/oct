<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# How long would review take?

Allow **about 182 person-hours for the first exercise**: 75 for the first 500 candidates, 37.5 for the separate 250, 46.1 for their evidence and possible duplicates, 9.75 for [commissioning six writers](#one-audited-round), 9.6 for 30 writing slots and first reviews, and 3.9 for [independent checks on the originals](#budget-for-original-records). No clinician has measured these rates for OCT. First establish whether any publisher can provide evidence covering whole fields. If all 750 candidates need individual evidence the same exercise could take 556 hours, even if the evidence can be obtained.

With up to 80 productive hours per week and the expanded independent review teams, the [combined illustration](#combined-illustration) for 20,000 meanings takes 25.2 months through integration if all can be adopted, 34.6 if a quarter need independent writing, or 58.3 for original work alone. At 30 extra minutes for individual evidence on every source row, the adoption example takes 68.7 months. No target size establishes useful coverage.

Use `plan` for adoption, `plan-mix` to size the work and `plan-round` for a [clean-room commission](clean-room.md) where every audit must finish before the panel starts. Add [`plan-checks`](#additional-checks) once for evidence, reconciliation and integrated review. Budget separately for [testing what clinicians can record](#independent-evaluation). A 120-task study would take about 81 person-hours on OCT alone or 108 across two systems.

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

Check the [candidate source terms and separately obtained Orphanet packs](pilot.md#orphanet-packs) first.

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

### What survives repeated checks?

Requiring a current identifier and identical wording to pass each source's selection at every date leaves **24,896 rows**. Checking the additional fields below leaves 24,849. At the assumed 75% yield that would supply at most 18,636 whole meanings. Without RxNorm, even a 100% yield would fall short of 20,000. No historical test establishes rights, authorship or clinical continuity.

```bash
python -m tools.pilot fetch history-supply
python -m tools.pilot history-supply
python -m tools.pilot plan-mix --source-rows 19014 --original-percent 0 --people 8
```

The [comparison](../tools/pilot/history_supply.py) verifies 51 files (1,754,456,908 bytes). It uses only the six sources to count supply. It reads the NHS files separately to compare spelling. Neither the [sample](pilot.md#record-the-first-500-reviews) nor its review forms change. See [source notices](pilot.md#source-notices) and the [NHS England data and limits](coverage.md).

| Source | Editions | Matching the original 2019 check | Selected with the same wording throughout | Also matching the stated fields | Additional fields |
| --- | ---: | ---: | ---: | ---: | --- |
| [DOID](pilot.md#trace-symp-and-doid-names) | 4 | 9,079 | 9,078 | 9,078 | None |
| [SYMP](pilot.md#trace-symp-and-doid-names) | 4 | 821 | 821 | 821 | None |
| [Orphanet](pilot.md#check-eight-orphanet-releases) | 8 | 4,892 | 4,836 | 4,810 | Status, flag, level and disorder type |
| [RxNorm](pilot.md#check-19-rxnorm-releases) | 19 | 6,100 | 5,851 | 5,835 | Type and atom identifier |
| [OBI](pilot.md#trace-the-investigations-sample) | 4 | 959 | 959 | 957 | Sorted term editor annotations, retaining repeats |
| [NCI Thesaurus](pilot.md#trace-the-investigations-sample) | 4 | 3,863 | 3,351 | 3,348 | Screened type |
| All | | 25,714 | 24,896 | 24,849 | |

The first count includes the separate 2019 RxNorm check. The original Orphanet and NCI comparisons did not apply the full selection rules to 2019. Requiring selection on every date can exclude both recent additions and long-standing meanings that changed in the interim. Compare names exactly within a source. Ignore file positions, changes to reference annotations and NCI concept events for these counts. Review [earlier third-party sources and events](pilot.md#trace-the-investigations-sample) independently.

| Required agreement | Rows | Distinct spellings | Yield for 20,000 | Extra input rows at 75% | Original meanings needed at 75% if the sources stop here |
| --- | ---: | ---: | ---: | ---: | ---: |
| Same wording throughout selection | 24,896 | 23,929 | 80.33% | 1,771 | 1,328 |
| Also matching the stated fields | 24,849 | 23,883 | 80.49% | 1,818 | 1,364 |
| As above, excluding `SCD` and `MIN` | 21,846 | 20,880 | 91.55% | 4,821 | 3,616 |
| Matching the stated fields without RxNorm | 19,014 | 18,050 | Impossible | 7,653 | 5,740 |

The last two columns are alternatives. At 75% yield, 19,014 rows imply at most 14,260 whole adopted meanings in the model. To supply the remaining 5,740 independently, the [mixed plan](#when-clinicians-write-original-descriptions) would require about 8,504 commissioned slots. This assumes all 14,260 would be useful and distinct. The count says nothing about which work needs commissioning.

### Do the remaining names match recorded wording?

The 20,000 identifiers selected by 2024-25 GP frequency represented [99.4987% of estimated additions](coverage.md) in 2025-26. Only **882** had a [normalised spelling](pilot.md#how-much-does-the-spelling-rule-change-the-result) in the six sources, or 740 when the spelling had to be unique on both sides. Matching the stated fields in every selected edition left 824 or 690 respectively. These comparisons use later GP text and 2026 source releases. Only the ranking comes from the earlier year.

| 2025-26 denominator | Six current sources | Matching the stated fields | Also requiring uniqueness on both sides |
| --- | ---: | ---: | ---: |
| All GP additions | 1.80354% | 1.72442% | 1.57623% |
| Within GP disorders | 33.36843% | 31.74297% | 27.04570% |
| Within GP findings | 2.74262% | 2.71494% | 2.60210% |
| Within GP observations | Below 0.1% | Below 0.01% | Below 0.01% |
| Within GP procedures | 0.094% | 0.093% | 0.062% |
| Coded A&E complaints | About 48% | About 48% | About 46% |
| Coded first diagnoses | 22.80688% | 21.50490% | 18.11958% |
| Coded secondary diagnoses | 28.94195% | 27.44796% | 23.15118% |

Both [A&E investigations and treatments](emergency.md) stayed below 1% throughout. Removing the 3,003 `SCD` and `MIN` rows from the 24,849 had little effect on measured spelling shares. Removing all 5,835 RxNorm rows from the 24,849 left 1.72374% across GP. The comparisons concern displays and exclude aliases. They cannot test medicine equivalence or whether a clinician could find an appropriate concept.

Check uniqueness against all 46,585 current candidates, and independently across either the entire GP file or all five emergency fields, before restricting by source evidence, group or rank. Count distinct identifiers on the recording side. Keep [missing emergency displays](emergency.md) in the coded denominator. The [tests](../tests/test_history_supply.py) cover alternative historical screens, ambiguity across fields and the difference between input rows and original work.

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). [Third-party rights and exclusions](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions) remain. No comparator wording or map is distributed.

**Courtesy of the U.S. National Library of Medicine.** RxNorm Current Prescribable Content, fixed December 2019 to December 2026 snapshots. These comparisons do not reflect the most current or accurate data available from NLM. No endorsement implied. Retain the [RxNorm statement and citation](pilot.md#articles-and-other-sources).

ORPHAcode.org: Data and tools to implement the Orphanet nomenclature of rare diseases. © INSERM 1999. Available on [www.orphacode.org](https://www.orphacode.org/). Annual data versions July 2019 to July 2026. Orphanet © 2019-2026. Accessed 22-23 December 2026. [Issuer terms](https://www.orphacode.org/legal-notice/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Selected preferred names, compared spelling and editorial fields, omitted other fields. The results of this AI-assisted analysis may not accurately reflect Orphanet/Orphadata data. Orphanet is not responsible for the quality of these outputs. See the [2019 exception](pilot.md#check-eight-orphanet-releases).

## When clinicians write original descriptions

What if 5,000 of the 20,000 meanings need [independent human authorship](authoring.md)? The central example then needs **5,370 person-hours** before administration or independent checks. `plan-mix` assumes continuous parallel production. Use it for quantities and staffing comparisons. Its elapsed times exclude commissioning and allow panels to work while others are still writing. Use [one audited round](#one-audited-round) instead for the proposed process.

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

### If no source qualifies

Set `--source-rows 0` to test the fallback without assuming any adopted content. Repeat with `--people 4`, `6`, `8` or `16`. Each person supplies 20 productive hours per week. The last column caps panel adjudication at five hours a week across the entire team. These are production months including setup, before independent checks.

```bash
python -m tools.pilot plan-mix --source-rows 0 --original-percent 0 --people 8 --target 5000
python -m tools.pilot plan-mix --source-rows 0 --original-percent 0 --people 8 --target 20000 --panel-adjudication-hours 5
```

| Original meanings | Writing / panel hours | Four people | Six | Eight | Sixteen | Eight with cap |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5,000 | 1,481 / 889 | 22.3 | 9.4 | 6.9 | 4.9 | 14.6 |
| 20,000 | 5,926 / 3,556 | 80.3 | 28.8 | 18.5 | 10.7 | 49.4 |

At four people, reserving three panel members leaves only one writer. At eight the split is five writers and three panel members. The larger target needs about 29,630 slots and 26,667 submissions. Production within 12 months would require at least six people for 5,000 or 15 for 20,000 with no adjudication cap. With zero adjudication capacity the assumed disputes block both plans. Compare hours as well as elapsed time: eight people at 20 hours supply twice the weekly time of the four-person adoption example.

## One audited round

The [commissioning procedure](clean-room.md) requires a separate commissioner, custodian and auditor. The panel waits for the last audit across all briefs. Start from whole slots and submissions, including withdrawals in the former. The [planner](../tools/pilot/round_time.py) reads no drafts, evidence or comparators.

```bash
python -m tools.pilot plan-round --slots 30 --submissions 27 --writers 6 --setup-months 0
python -m tools.pilot plan-round --slots 7408 --submissions 6667 --briefs 6 --writers 4 --panel-people 4 --hours-per-week 20
python -m tools.pilot plan-round --slots 7408 --submissions 6667 --briefs 6 --writers 4 --panel-people 4 \
  --adoption-rows 20000 --adoption-people 4 --hours-per-week 10
python -m tools.pilot plan-round --slots 29630 --submissions 26667 --briefs 6 --writers 4 --panel-people 4 --hours-per-week 20
```

Divide the slots as evenly as possible across briefs. A commission uses one brief, at most 1,000 slots and at most 125 slots per writer. A batch belongs to one commission and holds at most 500 slots. For each possible number of commissions for a brief, fill one batch in each before using second batches. Each second batch adds at most `min(500, 125 × writers − 500)` slots when the writer limit permits it. Across briefs choose the fewest commissions that fit the 100-batch joint review, then the fewest batches. Rotate writers slot by slot across commissions. Issue one packet per participating writer per commission. Check that the writers are qualified across the briefs. These are workload assumptions only.

For example, two writers can take only 250 slots at a time. The mixed example needs at least **30 commissions and 30 batches** with that roster. Five writers can take 625 at a time. For 29,630 slots spread over six briefs they need 48 commissions and 96 batches. Four writers would need 60 commissions but only 60 batches. More than 100 batches or 10,000 pairs would need a new agreement on how to check the entire round. Never discard neighbours or silently divide a review to fit.

### Unmeasured administrative time

| Stage, in order | Who works | Assumed minutes |
| --- | --- | ---: |
| Fix boundary and exclusions | Auditor | 30 per commission |
| Disclose interests and previous exposure | Three leads in parallel, then writers in parallel | 10 per participant per commission |
| Develop common brief | Commissioner | 60 per distinct brief |
| Inspect packet | Commissioner | 5 per packet |
| Approve issue | Commissioner, auditor, then custodian | 10 each per commission |
| Provision workspace and hand over | Custodian | 15 per packet |
| Write, including withdrawals | Writers in parallel | 12 per slot, separate from administration |
| Account for return | Writers in parallel | 10 per packet |
| Review access and close | Custodian | 20 per packet |
| Reconcile and sign closing audit | Auditor | 30 per commission plus 1 per slot |
| Check joint register | Custodian | 15 per round |

The first 30 slots give six packets, 9.75 hours of administration, six hours of writing and 3.6 hours of panel work. Time administration in `effort.tsv` and add the work recorded separately after the returns were frozen. Compare their sum with `commission_person_hours` in `plan-round`. The same field in `draft-review` sums only the recorded forms. Vary all administrative rates with `--administration-percent` or change individual rates. This does not change writing, first assessments or subsequent checks. The [tests](../tests/test_round_time.py) include reconciliation against two disposable commissions.

For each stage use the busiest person's hours divided by productive hours per week. Finish all the work in one stage before the next. For each submission assign the two panel roles and any adjudication to three successive people in rotation, moving one place each time. Finish both reviews before starting disputes and use the expected dispute rate on each person's allocation. The optional adoption team uses its own rotation in parallel with the entire original process. Take the longer route and add setup once. `people_reserved` counts everyone, including idle rosters. `weekly_hours_upper_bound` allows all of adoption alongside the largest active original roster. This schedule assumes qualified people available when needed, no extra specialist limits, no incidents and no waiting.

| Illustrative work | Commissions / batches / packets | Administration hours | Weeks to last audit and register | Weeks through panel | Parallel adoption weeks |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5,000 original, four writers and four panel members, 20 hours each | 18 / 18 / 72 | 237.7 | 29.21 | 40.32 | 0 |
| 15,000 adopted and 5,000 original, four in each team, 10 hours each | 18 / 18 / 72 | 237.7 | 58.41 | 80.64 | 75.00 |
| 20,000 original, four writers and four panel members, 20 hours each | 60 / 60 / 240 | 860.1 | 113.08 | 157.53 | 0 |

Use the same hours per person for the three leads. With four writers and four panel members, original work alone reserves 11 people. The mixed example reserves 15. Both use at most 80 productive hours a week. A single auditor accounts for about 524 hours of closing work in the last row. Test this assumption and confirm that large commissions can be closed safely before scaling. The times exclude the [later checks](#additional-checks), study and ongoing maintenance.

## Additional checks

The [R1 and R12 calculation](../tools/pilot/check_time.py) budgets work outside the production estimates. Keep the hours separate when timing actual reviews. Count work on a rejected or held row. Exclude waiting, negotiation, remediation and repeat assessments unless explicitly budgeted. A forecast cannot lift the [content hold](contributions.md#current-enforcement).

```bash
python -m tools.pilot plan-checks --evidence 500 4 4 0 --evidence 250 2 2 1 --pairs 53
python -m tools.pilot plan-checks --evidence 20854 4 70 0 --evidence 5813 2 10 9 --pairs 1307 --revision 20000 1 1
```

These commands need no downloads. Supply `--evidence ROWS FIELDS SCOPES EXCEPTIONS` once per disjoint pool. Count a field once per source release, field and language, then count its appearances across review batches as scopes. Count rows requiring individual evidence once each, including where several earlier releases flag the same wording. `--pairs` counts distinct unordered pairs across both pools.

| Additional job | Assumed minutes | How often |
| --- | ---: | --- |
| Obtain and check authorship and rights statements | 120 | Each distinct field |
| Confirm their scope against a batch | 15 | Each field in each batch |
| Check and record applicability | 2 | Every candidate |
| Obtain individual evidence | 30 | Each exception, on top of the row check |
| Verify an original brief | 60 | Each distinct brief |
| Check scope, roster, slots and withdrawals | 15 | Each writing batch |
| Authenticate writer and panel records | 5 | Each submission, including holds and exclusions |
| Compare a possible duplicate independently | 3 per person | Two people per pair in either review |
| Resolve a disagreement | 10 | A third person on 20% of pairs |
| Prepare the integrated revision | 15 | Each integrated commit |
| Review rights and credits | 2 | Every affected concept per commit |
| Review the integrated wording | 3 | Every affected language of every affected concept per commit |

For `--revision CONCEPTS LANGUAGES ROUNDS`, group concepts with the same number of affected languages and rounds. Repeat the argument for a different group. Include languages removed or omitted during integration. A [revision](contributions.md#rehearse-review-of-the-integrated-revision) takes at most 10,000 checks, so a batch can include at most `floor(10000 / (1 + LANGUAGES))` concepts. Use `--batch-concepts` to impose a smaller limit. Count the first commit as one round. A changed commit needs a fresh round for the entire affected batch. The model assumes each batch fits the file and byte limits too. Check those separately.

### Budget for original records

Use `--originals SLOTS SUBMISSIONS BATCHES BRIEFS PAIRS` once for the [independent round](authoring.md#compare-completed-batches). Take `commissioned`, `submitted`, `batches`, `evidence_checks.brief` and `pairs` from `draft-review prepare` or enter explicit assumptions. There is no need to share drafts or responses with the planner. Include all slots, even withdrawals. A withdrawal counts towards batch size and has no submission check. Count each pair involving a draft once, whether the neighbour is another draft, an OCT concept or a source candidate. Keep source-to-source pairs in `--pairs` or use `--queues` to count them. Never infer the number of duplicate meanings from a pair count.

```bash
python -m tools.pilot plan-checks --evidence 500 4 4 0 --evidence 250 2 2 1 --pairs 53 --originals 30 27 1 1 3
python -m tools.pilot plan-checks --originals 7408 6667 18 6 667 --revision 5000 1 1
python -m tools.pilot plan-checks --originals 29630 26667 60 6 2667 --revision 20000 1 1 \
  --evidence-people 4 --pair-panels 2 --rights-people 2 --clinicians 3
```

For illustration, round the expected slots and submissions up separately. Use one brief in the pilot, then one per setting across six settings, three batches per setting for 5,000 originals and ten for 20,000 with four writers. Assume one pair for every ten submissions, rounded up. **No original pair rate has been measured.** The first 27 submissions would add 3.5 hours for the records and 24 minutes for three pairs. Zero to nine pairs would give 181.4 to 182.6 hours for the whole exercise including commissioning. Compare the measured `additional_person_hours` from `draft-review check` with the allowance for records and pairs.

Keep within 500 slots per batch, 100 batches and 10,000 pairs involving a draft. Above those limits, stop and agree how to preserve cross-batch checks. The planner checks whether totals could fit. The custodian still has to check the distribution across batches and identify every neighbour.

### Recount from the original samples

With the [two samples](pilot.md#reproduce-the-harvest) and [investigations history](pilot.md#trace-the-investigations-sample) available locally, repeat the examples without supplying the counts. The second uses the expanded roster below.

```bash
python -m tools.pilot plan-checks --queues first-review investigations-2026
python -m tools.pilot plan-checks --queues first-review investigations-2026 --rows 20854 5813 --revision 20000 1 1 \
  --evidence-people 4 --pair-panels 2 --rights-people 2 --clinicians 3
```

`--queues` rechecks the source selections, manifests, candidates and trace lists. `original_queues_sha256` covers the six original files, including relative paths. Save the arguments and tool revision alongside it. The command reads no clinical responses, creates no additional queue and uses no comparator information. Omit `--rows` for the original samples alone. Supply **cumulative totals** to extend each draw in memory, continuing the rotation across sources in SHA-256 order within each source. Keep the original batches intact. Allow at most 1,000 further rows per [evidence batch](pilot.md#check-authorship-and-rights-against-the-sample).

The table uses the six English fields, with four in the first pool and two in investigations. Count [all pairs in every group touched](pilot.md#check-duplicate-candidates-across-samples) across both complete pools, including unsampled neighbours. Recount from scratch at each size. Do not scale up the 53 sampled pairs or add the rows of the table together.

| Scenario | Initial / investigations rows | Batches | Field appearances | Individual checks | Pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original samples | 500 / 250 | 1 / 1 | 4 / 2 | 1 | 53 |
| 5,000 adopted | 5,000 / 1,667 | 6 / 3 | 23 / 6 | 2 | 443 |
| 15,000 adopted plus 5,000 original | 15,000 / 5,000 | 16 / 6 | 53 / 9 | 9 | 1,124 |
| 20,000 adopted | 20,854 / 5,813 | 22 / 7 | 70 / 10 | 9 | 1,307 |
| All candidates inspected | 40,772 / 5,813 | 42 / 7 | 101 / 10 | 9 | 1,311 |

The splits are examples at 75% assumed yield, except the last row which tests the cost of inspecting everything. They do not estimate a combined yield. The 26,667-row example includes 6,821 RxNorm rows despite the [open rights question](queries.md#population-and-provenance-q-pop-). The only individual cases counted here are earlier NCI annotations for the exact wording. No field-wide attestation has been verified. If every candidate needed the extra 30 minutes, the 26,667-row example would take **16,096 additional person-hours** instead of 2,767. Failure to obtain evidence could stop adoption altogether.

### How many independent reviewers?

The default reserves one evidence reviewer, one panel of two pair reviewers and an adjudicator, a custodian, one rights reviewer and one clinician for the integrated revision. The expanded example reserves four evidence reviewers, two panels, one custodian, two rights reviewers and three clinicians. These are seven and 16 additional people respectively across the programme, or four and ten without a revision. Keep these roles separate from production and evaluation. Check each person's language and subject expertise.

Budget the source evidence jobs in order, followed by any original briefs, batches and submissions. Use the same independent evidence team for both routes. Give the pair panels the source pairs and then the pairs involving drafts in separate rounds. Within each round conduct the two reviews in parallel followed by adjudication. For each integrated commit, allow preparation followed by parallel rights and clinical reviews. Divide whole jobs evenly within each roster and apply the expected dispute rate to each panel's allocation. Keep an adjudicator available even at zero expected disputes when there are pairs. At each stage take the longer of the busiest person's hours divided by 20 and the total hours divided by 80. Sum the working weeks. `pooled_weeks_at_total_cap` ignores the individual limits. Use `--help` to vary rates and capacity. See [tests against the actual forms](../tests/test_check_time.py).

| Scenario | Evidence hours | Pair hours | Integrated review hours | All extra hours | Default weeks | Expanded weeks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Source samples alone | 39.0 | 7.1 | 0 | 46.1 | 2.17 | 0.68 |
| Source samples plus 30 writing slots | 42.5 | 7.5 | 0 | 50.0 | 2.36 | 0.78 |
| 5,000 adopted | 242.5 | 59.1 | 416.9 | 718.5 | 26.48 | 9.25 |
| 5,000 original | 566.1 | 88.9 | 416.9 | 1,071.9 | 43.60 | 13.72 |
| 15,000 adopted plus 5,000 original | 1,264.8 | 238.8 | 1,667.7 | 3,171.2 | 120.75 | 40.53 |
| 20,000 adopted | 925.4 | 174.3 | 1,667.7 | 2,767.3 | 101.77 | 35.25 |
| 20,000 original | 2,243.3 | 355.6 | 1,667.7 | 4,266.5 | 173.33 | 54.51 |
| All candidates inspected, 20,000 integrated | 1,597.1 | 174.8 | 1,667.7 | 3,439.6 | 135.37 | 43.65 |

Totals use unrounded hours. Assume one language, one round and the maximum integrated batch size. For the mixed example use `--queues first-review investigations-2026 --rows 15000 5000 --originals 7408 6667 18 6 667 --revision 20000 1 1`. The 667 assumed pairs involving drafts are additional to the 1,124 counted source pairs. The screen cannot detect all duplicate meanings. Cost any further work separately.

With 20,000 originals and the expanded roster, zero pairs would give 48.95 weeks of checks and 10,000 pairs would give 69.78. Doubling `--submission-minutes` from 5 to 10 with the assumed 2,667 pairs gives 82.29 weeks and adds 2,222 hours. Measure the time needed to verify the declarations early.

For 20,000 adopted meanings in four batches, a second round throughout raises additional work to 4,435 hours. Two languages with one round give 3,768 hours, nine give 10,771, before any translation work. Limiting single-language batches to 100 concepts gives 2,816 hours. Doubling the per-row evidence time alone gives 3,656 hours.

## Replace assumptions with timed evidence

The two [samples](pilot.md) deliberately oversample small sources. Check `review` for missing assessments, holds, unresolved disputes, active time, rework and delay. `plan QUEUE` rechecks the original source files, queue and returned forms. `review.projected_full_pool` in its output stays `null` until every source is sampled and all rows have a disposition. The first 500 and the separate 250 were still pending on 23 December 2026.

Time the [separate authorship and rights checks](pilot.md#check-authorship-and-rights-against-the-sample) in addition to these estimates. `additional_person_hours` includes active time and rework, excluding waiting. A single statement may cover many rows. Separate the time to obtain and assess the statement from the cost of checking each row for exceptions. Do not count an hour again if it is already in a clinical review.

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

NHS Business Services Authority. NHS Business Services Authority Open Data, England, [October 2021 to October 2025](settings.md#medicines-sources), accessed 23 December 2026. [Prescription Cost Analysis (PCA) Monthly Administrative Data](https://opendata.nhsbsa.net/dataset/prescription-cost-analysis-pca-monthly-data), NHSBSA Copyright 2021-2026. [Provisional Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/secondary-care-medicines-data-indicative-price) and [Finalised Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/finalised-secondary-care-medicines-data-scmd-with-indicative-price). Third-party rights remain with their owners. This AI-assisted analysis uses NHSBSA data and has not been reviewed or approved by NHSBSA. See the [notification request](publication.md#nhsbsa).

The [NCI Thesaurus comparison](pilot.md#trace-the-investigations-sample) illustrates what a release comparison can miss. Between 29 December 2025 and 30 November 2026, checking entries, exits and renamed identifiers would give 155 checks. Including the 160 unchanged names and types with later `modify` events gives 315 distinct checks. At ten minutes each that would take 52.5 hours instead of 25.8. This covers just the screened selection and the specified interval. An event can concern an unrelated field.

## Independent evaluation

Use the [120-task clinical pilot](clinical-pilot.md) to measure missed meanings, retrieval, disagreement and time. At successive sizes, measure additional tasks supported per 100 person-hours by setting. Use new tasks and check case mix before comparing.

```bash
python -m tools.pilot plan-study
python -m tools.pilot plan-study --paired
python -m tools.pilot plan-study --paired --panels 6 --blocks 50
python -m tools.pilot plan-study --paired --panels 6 --blocks 50 --operator-pairs 10 --total-hours-per-week 160
```

The [study calculation](../tools/pilot/study_time.py) uses assumptions alone. It reads no terminology, permissions or study files. One block uses the proposed pilot design, with 16 answerable tasks and four controls in each of six settings. Every additional block assumes fresh tasks. The live forms support one block only. The planning option `--paired` grants no comparator access.

| Work per 120 tasks | Assumption | OCT only, hours | Paired, hours |
| --- | --- | ---: | ---: |
| Fictional task writing | 15 min each including rework and time spent on discarded drafts | 30 | 30 |
| Two independent rubric reviews | 5 min each | 20 | 20 |
| Third reviewer on disputed rubrics | 20% of tasks at 10 min | 4 | 4 |
| Timed attempts including controls | 90 seconds per system | 3 | 6 |
| Independent expert searches | 5 min per answerable task per system | 8 | 16 |
| Two masked assessments | 3 min each per attempt, even for non-selections | 12 | 24 |
| Disputed assessments | 20% of attempts at 10 min | 4 | 8 |
| **Total** | | **81** | **108** |

Doubling the writing time raises the paired estimate to 138 hours. Doubling expert search time alone gives 124 hours. Moving both dispute rates from 20% to zero gives 96 hours, or to 40% gives 120 hours. Only the operator's 90 seconds is a protocol limit. Compare with `person_seconds` by role from the [study output](clinical-pilot.md#interpret-the-results), adding abandoned work separately where the forms omit it. Keep time for recruitment, training, custody, masking, investigation of severe flags and retesting separate.

### Staffing a comparison

Reserve two operators per setting. Each panel needs one author, two independent rubric reviewers and a rubric adjudicator. On OCT alone it also needs two assessors, an expert and an adjudicator. A paired comparison doubles those last four roles, so nobody judges both responses to a task. This reserves 20 people for the OCT pilot or 24 for the paired pilot, with one panel covering all settings. These counts allow for disputes even if none occur. They exclude administrative staff. The same people cannot supply the terminology for the study.

One panel assumes people competent across all settings. Test panels covering six, three, two or one setting each with `--panels 1`, `2`, `3` or `6`. The custodian would divide each packet by setting, keeping the two responses to a task apart. Use `--operator-pairs` to divide whole blocks evenly across more operator pairs per setting. This changes who does the work. It does not add attempts.

Budget six consecutive stages: writing, both rubric reviews in parallel, rubric disputes, timed selection, both assessments alongside independent expert searches, then assessment disputes. With even allocations, take the longer of each stage's total hours divided by the funded weekly hours and its largest individual workload divided by the hours available to that person each week. Sum those durations. The defaults are 80 funded hours a week for all active participants together, up to 20 per person and 46 working weeks a year. Assume continuous availability with no delays. The separate concentration scenario puts as many disputed rows as possible on one person in each dispute stage, limited by their packet size. All these times are illustrative.

| Paired design | People reserved | Pilot working weeks | Working weeks for 6,000 tasks | Of which after rubric agreement | If disputes concentrate, total weeks |
| --- | ---: | ---: | ---: | ---: | ---: |
| One panel | 24 | 2.98 | 148.75 | 38.75 | 158.75 |
| Two panels | 36 | 1.78 | 88.75 | 33.75 | 108.75 |
| Three panels | 48 | 1.49 | 74.58 | 33.75 | 92.92 |
| One per setting | 84 | 1.35 | 67.50 | 33.75 | 76.67 |

The [tests](../tests/test_study_time.py) compare every role's hours and roster against synthetic assessments and independent searches in the study software. Actual timings and recruitment may change which stage takes longest.

### What the 21-month illustration leaves out

For a hypothetical later study, 50 blocks give 1,000 tasks per setting, including 200 controls. The two masked assessments per attempt account for **1,200 of 5,400 person-hours** in paired mode. Auditing all of a hypothetical 10% high-risk subset of 20,000 acceptances and 10% of the rest at five minutes each adds 317 hours. Adding assessment and audit alone to the central adoption case gives the `plan` illustration of 21.0 months, or 25.5 months with a 20% reserve.

With six panels and all work in the table, a sequential schedule gives **34.7 months**: three months of setup, 50 working weeks for adoption, 3.96 for audit and 67.5 for the later study. With just one panel it gives 55.9 months. If six panels can prepare the tasks and rubrics independently during production with separate funding, only 33.75 study weeks remain after audit, giving 25.9 months. All three examples use 80 hours a week per funded activity, no reserve and no additional delay. The pilot, source evidence work, integration checks and any remedies are additional.

The clinical and statistical leads must agree scope, sample size and decision criteria. At 5% discordance, one [illustration with clustered tasks](clinical-pilot.md#how-disagreement-and-clustering-change-the-budget) requires 75 blocks instead of 50. With six panels, `plan-study --paired --panels 6 --blocks 75` gives 8,100 study hours, taking the sequential adoption, audit and study schedule to 43.5 months. Recruiting sufficiently diverse participants may require a larger roster.

### Combined illustration

Add the [additional checks](#additional-checks) once, allowing evidence and reconciliation before integration. Start with three months of setup and convert productive weeks to months at 46 weeks per year. Use four people at 20 productive hours each for adoption alone. For mixed and original work use the rosters and sequence in [one audited round](#one-audited-round). Each route uses at most 80 productive hours a week, followed by the seven or 16 people reserved for independent checks. Keep the later independent content audit separate from commissioning audits and per-commit reviews.

| Cumulative work | Default check roster, months | Expanded check roster, months |
| --- | ---: | ---: |
| 5,000 adopted, including checks, before audit or study | 13.2 | 8.7 |
| 5,000 original, including checks, before content audit or study | 24.9 | 17.1 |
| 20,000 adopted, including checks, before audit or study | 42.6 | 25.2 |
| 15,000 adopted plus 5,000 original, including checks, before content audit or study | 55.5 | 34.6 |
| 20,000 original, including checks, before content audit or study | 89.3 | 58.3 |
| 20,000 adopted, audit and 6,000 paired tasks, sequential | 61.2 | 43.9 |
| Same, with separately funded parallel study preparation | 52.4 | 35.1 |
| 20,000 adopted, audit and 9,000 paired tasks, sequential | 70.0 | 52.7 |

Halving and doubling administration gives 15.7 to 19.9 months for 5,000 originals, 33.1 to 40.2 months for the mixed case and 53.2 to 68.5 months for 20,000 originals, with expanded checks. These are sensitivity tests. With only two writers, three panel members and three adoption staff at ten hours each, use 30 batches for 5,000 originals in both commands. The mixed case then takes 46.6 months. For 20,000 originals with five writers and three panel members at ten hours each, use 96 batches, giving 98.8 months.

With up to 160 hours a week for production, giving each of the mixed team 20 hours shortens 34.6 months to 24.1. Using eight writers and eight panel members at 20 hours with the three leads shortens the 20,000 original case to 42.1 months. The latter requires 30 commissions and 60 batches. Keep expanded checks at 80 hours in both cases.

If every source row needs 30 extra minutes of individual evidence, the expanded adoption cases rise to 19.5 months for 5,000 and 68.7 for 20,000. The mixed case at 80 hours rises to 67.2 months. For this test set `EXCEPTIONS` equal to `ROWS` in both `--evidence` arguments. The time saving from adoption depends heavily on usable field-wide evidence. No observed yields or verified field-wide statements justify a choice on timing alone.

The 6,000-task case uses 4,000 production hours, 2,767 additional hours, 317 audit hours and 5,400 study hours. It assumes six study panels. Preparation can overlap only if the study team works independently on an agreed scope with separate resources. Allow for the pilot, permissions, waiting, changes to scope, repeat work and safety review. If samples contribute to production, count their hours once.
