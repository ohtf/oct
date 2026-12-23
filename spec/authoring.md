<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Time original clinical authoring

Use this private R1 pilot to measure how long clinicians need to write and review original UK descriptions. The [six sources](pilot.md) supplied little of the observed UK wording for observations and procedures. The [time estimate](review-time.md) assumes the team can find enough suitable candidates. Original authoring needs its own measurement.

**No patient data, generated clinical content, comparator material or copied descriptions.** Keep authors separate from the adopted-content reviews and the [clinical evaluation](clinical-pilot.md). Do not give them ranked lists, missing entries, study tasks or outputs from either system. Commission original work from professional knowledge of the intended setting. If a contribution relies on another work, stop and assess it separately under the [adoption rules](populating-the-initial-release.md).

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
python -m tools.pilot authoring freeze authoring-2026
# After collecting reviews:
python -m tools.pilot authoring check authoring-2026
python -m tools.pilot authoring check authoring-2026 --route round-1
```

`freeze` verifies the draft hashes and records checksums of the complete input and the validated OCT snapshot. `panel/manifest.json` includes each first line's digest and possible matches by spelling or reordered words in this batch and in OCT `en-GB`, including inactive concepts. The comparisons start after writing. No adopted-content pool, task file or comparator is consulted. Keep the manifest private. A hash cannot anonymise a short description.

1. Two clinicians independent of the authors assess each submission separately. Give each the frozen drafts, evidence access, comparison results and only their own form in `panel/`, `reviewer-a.tsv` or `reviewer-b.tsv`. Check the exact meaning, rights and provenance, suitability, likely confusion and gaps in the wording. Look for synonyms and other possible duplicates beyond the suggested matches. Escalate concerns immediately under [clinical safety](../SAFETY.md).
2. Preserve the prefilled columns. Leave all other fields blank on unassessed rows. On assessed rows use the alias and timing rules above, and the [decision and reason table](pilot.md#record-the-first-500-reviews) for `propose`, `hold` and `exclude`. For a suspected duplicate use `hold` with `possible_duplicate`. Supply `evidence_sha256` for each reviewer's separate signed record including their decision, rationale and the exact version checked. The custodian compares the hashes and records with originals. The tool cannot verify independence, rights or the content of these records.
3. `check` reports counts and time. A disagreement needs a third independent clinician using `adjudicator.tsv`. A hold requires fresh evidence and assessment. A proposal with a possible neighbour gets `check_neighbours` for manual reconciliation. No outcome approves a description. Compare with other batches, all sources and any later namespace changes before considering an assignment.
4. Use `--route` to save private slot statuses and checksums under a new directory in `panel/`. Preserve all inputs, decisions and outputs at each round. Do not edit during a run. Changed drafts, brief, author file, manifest or OCT snapshot require investigation and a fresh batch. Sharing even aggregates needs a disclosure check.

`first_pass` reports the withdrawal percentage and writing minutes per commissioned slot. It counts active time and rework, including withdrawals. Waiting time stays separate. Until both reviews and any required adjudication have finished, the two panel-dependent rates stay `null`. Then divide panel effort including disputes by submissions, and the entire batch's effort by unflagged `propose` outcomes. Include time spent on holds, exclusions and possible duplicates. A zero denominator gives `null`.

Use these measurements to test the assumptions in the [staffing calculation](review-time.md#when-clinicians-write-original-descriptions). The two independent clinical assessments here are additional to writing. Compare the effort per distinct meaning that eventually passes human review with the adoption route. Never pool these results with the two source samples or use a proposal rate as an acceptance rate. The [R12 hold](contributions.md#current-enforcement) remains in force. The tool cannot publish, allocate or write to `terms/`.

## Check the original records

Before starting, agree how an independent custodian will authenticate the dated originals, detached signatures, authority, conflicts and aliases. The proposed archive format lets the custodian check the bytes and the exact decision each record covers. A file can have the correct digest and contain a false assertion. Neither the form checks above nor a successful archive check establishes human authorship.

Keep the records together in a controlled archive separate from the working files. Use each record's exact SHA-256 as its filename without an extension. Use regular files, no symlinks, UTF-8 without a byte order mark and at most 64 KiB each. Write one header line with literal tabs between fields and LF at the end. Follow it with the supporting notes and rationale, including any exceptions or risks. Retain the signatures separately. In the table, bold values are literals. Use the exact values in the forms for the other fields.

| Record | Header fields in order |
| --- | --- |
| Brief | **brief**, **en-GB**, date issued |
| Each submitted draft | **original**, batch directory name, `brief_sha256`, `draft`, **en-GB**, `person`, `date`, `setting`, `domain`, `nation`, `draft_sha256`, **CC-BY-4.0** |
| Each panel decision, including holds and adjudication | **panel**, `manifest_sha256`, `draft`, `role`, `person`, `decision`, `reason`, date reviewed |

Use actual dates in `YYYY-MM-DD` form. All work, including withdrawals, must be on or after the date of the brief. Panel decisions must be on or after the last slot was accounted for. Adjudication must follow both assessments. Dates can coincide. Verify the order within a day independently.

```bash
python -m tools.pilot authoring check authoring-2026 --archive /path/to/archive
python -m tools.pilot authoring check authoring-2026 --archive /path/to/archive --expect "$SAVED_SHA256"
```

`--archive` checks the brief even if every slot was withdrawn. It requires distinct records for each submission and returned assessment. The [tests](../tests/test_draft_evidence.py) use disposable non-clinical examples. `archived_documents` counts the records read. `inputs_sha256` covers `brief.tsv`, `authors.tsv`, each draft file in slot order, `panel/manifest.json`, then the forms in `panel/` in reviewer A, reviewer B and adjudicator order. It hashes the concatenated UTF-8 lines `relative-path:sha256` with LF, using paths from the batch directory. Those inputs contain the document digests. The check rereads the documents, batch and OCT snapshot before reporting. Keep the fingerprint independently and use `--expect` with the archive to replay that exact round, including timing and blank responses. Preserve every earlier hold and the evidence used to resolve it.
