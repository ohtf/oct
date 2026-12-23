<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Time original clinical authoring

Use this private R1 pilot to measure how long clinicians need to write and review original UK descriptions. The [six sources](pilot.md) supplied little of the observed UK wording for observations and procedures. The [time estimate](review-time.md) assumes the team can find enough suitable candidates. Original authoring needs its own measurement.

**No patient data, generated clinical content, comparator material or copied descriptions.** Keep authors separate from the adopted-content reviews and the [clinical evaluation](clinical-pilot.md). Do not give them ranked lists, missing entries, study tasks or outputs from either system. Commission original work from professional knowledge of the intended setting. If a contribution relies on another work, stop and assess it separately under the [adoption rules](populating-the-initial-release.md).

Use the [clean-room rehearsal](clean-room.md) for evidence about independent selection and writing. Register the blank batches before filling them. The standalone commands below illustrate the forms with `--unregistered-fixture`. They cannot reconstruct an earlier commission. For registered batches every `freeze`, `check` and `draft-review` requires [the archive and retained commission references](clean-room.md#freeze-before-comparisons) instead. Use only disposable non-clinical material while the process awaits agreement.

## Prepare a batch

The [tool](../tools/pilot/authoring.py) creates blank forms and files under `.private/pilot/`. The custodian needs the [installed bindings](../tools/README.md#python-313) to freeze and check a batch. No other source downloads are needed. Use a controlled workspace with agreed access, retention and escalation arrangements. Git exclusions do not provide that protection.

```bash
python -m tools.pilot authoring init authoring-2026 --count 30
```

Use a new directory for each batch of 1 to 500 slots. A first trial could allocate five slots in each of six settings. This is a check on the process and the time needed, with no claim about the representativeness of 30 drafts. `draft-0001` is a local slot number. It has no meaning outside that batch.

1. Agree the work, author independence, intended scope, review criteria, evidence, risks and stopping rules. Retain the [dated brief and declarations](#check-the-original-records) separately. Enter the brief's SHA-256 in `brief.tsv`. Use lower-case hexadecimal digests of the exact files, including line endings. For example, `sha256sum` prints the digest first. Keep all headers, slot numbers and row order.
2. Give each author only their blank slots, the brief and their own rows. Each `text/draft-NNNN.txt` holds **two lines**. The first is one original preferred description in UK English. The second is the author's private note on the intended meaning, including necessary qualifiers, exclusions and distinctions. This note stays outside the namespace. Use UTF-8, no byte order mark, LF or CRLF, no surrounding whitespace or control characters, at most 16 KiB per file. A final line ending is optional.
3. Require a separate signed, dated record of authorship of the meaning and wording. Identify the brief, author and exact draft hashes. Confirm independence, no patient material, employer permission where necessary and authority to offer original work under CC BY 4.0. Keep the record and alias register in separate approved custody. The [R12 process](contributions.md) still needs agreement. Nobody should sign a contribution on behalf of a clinician.
4. Assemble `authors.tsv`. Include time spent even where an author withdrew the draft. Keep an incomplete batch open until all slots are accounted for. Never paste names, signatures or clinical text into the TSVs.

| Column | Required value |
| --- | --- |
| `person` | Stable alias, 2 to 32 lower-case ASCII letters, digits or hyphens, starting with a letter. |
| `setting` | `gp`, `emergency`, `discharge`, `community-mental-health`, `laboratory` or `medicines`. |
| `domain` | `observation`, `finding`, `procedure` or `other`. |
| `nation`, `date` | `England`, `Scotland`, `Wales` or `NI` and the actual date, `YYYY-MM-DD`. |
| `status` | `original` with a completed draft and signed evidence, or `withdrawn` with the slot's file empty and both hashes blank. |
| `draft_sha256`, `evidence_sha256` | Author's digest of the two-line file and the digest of the signed record respectively. |
| `active_seconds`, `rework_seconds`, `wait_seconds` | Whole seconds. Active time must be positive. Use zero for unused rework and delay. |

## Check independent reviews

```bash
python -m tools.pilot authoring freeze authoring-2026 --unregistered-fixture
# After collecting reviews:
python -m tools.pilot authoring check authoring-2026 --unregistered-fixture
python -m tools.pilot authoring check authoring-2026 --unregistered-fixture --route round-1
```

`freeze` verifies the draft hashes and records checksums of the complete input and the validated OCT snapshot. `panel/manifest.json` includes each first line's digest and possible matches by spelling or reordered words in this batch and in OCT `en-GB`, including inactive concepts. The comparisons start after writing. No adopted-content pool, task file or comparator is consulted. Keep the manifest private. A hash cannot anonymise a short description.

1. Two clinicians independent of the authors assess each submission separately. Give each the frozen drafts, evidence access, comparison results and only their own form in `panel/`, `reviewer-a.tsv` or `reviewer-b.tsv`. Check the exact meaning, rights and provenance, suitability, likely confusion and gaps in the wording. Look for synonyms and other possible duplicates beyond the suggested matches. Escalate concerns immediately under [clinical safety](../SAFETY.md).
2. Preserve the prefilled columns. Leave all other fields blank on unassessed rows. On assessed rows use the alias and timing rules above, and the [decision and reason table](pilot.md#record-the-first-500-reviews) for `propose`, `hold` and `exclude`. For a suspected duplicate use `hold` with `possible_duplicate`. Supply `evidence_sha256` for each reviewer's separate signed record including their decision, rationale and the exact version checked. The custodian compares the hashes and records with originals. The tool cannot verify independence, rights or the content of these records.
3. `check` reports counts and time. A disagreement needs a third independent clinician using `adjudicator.tsv`. A hold requires fresh evidence and assessment. A proposal with a possible neighbour gets `check_neighbours` for manual reconciliation. No outcome approves a description. Compare with other batches, all sources and any later namespace changes before considering an assignment.
4. Use `--route` to save private slot statuses and checksums under a new directory in `panel/`. Preserve all inputs, decisions and outputs at each round. Do not edit during a run. Changed drafts, brief, author file, manifest or OCT snapshot require investigation and a fresh batch. Sharing even aggregates needs a disclosure check.

`first_pass` reports the withdrawal percentage and writing minutes per commissioned slot. It counts active time and rework, including withdrawals. Waiting time stays separate. A single hold takes effect immediately. `panel_awaiting` still counts any missing assessments by role. Until both reviews and any required adjudication have finished, the two panel-dependent rates stay `null` and comparison with other batches cannot start. Then divide panel effort including disputes by submissions, and the entire batch's effort by unflagged `propose` outcomes. Include time spent on holds, exclusions and possible duplicates. A zero denominator gives `null`.

Use these measurements to test the assumptions in the [staffing calculation](review-time.md#when-clinicians-write-original-descriptions). The two independent clinical assessments here are additional to writing. Compare the effort per distinct meaning that eventually passes human review with the adoption route. Never pool these results with the two source samples or use a proposal rate as an acceptance rate. The [R12 hold](contributions.md#current-enforcement) remains in force. The tool cannot publish, allocate or write to `terms/`.

## Check the original records

Before starting, agree how an independent custodian will authenticate the dated originals, detached signatures, authority, conflicts and aliases. The proposed archive format lets the custodian check the bytes and the exact decision each record covers. A file can have the correct digest and contain a false assertion. Neither the form checks above nor a successful archive check establishes human authorship.

Keep the records together in a controlled archive separate from the working files. Use each record's exact SHA-256 as its filename without an extension. Use regular files, no symlinks, UTF-8 without a byte order mark and at most 64 KiB each. Write one header line with literal tabs between fields and LF at the end. Follow it with the supporting notes and rationale, including any exceptions or risks. Retain the signatures separately. In the table, bold values are literals. Use the exact values in the forms for the other fields.

| Record | Header fields in order |
| --- | --- |
| Brief | **brief**, **en-GB**, date issued |
| Each submitted draft | **original**, batch directory name, `brief_sha256`, `draft`, **en-GB**, `person`, `date`, `setting`, `domain`, `nation`, `draft_sha256`, **CC-BY-4.0** |
| Each panel decision, including holds and adjudication | **panel**, `manifest_sha256`, `draft`, `role`, `person`, `decision`, `reason`, date reviewed |

Use actual UTC dates in `YYYY-MM-DD` form. All work, including withdrawals, must be on or after the date of the brief. Panel decisions must be on or after the last slot was accounted for. Adjudication must follow both assessments. Dates can coincide. Verify the order within a day independently.

```bash
python -m tools.pilot authoring check authoring-2026 --unregistered-fixture --archive /path/to/archive
python -m tools.pilot authoring check authoring-2026 --unregistered-fixture --archive /path/to/archive --expect "$SAVED_SHA256"
```

`--archive` checks the brief even if every slot was withdrawn. It requires distinct records for each submission and returned assessment. The [tests](../tests/test_draft_evidence.py) use disposable non-clinical examples. `archived_documents` counts the records read. `inputs_sha256` covers `brief.tsv`, `authors.tsv`, each draft file in slot order, `panel/manifest.json`, then the forms in `panel/` in reviewer A, reviewer B and adjudicator order. It hashes the concatenated UTF-8 lines `relative-path:sha256` with LF, using paths from the batch directory. Those inputs contain the document digests. The check rereads the documents, batch and OCT snapshot before reporting. Keep the fingerprint independently and use `--expect` with the archive to replay that exact round, including timing and blank responses. Preserve every earlier hold and the evidence used to resolve it.

For a registered batch the fingerprint also includes `commission.json` after the draft files. The panel manifest binds the audit digest to that original work. `commission_checked` indicates whether the tool replayed the issue, returns and audit. Count the additional commissioning hours separately. A hold on a commission stops the subsequent checks too.

## Compare completed batches

An unflagged proposal in one batch can duplicate a draft in another. Once **all writing and first reviews have finished**, a separate team can check the records and neighbouring meanings. Keep all their material from the writers. This is a proposed private process. Only synthetic submissions have been tested.

```bash
prepared=$(date -u +%F)
python -m tools.pilot draft-review prepare round-1 --unregistered-fixture --archive /path/to/archive --prepared "$prepared" \
  --batch first "$FIRST_SHA256" --batch second "$SECOND_SHA256"
python -m tools.pilot draft-review check round-1 --unregistered-fixture --archive /path/to/archive --prepared "$prepared" \
  --batch first "$FIRST_SHA256" --batch second "$SECOND_SHA256" --route status-1
```

Give the [checker](../tools/pilot/draft_review.py) the actual preparation date, a new review name and one `--batch` with its retained archive fingerprint for each batch, including any with only withdrawals. Keep these arguments unchanged for every check. The tool sorts batch names, verifies their complete records against the same validated OCT snapshot, and requires both panel assessments and any adjudication. Preserve any holds. Do not remove a batch to make a review pass.

By default the comparison uses only these drafts and OCT `en-GB`. For a mixed project, the independent team should add `--include-pools` on **both** commands to check every submission against both complete [open candidate pools](pilot.md#reproduce-the-harvest). This needs the local `candidates` and `investigations` files. The team gets no comparator data, clinical assessments of the candidates or ranking information. A source match gives no permission to use its content. Keep [source-to-source checks](pilot.md#check-duplicate-candidates-across-samples) separate.

The private `manifest.json` records the pinned rounds and a list of pairs. `draft:batch:slot` distinguishes local slots with the same number. Every pair involves a submitted draft. Check pairs within and between batches, including held or excluded drafts. Check each OCT identifier once per draft, including inactive concepts and alternative descriptions. Where several lines match, report a shared spelling ahead of reordered words. Compare open candidates by source key when requested. The screen uses NFC, case folding and whitespace folding, then checks sorted words. It cannot recognise all duplicates or tell whether two meanings coincide. Examine synonyms, units, qualifiers and intended scope even where no neighbour was found.

### Independent forms

1. Use separate people for writing, the original panel, evidence, pair reviewer A, pair reviewer B and pair adjudication across the entire round. Use one alias per person throughout, including for withdrawn work. The custodian must check identities and conflicts, including with the adoption and study teams outside these files. Give each reviewer their own form and access only to the material needed to judge their assignments independently.
2. In `evidence.tsv` check each distinct brief once. Check the scope, roster, slots and withdrawals of each batch. For each submission authenticate the original declaration and the panel records, including any disputed decision. Use `recorded` with reason `checked`, or a hold.
3. In `reviewer-a.tsv` and `reviewer-b.tsv` record `same_meaning` or `different_meanings` with reason `compared`, or a hold. Resolve disagreements in `adjudicator.tsv` only after both assessments. Even one hold requires investigation. No adjudicator may override it.
4. Use `hold` with `authorship`, `rights`, `independence`, `scope`, `meaning`, `safety` or `uncertain` on any form. Leave unassessed responses blank. Keep row order and the first three columns. Supply `person`, `reviewed` (actual date on or after preparation), `decision`, `reason`, `review_sha256` and the three timing fields above. Count only additional work.
5. Retain a distinct signed record for each response using the [archive format](#check-the-original-records). Its header contains the first seven fields from `manifest_sha256` to `reason` inclusive, separated by literal tabs. Include the evidence, findings, outstanding concerns and resolution in the supporting notes. Record the digest of the exact file in `review_sha256`.

`check` reports counts and additional time, excluding waiting. A draft inherits a hold on its brief, batch, original evidence, panel or any pair. `pairs_awaiting` counts outstanding pair assessments by role, even on held pairs. Missing checks without a hold give `incomplete`. After those checks, an exclusion stays excluded. Any remaining neighbour still requires human reconciliation, including a different meaning that could be confused on display. `records_checked` means the records were accounted for with no flagged neighbour. Nothing merges drafts or authorises an assignment. Independently review any contradictory decisions across several pairs.

Keep the private `--route` output and the inputs separately for each round. Replay with `--expect` and the saved `inputs_sha256`. The same path and digest convention covers the new `manifest.json`, `evidence.tsv`, `reviewer-a.tsv`, `reviewer-b.tsv` and `adjudicator.tsv` in that order, including the original fingerprints through the manifest. Investigate a changed input before starting a new review. Recheck the [integrated revision](contributions.md#rehearse-review-of-the-integrated-revision) separately.

Limits: 100 batches, 500 slots each, 10,000 distinct pairs involving drafts and 32 MiB per independent form. Stop if the review would exceed a limit. Splitting without preserving cross-batch comparisons would hide neighbours. See the [synthetic checks](../tests/test_draft_review.py).
