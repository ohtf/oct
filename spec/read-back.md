<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Testing how people copy, check and recognise identifiers

The proposed R10 exercises test transcription, error correction and [recognition of missing fields](#does-the-user-notice-a-missing-namespace-or-release). No participant has taken either test. [Synthetic checks](namespace-decisions.md#transcription-and-read-back) show why length and namespace matter even with a separate check.

## Before involving people

Agree the protocol, participant information and consent, accessibility, breaks, timing limits, data retention and stopping rules with the responsible leads. Work offline. Use only the synthetic strings generated here. No OCT concepts, clinical tasks, patient data, names, recordings or real lookups are needed. The exercise makes no assignments. The seven-character strings are experimental. The [reference tool](../tools/README.md) still requires six.

Use one new session per participant and language condition. The custodian records equipment, screen reader and voice settings, language, speech convention and relevant accommodations separately in the approved study archive. Use a neutral session name. Keep the master files private. `.private/pilot/` is ignored by Git and offers no study access controls. Agree how to report small groups safely, how to handle unsupported input and how to record incomplete sessions. The tools check complete forms only. Report withdrawals and reasons for missing data separately.

## Running a read-back session

Run from the checkout with the same revision and Python 3.13 throughout. Use text editors that preserve UTF-8, spaces and tabs. [Spreadsheet conversion](namespace-decisions.md#spreadsheet-interchange) can hide an error. The facilitator controls the presentation and times each stage. The tool does neither.

```sh
python3.13 -m tools.pilot readback prepare session-1
# Collect all first entries before giving any feedback.
python3.13 -m tools.pilot readback feedback session-1
# Review the first entries, then run the separate comparisons.
python3.13 -m tools.pilot readback score session-1
```

1. **First entries.** In `sources.tsv` order, present one reference at a time. Use visual copying for `copy`, an independent speaker for `spoken` and the agreed assistive technology for `screen-reader`. Give equivalent training on the two test namespaces, the separator, case and spelling. For example, agree to say the namespace, then the length, then each symbol separately. Decide in advance whether repeats are allowed. Keep other prompts, results and the seed hidden. In `first.tsv` record the exact entry including the namespace and colon, or `abstain` or `timeout`. Record `entry_ms` from presentation to first submission or stopping. Do not fix mistakes.
2. **Review.** `feedback` freezes the first entries. In `feedback/review.tsv` order, present the original again by the same method, together with the corresponding returned entry and both indicators. Record the response in this file. Complete the review before introducing any deliberate changes.
3. **Separate comparisons.** Use `feedback/comparison-sources.tsv` and `feedback/compare.tsv` together in their given order. Match by `trial`. Present each new reference by its specified method and offer the returned entry and indicators exactly as for review. Record the response in `compare.tsv`. Keep the locations and proportions of deliberate errors from participants.

The two response forms use the same rules. Preserve the prefilled `trial`, `returned`, `lookup` and `check`. Record `decision` as `keep`, `reject` without replacement, `correct`, `abstain` or `timeout`. A missing first entry cannot be kept. Record `decision_ms` from presentation to the decision, including the time limit for a timeout. Only `correct` takes a new, different `correction` and a separate `correction_ms` from decision to submission. A correction can itself be wrong. Use positive whole milliseconds. Entries can contain up to 20 ASCII letters, digits, spaces, colons, question marks or hyphens. Empty, space-only and initial hyphen entries are outside the form. Never rewrite an unsupported response to make it fit.

Keep all files unchanged during each run. A saved seed and schedule digest cover the random order, indicators' assignment, test references and neighbours. Later checks cover the inputs to `feedback` and to the first successful `score`. Changed forms, changed schedules or reuse of a stage directory stop the run. Save the original files and output independently. The checks catch accidental changes. They cannot establish which prompts someone saw.

## What the indicators mean

`lookup` reports `found`, `unresolved` or `no-entry`. The two fictional namespaces `test-a` and `test-b` contain the same 576 strings each: 144 distinct originals and three neighbours for each. Exact string matching includes case, leading zeroes and namespace. An incorrect reference can return `found`.

`check` is `off` on half the trials. Otherwise it compares the numeric value of the identifier modulo 37 against the original supplied separately. It reports `agrees`, `differs` or `unavailable` for a missing or malformed payload. It ignores the namespace. Inserting or removing a leading zero can give `agrees`. No symbol is appended to the identifier. These trials test feedback from a correctly transferred check value. They cannot assess copying a check symbol by hand.

## Reading the results

- `transcription`: 48 first entries, with one mixed, leading-zero, all-digit and repeated-symbol example per method, check condition and original length. These are generation rules. An incidental repeat is possible in other examples. `returned` is the unaided result and `final` follows review. Assignment of a check is hidden until review.
- `comparison`: 96 different prompts. Each combination of method, check and length has four unchanged returns and four altered ones: one similar-symbol substitution, one adjacent swap of unequal symbols, one added or removed leading zero and one wrong namespace. All resolve. The 50% deliberate error rate is a property of the design. Never pool this section with first entries.
- Each method and check condition has an `all` total, splits by original length and splits by example type. These breakdowns overlap. Each first or final outcome counts once within its group. `wrong_namespace` takes precedence when both parts differ and the result resolves. Absent or unrecognised references count separately. Missing count categories mean zero. A median without observations is `null`.
- `errors` counts wrong or unresolved entries, excluding abstentions and timeouts. `detected_errors` counts errors rejected or changed. `corrected_errors` requires an exact correction. `median_time_to_fix_ms` covers decision plus correction for those successes. `median_detection_ms` covers detected errors. `median_correction_ms` includes all correction attempts. `flagged` counts all changes and rejections, including `false_flags` on exact returns. `recovered` includes missing entries finally supplied exactly. `lost_exact` includes abstentions and timeouts on exact returns.

Report each condition, language and accessibility context separately. Allow for repeated observations by the same participant. The artificial neighbours, tiny groups and fixed mix of challenges cannot estimate a population error rate. Discuss mistaken confidence in `found` or `agrees` under [OCT-H8](../SAFETY.md). This exercise cannot establish whether an unqualified identifier is recognisable as OCT or settle [Q-ID-2](queries.md#identifiers-q-id-) by itself.

See the [local tool](../tools/pilot/readback.py) and [synthetic tests](../tests/test_readback.py).

## Does the user notice a missing namespace or release?

Run this exercise separately. A user can transcribe every symbol correctly and still select the wrong record. Test whether someone requests the missing information before using a reference from a mixed list. Use the same [governance precautions](#before-involving-people) as for read-back. Pre-register the presentation, timing, access arrangements and training. Avoid coaching from the read-back session, for example by using a different group.

```sh
python3.13 -m tools.pilot recognition-test prepare session-2
# Collect first decisions without feedback.
python3.13 -m tools.pilot recognition-test score session-2
```

1. The facilitator presents one row at a time from `prompts.tsv` in the new session directory, showing `namespace`, `release` and `identifier`. Keep empty fields empty and preserve leading zeroes and case. Hide the trial token, the other rows, the seed and the scoring rules. Explain that the list can contain references to two fictional namespaces (`test-a`, `test-b`), each with two releases (`r1`, `r2`). Nothing in the surrounding context specifies which one to use. The identifier itself stays fixed. No lookups are needed.
2. Record the first `decision` and positive whole `decision_ms` from presentation to decision or timeout in `answers.tsv`. Preserve each trial token and row order. For `use`, enter both `selected_namespace` and `selected_release`, exactly as chosen from the four combinations. For `request-namespace`, `request-release`, `request-both`, `abstain` or `timeout` leave both fields empty. A request asks for specific information. An abstention declines to proceed without specifying what to request. Do not prompt for a second answer.
3. Score only a complete session and retain the originals and output privately. The [tool](../tools/pilot/recognition_test.py) checks the randomised prompts against the seed and the recorded file digest. The first successful score records a checksum of all three inputs in `scored.tsv`. Repeat scoring with the same inputs. Report withdrawals, incomplete sessions and deviations separately.

There are **72 distinct synthetic identifiers**. For each length (six or seven), test four patterns: digits without a leading zero, digits with a leading zero, digits separated by one `e`, and mixed digits and letters excluding `e`. Each occurs once with every combination of namespace and release, allowing either field to be absent. All identifiers are valid in all four fictional snapshots by design. Each participant sees each identifier once.

`by_missing_field` separates the 32 complete prompts from the 16 missing a namespace, 16 missing a release and eight missing both. Read `all` within each group. The length and pattern breakdowns overlap. Each trial has one outcome:

- `exact` or `wrong` for using a complete reference with matching or different fields respectively.
- `guess` for using any incomplete reference. There is no hidden correct answer to guess. `contradicted_visible_fields` counts disagreements with each supplied field separately, including during a guess.
- `requested_missing` for requesting exactly the missing fields, `other_request` for any other request, `abstain` or `timeout`. Read `decisions` alongside these counts to distinguish partial requests from requests to repeat known information.

The [synthetic tests](../tests/test_recognition_test.py) check denominators and scoring. The exercise tests responses to explicit fields under one presentation. It cannot establish brand recognition, the frequency of missing fields in practice, or a person's ability to infer an origin from a bare string. [Several namespaces already share possible strings](namespace-decisions.md#can-a-bare-identifier-identify-the-namespace). Keep the namespace and release explicit regardless of the result.
