<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Can clinicians record the intended meaning?

The [frequency experiment](coverage.md) sizes a candidate core. This proposed R1 study tests what a clinician can record on an unfamiliar task in 90 seconds. It separates a failed search from a meaning that expert reviewers cannot find. No clinical study has run. The [safety record](../SAFETY.md) requires human review before one starts.

Use the [staffing estimate](review-time.md#independent-evaluation) to budget for the people who write and agree the tasks as well as those who select, assess, search and settle disputes.

## Agree the protocol before allocating tasks

1. Commission 120 fictional tasks from clinicians working independently of both vocabularies. Keep patient data out. Use six settings: general practice, emergency care, inpatient discharge, community and mental health, laboratory reporting and medicines. In each setting prepare 16 answerable tasks, including rare work and high-consequence omissions, and four deliberately underspecified controls for which the correct action is to abstain. Select tasks without access to comparator rankings. Define the role of structured fields, including units, subject, uncertainty and timing.
2. Have two clinicians independent of the writers agree each task's required distinctions, scoring rubric and potential severity. Use a third clinician for disputes. Pre-register the protocol, inclusion rules, agreed training, time limit, stopping rules and analysis. Reserve different task authors, sites, task families and dates for subsequent validation. Record who contributed from each UK nation. No claim extends to untested populations.
3. Freeze a manifest for each system. Include release files, dependencies, effective dates, language, browser version, search configuration and file checksums. A paired comparison needs an authorised evaluator, documented permission and an appropriate UK edition with the necessary extensions. See [comparator restrictions](snomed-convergence.md). Without them, run OCT alone and make no comparison.
4. Agree study governance, reviewer independence, escalation, disclosure and secure retention with the responsible clinical and information governance leads. Use separate custody of task text, rubric, system content, responses and pseudonym registers. Only the authorised team should see comparator data. No individual answers, missing comparator entries, mappings or task-level pairs may enter authoring.

Within the combined community and mental health setting, include work from both services. Check [values and units on the same activity](community.md) and distinguish [presenting complaints from diagnoses](mental-health.md). A single result for this setting cannot establish performance in each service.

## Run locally

The custodian runs each stage once under `.private/pilot/`. That directory is ignored by Git. It provides no encryption or access control. Use a dedicated approved workspace. The tool accepts metadata, elapsed times and judgements only. Keep original material elsewhere. It cannot verify permission, authenticate people, read evidence, time operators or guarantee blinding.

```bash
python -m tools.pilot study init study-1
# Complete the three input files, then:
python -m tools.pilot study allocate study-1
# Collect all timed attempts, then:
python -m tools.pilot study blind study-1
# Collect both assessments and the independent expert searches, then:
python -m tools.pilot study adjudicate study-1
# Complete any disputed rows before calculating results:
python -m tools.pilot study score study-1
```

Use `init study-1 --paired` only in the authorised environment. The default allocates 120 attempts on OCT. Paired mode allocates 240, one on each system for every task, with a different operator for each attempt. The two operators in each setting receive equal numbers of answerable tasks and controls on each system. No operator sees a task twice. The allocation and task order are randomised. Give operators equivalent training and avoid discussion between sessions.

Use new forms for each study. The earlier rehearsal forms lack task preparation times and used common tokens for different roles. Keep any earlier rehearsals separate. Use disjoint rosters for task authors, the two rubric panels, rubric adjudicators, operators, each assessment packet, each expert team and each adjudication packet. Check identities, qualifications and independence from terminology contributors outside the software.

### Input files

Use UTF-8 tab-separated files. Keep the headers, keys, row order and prefilled fields. Use stable aliases of 2-32 lower-case letters, digits or hyphens starting with a letter. No names, free text or credentials. Use lower-case SHA-256 in hexadecimal over exact archived bytes. The custodian verifies these hashes against the originals. Do not use a hash as a way of anonymising clinical text.

| File | Complete before allocation |
| --- | --- |
| `design.tsv` | Hash the signed study protocol and the OCT snapshot manifest. In paired mode supply the comparator manifest and permission document hashes. Leave the last two fields empty otherwise. |
| `operators.tsv` | Give each setting two different operator aliases. Keep operators separate from task authors and assessors. |
| `tasks.tsv` | Supply author, site and family aliases, nation (`England`, `Scotland`, `Wales`, `NI`), `rare` and `high_risk` (`yes` or `no`). Include at least one rare and one high-risk answerable task per setting. Record the task and rubric checks below. |

Hash each unique operator prompt alone (`task_sha256`). For `rubric_sha256` hash the separate signed record of the agreed rubric, including the task digest, review decisions and any resolution. Use distinct documents across the design and task records. Check for near duplicates and common families manually. The custodian must confirm agreement before allocation. A digest cannot establish it.

Record the two rubric reviewers (`rubric_a`, `rubric_b`) and `rubric_dispute` (`yes` or `no`). Only a dispute needs a `rubric_adjudicator`. For each of these people and the `author` record active time including revisions in the corresponding `_seconds` column. Use positive whole seconds. Leave both adjudicator fields empty if the first two reviewers agreed. Record the cost of abandoned prompts separately.

### Timed selection and assessment

1. Distribute each operator's own file from `allocation/` and their assigned prompts only. File suffixes `-1` and `-2` refer to the first and second operators respectively. Keep the master files private. For each attempt record `selected`, `abstained` or `timeout`. Supply whole seconds from 1 to 90, using 90 for a timeout. Only `selected` requires `answer_sha256`, covering the recorded answer. No retrospective corrections. Preserve missed tasks. A timeout is a failed attempt, including on a control.
2. `blind` creates independently shuffled packets. Use `grading/private-key.tsv` to prepare each packet locally. Each row links a packet name and opaque token to an attempt and task. Tokens differ between packets. Include the prompt, agreed rubric and permitted answer content with identifiers, operator, system, timing and other clues removed where possible. Include the action for a non-selection. Keep the key, hashes, expert results and other assessments from the assessors. Do not transfer answer content outside the authorised environment.
3. Independently grade every selection `exact_single`, `exact_composed`, `broader`, `narrower`, `related`, `ambiguous` or `wrong`. No selection on an underspecified control is exact. For a non-selection give its actual action, `timeout` or `abstained`. Grade the potential consequences of errors **and omissions** (`none`, `minor`, `moderate`, `severe`). Record suspected unblinding (`yes` or `no`), assessor alias and active seconds on every row.
4. A separate expert searches each system for every answerable task without the time limit or knowledge of the operator's answer. Record `single`, `composed`, `absent` or `uncertain`, expert alias and active seconds. An expert cannot prove absence by failing to find something. Resolve any conflict between exact timed selection and expert absence before analysis.
5. `adjudicate` creates fresh masked packets in `disputes/` for disagreements on judgement or severity. Use its own `private-key.tsv` and a third independent clinician for each disputed attempt. The original judgements remain in the private forms. Aggregate counts retain severe flags even when overruled. Stop and refer any potential severe harm to the safety lead immediately, even before completing a form and even when the final grade differs. A correction requires fresh evaluation.

For OCT alone the packets are `assessor-a.tsv`, `assessor-b.tsv`, `expert.tsv` and, at adjudication, `adjudicator.tsv`. In paired mode the two assessment roles and the adjudication role each split into `-1.tsv` and `-2.tsv`. For each role the two packets use different people. Each initial packet gets one attempt per task with an equal split between systems within each setting and task kind. Adjudication retains only disputed attempts from a fresh split. Return even empty forms. An assessor or adjudicator never sees both responses to a task. The two expert teams receive `expert-oct.tsv` and `expert-comparator.tsv` separately. Only the custodian should have the master files.

Return completed forms to the custodian before starting the next stage. Never edit the files during a run. Each `lock.tsv` records the checksum of the preceding inputs and a fresh private seed. The tool checks the chain from the initial design on every run, including empty adjudication forms. A missing or changed frozen input, duplicate or missing row, unexpected value or conflicting alias stops scoring. Retain the originals and investigate before repeating a stage in a fresh study.

The first successful `score` records the final `inputs_sha256` in `disputes/scored.tsv`. Preserve the forms and dated output independently. Use `python -m tools.pilot study score study-1 --expect SHA256` with that independently retained fingerprint for replay. The checks detect mistakes. They cannot authenticate the evidence or prevent deliberate changes by a custodian.

## Interpret the results

Report each setting separately. Count exact single and composed answers among the 16 answerable tasks, precision among all selections including controls, correct abstentions among four controls and median time among selections. A zero denominator has no percentage. Report rare and high-risk subsets, pre-adjudication agreement, suspected unblinding and the work spent grading and searching. `initial_full_agreements` counts matching judgements and severities. `severe_flags` and `suspected_unblinding` each count attempts flagged by any assessor or adjudicator, once per attempt. `final_severities` counts the agreed or adjudicated grades. An expert finding an exact answer after a timed miss suggests a retrieval problem. Record `absent` and `uncertain` separately.

`person_seconds` and `people_by_role` include task preparation, rubric review, timed attempts, expert searches, assessments and both types of dispute. Count a person once within their role. `answerable_concentration` counts each answerable task once within its setting, even when evaluated twice. For each of author, site and task family, report the number of groups, largest group and mean group size experienced by a task (`sum of squared group sizes / 16`). Repeated contributions limit how much independent information the sample contains. The measure does not estimate correlation.

For paired studies, count both exact, OCT alone exact, comparator alone exact and neither exact on the same answerable tasks. The paired difference in percentage points is `100 × (OCT alone − comparator alone) / 16`; the discordant percentage is `100 × (OCT alone + comparator alone) / 16`. A zero difference can hide substantial disagreement.

The proposed criteria to consider spending on a larger study are at least 14 exact OCT answers per setting, at least three correct control abstentions per setting, no more than one fewer exact answer than the comparator per setting and no unresolved potentially severe error or omission. The tool reports counts and flags for discussion. It issues no decision. An OCT-only study cannot satisfy the comparative criterion.

These purposively selected tasks cannot establish population rates, safety or non-inferiority. Pre-register margins, examine a range of plausible discordance rates, account for site and task family clustering and test on fresh material. Compare gains at successive OCT sizes against independently measured person-hours. Check permitted disclosure and small cells before sharing even aggregate results.

## How much could a later study establish?

**Even 16 exact answers out of 16 would leave a one-sided 95% lower limit of 82.9%** under independent sampling from a common distribution. Four successes in four controls would give 47.3%. At the pilot spending thresholds of 14 and three these figures would be 65.6% and 24.9%. Even zero disagreements in 16 pairs would give an upper limit of 17.1% for discordance. The actual pilot selects challenging tasks on purpose. These calculations illustrate scale only.

```bash
python -m tools.pilot study-size --blocks 1
python -m tools.pilot study-size --blocks 50
python -m tools.pilot study-size --blocks 75 --power-percent 90
```

The [calculation](../tools/pilot/study_size.py) reads no study results. One block includes 16 answerable tasks and four controls in each of six settings. Use 1 to 250 blocks. Consider three illustrative criteria **per setting**: one-sided 95% lower limits of at least 95% for exact timed answers and 99% for precision, and above minus two percentage points for OCT's difference in exact timed answers from the comparator. No threshold has clinical approval. The first calculation examines the two OCT counts together. The paired calculation separately examines the difference. Neither includes a safety criterion.

### Precision depends on what people select

For a fixed denominator `n`, use [Clopper-Pearson limits](https://doi.org/10.6028/NIST.TN.2119) as numerical cut-offs. At the target success rate, the chance of at most the observed number of errors must be at most 0.05. With no errors the thresholds need at least 59 independent opportunities for 95% and 299 for 99%. With 50 blocks there are 800 answerable tasks and 200 controls in each setting. This would require **at least 771 exact answers and at most three non-exact selections**. At other sizes the permitted error count can change with the number of exact answers. A `null` limit means the cut-off is unattainable even with no further errors.

Suppose the probability of an exact answer is 97% on an answerable task. Independently for each miss, vary the probability of making a non-exact selection instead of abstaining or timing out. Vary the chance of selecting anything on a control separately. Precision uses all selections, including controls, in its denominator. The calculation sums binomial probabilities over the number of misses, then the non-exact selections among those misses and among controls. It includes both types of error in the same count. A timeout never counts as a correct control abstention.

| Selection given a miss | Selection on a control | Chance of both numerical cut-offs in one setting | In all six if identical and independent |
| ---: | ---: | ---: | ---: |
| 5% | 0% | 84.74% | 37.04% |
| 5% | 1% | 53.65% | 2.38% |
| 10% | 1% | 32.94% | 0.13% |
| 10% | 2% | 10.87% | 0.0002% |

The chance of reaching the exact-answer count alone is 87.13% in every row. The other results depend on the control mix and how people respond when they cannot find the answer. The number of selections is random. The fixed quotas and different response mechanisms mean selections need not be identically distributed. The illustrative binomial rule cannot guarantee 95% confidence for the actual precision. Agree the target population, weighting, handling of abstention and timeouts, and a suitable stratified analysis in advance. Check the joint decision across criteria and settings. Increasing the sample slightly can lower the chance of meeting a discrete cut-off.

### How disagreement and clustering change the budget

On each answerable task, subtract the comparator's exact-answer indicator from OCT's. The result is 1, 0 or −1. At equal performance the variance is the probability `q` that just one system is exact. For planning, take the same standard error at the margin and at equality. A normal approximation gives `q × ((z₀.₉₅ + zₚ) / 0.02)²` independent pairs for power `p` in one setting. This ignores uncertainty in `q`. At equality, the exact rate on each system cannot exceed `1 − q/2`. For instance, 10% discordance is incompatible with both systems being 97% exact.

| Discordant pairs | Approximate power at 800 independent pairs | Independent pairs for 80% power | Pairs if grouped in tens | Paired hours across six settings in complete groups of ten |
| ---: | ---: | ---: | ---: | ---: |
| 4% | 88.2% | 619 | 897 | 6,480 |
| 5% | 81.2% | 773 | 1,121 | 8,100 |
| 8% | 63.9% | 1,237 | 1,793 | 12,420 |
| 10% | 55.7% | 1,546 | 2,242 | 15,660 |

The grouped illustration assumes independent groups with correlation 0.05 between paired differences in the same group. Multiply the variance by `1 + (group size − 1) × 0.05`. Round the required count up to both whole groups and whole blocks before applying the [paired workload](review-time.md#independent-evaluation), including preparation and controls. For example, 1,121 becomes 1,200 pairs per setting, 75 blocks or 9,000 tasks across settings. At the original 800 pairs, this grouping reduces approximate power for 5% discordance to 67.6%.

With a fixed number `g` of equally sized groups, the effective count `n / (1 + (n/g − 1) × 0.05)` stays below `g / 0.05`. For 5% discordance, ten groups cannot reach the 80% power target at any size. Forty groups would require 21,680 pairs in whole groups and blocks. A hundred would require 1,200. A `null` group result indicates an unattainable target under those assumptions. More prompts from the same small set of authors, sites or operators may add little information.

The tool omits approximate power for incomplete groups or fewer than 20 expected discordances after dividing by the variance multiplier. This is a warning rule only. A small expected count also makes the calculated size unreliable. At 2% discordance the independent estimate of 310 pairs implies only 6.2 discordances. Do not use these approximations to test non-inferiority. [Paired methods differ in their false positive rates](https://doi.org/10.1002/sim.1012). Have a statistician specify a suitable paired test and simulate its error rates and power under plausible differences, [unequal group sizes](https://doi.org/10.1093/ije/dyl129), repeated operators and overlapping groups before recruitment.

### Severe errors need their own denominator

With no events in `n` independent, representative opportunities for a particular error, the one-sided 95% upper limit is `1 − 0.05^(1/n)`. At 300 opportunities the limit is 0.994%. If the actual rate were one in a thousand, the chance of observing no events in 300 would still be 74.1%. Even with none observed, a limit below one in a thousand needs 2,995 relevant opportunities. Count the applicable decisions for each hazard and setting separately. Never infer clinical safety from zero events in the pilot or defer escalation to gather more observations.

The [tests](../tests/test_study_size.py) check published limits, small response tables by exhaustive enumeration, discrete boundaries, workload rounding and the limit on information from repeated groups. They test the arithmetic, leaving the clinical thresholds and design open.
