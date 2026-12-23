<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Can clinicians record the intended meaning?

The [frequency experiment](coverage.md) sizes a candidate core. This proposed R1 study tests what a clinician can record on an unfamiliar task in 90 seconds. It separates a failed search from a meaning that expert reviewers cannot find. No clinical study has run. The [safety record](../SAFETY.md) requires human review before one starts.

## Agree the protocol before allocating tasks

1. Commission 120 fictional tasks from clinicians working independently of both vocabularies. Keep patient data out. Use six settings: general practice, emergency care, inpatient discharge, community and mental health, laboratory reporting and medicines. In each setting prepare 16 answerable tasks, including rare work and high-consequence omissions, and four deliberately underspecified controls for which the correct action is to abstain. Select tasks without access to comparator rankings. Define the role of structured fields, including units, subject, uncertainty and timing.
2. Have two clinicians agree each task's required distinctions, scoring rubric and potential severity. Use a third clinician for disputes. Pre-register the protocol, inclusion rules, agreed training, time limit, stopping rules and analysis. Reserve different task authors, sites, task families and dates for subsequent validation. Record who contributed from each UK nation. No claim extends to untested populations.
3. Freeze a manifest for each system. Include release files, dependencies, effective dates, language, browser version, search configuration and file checksums. A paired comparison needs an authorised evaluator, documented permission and an appropriate UK edition with the necessary extensions. See [comparator restrictions](snomed-convergence.md). Without them, run OCT alone and make no comparison.
4. Agree study governance, reviewer independence, escalation, disclosure and secure retention with the responsible clinical and information governance leads. Use separate custody of task text, rubric, system content, responses and pseudonym registers. Only the authorised team should see comparator data. No individual answers, missing comparator entries, mappings or task-level pairs may enter authoring.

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

### Input files

Use UTF-8 tab-separated files. Keep the headers, keys, row order and prefilled fields. Use stable aliases of 2-32 lower-case letters, digits or hyphens starting with a letter. No names, free text or credentials. Use lower-case SHA-256 in hexadecimal over exact archived bytes. The custodian verifies these hashes against the originals. Do not use a hash as a way of anonymising clinical text.

| File | Complete before allocation |
| --- | --- |
| `design.tsv` | Hash the signed study protocol and the OCT snapshot manifest. In paired mode supply the comparator manifest and permission document hashes. Leave the last two fields empty otherwise. |
| `operators.tsv` | Give each setting two different operator aliases. Keep operators separate from task authors and assessors. |
| `tasks.tsv` | Supply author, site and family aliases, nation (`England`, `Scotland`, `Wales`, `NI`), `rare` and `high_risk` (`yes` or `no`) and a digest of each unique task and its agreed rubric. Include at least one rare and one high-risk answerable task per setting. Record the membership of panels in the separate study archive. |

### Timed selection and assessment

1. Distribute each operator's own file from `allocation/` and their assigned prompts only. File suffixes `-1` and `-2` refer to the first and second operators respectively. Keep the master files private. For each attempt record `selected`, `abstained` or `timeout`. Supply whole seconds from 1 to 90, using 90 for a timeout. Only `selected` requires `answer_sha256`, covering the recorded answer. No retrospective corrections. Preserve missed tasks. A timeout is a failed attempt, including on a control.
2. `blind` creates an independently shuffled form for each assessor. Use the private key in `grading/` to prepare local packets indexed by opaque token. Include the prompt, agreed rubric and permitted answer content with identifiers, operator, system, timing and other clues removed where possible. Include the action for a non-selection. Keep the key, hashes, expert results and other assessments from the assessors. Do not transfer answer content outside the authorised environment.
3. Independently grade every selection `exact_single`, `exact_composed`, `broader`, `narrower`, `related`, `ambiguous` or `wrong`. No selection on an underspecified control is exact. For a non-selection give its actual action, `timeout` or `abstained`. Grade the potential consequences of errors **and omissions** (`none`, `minor`, `moderate`, `severe`). Record suspected unblinding (`yes` or `no`), assessor alias and active seconds on every row.
4. A separate expert searches each system for every answerable task without the time limit or knowledge of the operator's answer. Record `single`, `composed`, `absent` or `uncertain`, expert alias and active seconds in `expert.tsv`. An expert cannot prove absence by failing to find something. Resolve any conflict between exact timed selection and expert absence before analysis.
5. `adjudicate` creates a form in `disputes/` for every disagreement on judgement or severity. Use a third independent clinician. The original judgements and all severe flags remain visible in the aggregate counts. Stop and refer any potential severe harm to the safety lead, even when the final grade differs. A correction requires fresh evaluation.

Return completed forms to the custodian before starting the next stage. Never edit the files during a run. The tool checks the frozen files at subsequent stages. A missing or changed input, duplicate or missing row, unexpected value or conflicting alias stops scoring. The first successful `score` records a final checksum in `disputes/scored.tsv` so that subsequent runs can check the adjudications. Retain the original evidence and investigate before repeating a stage in a fresh study. Preserve the final forms and dated output separately. The checks detect mistakes and cannot prevent deliberate changes by a custodian.

## Interpret the results

Report each setting separately. Count exact single and composed answers among the 16 answerable tasks, precision among all selections including controls, correct abstentions among four controls and median time among selections. A zero denominator has no percentage. Report rare and high-risk subsets, pre-adjudication agreement, suspected unblinding and the work spent grading and searching. `initial_full_agreements` counts matching judgements and severities. `severe_flags` and `suspected_unblinding` each count attempts flagged by any assessor or adjudicator, once per attempt. `final_severities` counts the agreed or adjudicated grades. An expert finding an exact answer after a timed miss suggests a retrieval problem. Record `absent` and `uncertain` separately.

For paired studies, count both exact, OCT alone exact, comparator alone exact and neither exact on the same answerable tasks. The paired difference in percentage points is `100 × (OCT alone − comparator alone) / 16`. The proposed criteria to consider spending on a larger study are at least 14 exact OCT answers per setting, at least three correct control abstentions per setting, no more than one fewer exact answer than the comparator per setting and no unresolved potentially severe error or omission. The tool reports counts and flags for discussion. It issues no decision. An OCT-only study cannot satisfy the comparative criterion.

These purposively selected tasks cannot establish population rates, safety or non-inferiority. Pre-register margins, use pilot discordance to size a subsequent study, account for site and task family clustering and test on fresh material. Compare gains at successive OCT sizes against independently measured person-hours. Check permitted disclosure and small cells before sharing even aggregate results.
