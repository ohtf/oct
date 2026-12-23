<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Evidence for independently written descriptions

**Proposal for R1 and R12. Rehearse with non-clinical fixtures only.** The claim to test is narrow: named people independently chose the meanings in a particular batch and wrote the submitted descriptions, using only the declared inputs. Record how they decided what to include, omit, distinguish and group. Replacing the words on someone else's list would leave its selection unexplained.

The [private tool](../tools/pilot/clean_room.py) checks the consistency of the record. It cannot control access, prove what someone remembered, authenticate a signature or decide whether rights or clinical requirements are satisfied. Nobody has made this declaration for the pilot. The [contribution hold](contributions.md#current-enforcement) applies throughout.

## Separate the work

| People | Access and responsibility |
| --- | --- |
| Commissioner | Document the service need independently of existing lists. Agree scope with clinicians, record alternatives and reasons, write the brief and inspect each packet. No missing entries, example answers or target counts derived from a comparator. |
| Independent auditor | Fix the boundary, review disclosures and the evidence for selection, inspect the proposed issue and check the completed record, including access and exclusions. Stop on uncertainty. |
| Custodian | Verify identity, roles, actual dates, permissions, conflicts and detached signatures. Keep the alias register, evidence, independent fingerprints and incident history. Control individual issue, return and closure. |
| Writers | Work separately from professional knowledge. Receive only the common human brief, their own blank work, opaque receipt references and approved administrative instructions. Return the originals or account for every withdrawal. |
| Original panel | After the audit, review frozen submissions independently. Do not brief or coach the writers. |
| Subsequent evidence and pair reviewers | After both first assessments and any adjudication, check evidence and potential duplicates, including those outside each batch. Preserve holds. No feedback of source material to writers. |
| Outside teams | Keep adoption, comparator research, model experiments and clinical evaluation separate from the above. Separate operations, storage, personnel and permissions for each. No list, location in a list, individual score, example, negative result or suggestion goes back to the commission. |

The project lead and OHTF need to agree scope, oversight, the [limits on model assistance](model-evidence.md), terms for contributions, safety responsibilities, record retention, dispute handling and access before involving anyone. A clinical brief must come from independent humans. This document, the analysis, repository history, model output and study tasks are **not** sources for that brief.

### Set the boundary before choosing content

1. Identify the intended work, settings, languages and exclusions from an independent account of service needs. Retain the origin, dates, decisions, omissions and changes to that account. Check both the wording and how the collection was selected. Have the auditor record the scope and excluded people before commissioning. Review the auditor's own interests separately.
2. Keep one stable alias per person across every role and round. Record relevant past and current access, jobs, mapping and editorial work, system use, training and any work on comparators. `none` means no relevant exposure declared. `routine` means ordinary professional use disclosed in detail and awaiting explicit assessment. Do not treat it as absence of exposure. For material, source-specific or uncertain exposure, stop and reassign independently. The auditor and custodian must justify any acceptance of routine exposure for this scope. Recuse a conflicted reviewer.
3. Approve a fresh, isolated workspace and a list of exact permitted inputs, software versions and settings. The rehearsal allows the human brief and assigned blank files only as writing inputs. Use an offline plain text editor. Disable completion, installed clinical dictionaries, model assistance, browsing, retrieval, clipboard transfer, synchronisation and shared histories. Keep test and source files, patient data, prompts and transcripts out. If a writer needs another source, stop. Assess the [adoption route](pilot.md) separately.
4. Record actual workspace provisioning, access grants and removal, reads, changes, transfers and attempted exceptions, including channels outside the editor. Agree proportionate monitoring, notice, lawful basis, access, retention and disposal. Use separate controlled accounts and a witnessed transfer. Check clocks and retain evidence of the order of events within each day. Close access and account for copies. A directory ignored by Git supplies none of these controls.
5. Preserve the signed records with the reviewed tool revision and inventory in independent, access-controlled custody. Keep an append-only issue and incident register outside the working copy. Retain detached signatures, identity and employer evidence separately. Reconcile the entire register before proceeding: no tool can discover an omitted commission, undeclared exposure or an alias used twice by one person.

## Rehearse the paperwork

Run from a trusted checkout with Python 3.13. Only the custodian runs these commands. The private folders are direct children of `.private/pilot/`. Use new names and an independent, restricted evidence archive. Use [the original record format](authoring.md#check-the-original-records): UTF-8, LF, literal tabs, exact header, then substantive private supporting notes. Where a citation block is required, put it immediately after the header and end it with one empty line, even for no citations. Retain actual UTC dates as `YYYY-MM-DD`, every file's exact lower-case SHA-256 and the original signature. Use the digest as the archive filename. Keep private records, hashes, outputs and error messages out of public channels.

### Register the brief and participants

```bash
python -m tools.pilot authoring init batch-a --count 30
# Enter the common dated brief digest in brief.tsv before registering.
python -m tools.pilot clean-room init room-a --batch batch-a --boundary "$BOUNDARY"
python -m tools.pilot clean-room plan room-a --archive "$ARCHIVE"
```

Fill the roster and assignments between `init` and `plan`. Repeat `--batch` for every blank batch in the commission. Use opaque batch names of 2 to 48 lower-case ASCII letters, digits or single separating hyphens, starting with a letter. No name may identify a source, person or clinical topic. One brief per commission, 1 to 100 batches, 1 to 500 slots per batch, up to 1,000 slots overall and 125 per writer. These limits keep forms and signed citation blocks bounded.

- `batches.tsv` records the batch names in sorted order, slot counts, brief, form and boundary digests. Leave it unchanged. Each batch's `commission.json` binds it to this inventory. A batch can be registered only once.
- In `people.tsv` use the [alias rules](authoring.md#prepare-a-batch). Supply exactly one `commissioner`, `auditor` and `custodian` and one `writer` row per writer. Record `exposure` and `declaration_sha256`. Add an `outside` row for every excluded team member, up to 1,000. Supply only the alias and role on those rows. Reconcile this list with the independent register.
- In `assignments.tsv` give every `(batch, draft)` to exactly one declared writer. Keep the row order. Use all declared writers. Retain the reasons for allocation separately.

| Record | Header fields in order, literals in bold | What to retain |
| --- | --- | --- |
| Boundary | **boundary**, room, auditor alias, date | One citation line per excluded alias in sorted order: **outside**, alias. Then the blank line and controls, scope and exclusions above. |
| Disclosure | **disclosure**, room, boundary digest, role, person, exposure, date | Signed history, independence, conflicts and permission evidence. All disclosures follow the boundary. Lead roles disclose before preparing the brief. |
| Common brief | **brief**, **en-GB**, date | The complete human brief seen by every writer. Put confidential supporting records elsewhere. The auditor checks its independent development. |

`plan` builds a new `packets/` containing `plan.json` for the custodian and one uncompressed ZIP per writer. The [packet builder](../tools/pilot/commission.py) creates `brief.txt` from the exact brief and only that writer's `authors.tsv` rows and empty `text/draft-NNNN.txt` files under each assigned batch. It reads no catalogue. Inspect the brief, filenames and every packet for inappropriate content, excluded material or identifying details. Save `plan_sha256` independently. Do not distribute the plan, roster, directory, archive or other writers' packets.

### Record the issue

In `approvals.tsv` enter each `record_sha256` in commissioner, auditor and custodian order. For each signed approval use **issue**, room, `plan_sha256`, role, person, date. Record exactly what was checked and the decision on each exposure and exception. All approvals follow the brief and all disclosures. An unresolved exception stops the issue.

```bash
python -m tools.pilot clean-room issue room-a --archive "$ARCHIVE" --plan "$PLAN"
python -m tools.pilot clean-room verify room-a --archive "$ARCHIVE" --issue "$ISSUE"
```

`issue` creates `issue.json`, `sessions.tsv` and `effort.tsv`. It sends nothing. Retain `issue_sha256` independently as `ISSUE`. `verify` reconstructs and checks the issue and looks for a declared hold without reading returned drafts. Verify the writer and their file digest independently at handover. Record the opaque issue and packet digests for their receipt. Neither command authorises real distribution.

### Account for every return

Reassemble each `authors.tsv` in original slot order and preserve every [two-line original, withdrawal and signed record](authoring.md#prepare-a-batch). Never edit a writer's text. Retain the exact versions and how they were produced. In `sessions.tsv` retain `person` and `packet_sha256`. Record the access window (`opened`, `closed`), log, return and custodian review digests. Set `status` to `complete` only after accounting for every slot, even if all were withdrawn. Leave incomplete rows open. Use `hold` for any concern.

For the following two records, the **session fields** in order are `issue_sha256`, `person`, `packet_sha256`, `opened`, `closed`.

| Field | Header fields in order | Supporting evidence |
| --- | --- | --- |
| `log_sha256` | No prescribed header | Exact non-empty access log for that writer, at most 16 MiB. The software checks only the bytes. Authenticate and inspect the events against the independent record. |
| `return_sha256` | **return**, session fields, date | One citation per assigned slot in assignment order: batch name, then **every** field of the returned `authors.tsv` row including blank fields. After the blank line, confirm actual inputs, selection, dates, revisions, incidents and independence. |
| `access_sha256` | **access**, session fields, `log_sha256`, `return_sha256`, custodian alias, date | Verify the handover, who had access to what, logs, disclosures, records, times and removal of access. Investigate gaps or discrepancies. |

Opening follows issue. Every slot date falls inside the access window. The writer signs after closure, then the custodian reviews the return. Record only additional commissioning work for all leads and writers in `effort.tsv` using the [timing rules](authoring.md#prepare-a-batch). Include the auditor's inspection up to freezing the returns. Record subsequent work such as checking the final fingerprint and signing in the independent register. Keep waiting separate. Exclude the actual writing, panel, later evidence and pair reviews already timed elsewhere. Use [`plan-round`](review-time.md#one-audited-round) to check staffing, batch sizes and the time to the last audit.

```bash
python -m tools.pilot clean-room check room-a --archive "$ARCHIVE" --issue "$ISSUE"
# Preserve inputs_sha256 as RETURNED. The independent auditor reviews that exact record.
python -m tools.pilot clean-room check room-a --archive "$ARCHIVE" --issue "$ISSUE" \
  --expect "$RETURNED" --audit "$AUDIT"
```

Before any panel sees the work, retain the first `inputs_sha256` independently. It covers the issue, session and effort forms and each original batch, including its registration. The independent closure record uses **audit**, room, `inputs_sha256`, auditor alias, **recorded**, date. Review the full selections, people, evidence, access windows and unresolved incidents. Do not sign until every custodian review is complete. Supply the audit document's digest as `AUDIT`. `records_checked` describes a consistent set of records. It confers no permission or finding of independence.

### Freeze before comparisons

For a joint round finish all commissioning audits before the panel starts. Run `ready` against the independent issue register, repeating `--room` for every commission and `--batch` for every batch. It checks all named returns, roles and document reuse without looking at the namespace or candidate pools. Only the same brief can be shared. The lead declarations in **each** commission must precede that brief. Plan them together. Keep `round_sha256` independently as `ROUND` and retain the complete input list. To replay after a panel has started, add `--expect "$ROUND"` to `ready`.

```bash
python -m tools.pilot clean-room ready --archive "$ARCHIVE" --batch batch-a --room room-a "$ISSUE" "$RETURNED" "$AUDIT"
# Check the full roster and latest_audit before releasing any work to a panel.
python -m tools.pilot authoring freeze batch-a --archive "$ARCHIVE" --room room-a "$ISSUE" "$RETURNED" "$AUDIT"
# Collect the independent panel records, then retain the batch inputs_sha256 separately as PANEL.
python -m tools.pilot authoring check batch-a --archive "$ARCHIVE" --room room-a "$ISSUE" "$RETURNED" "$AUDIT"
python -m tools.pilot draft-review prepare round-a --archive "$ARCHIVE" --prepared "$PREPARED" \
  --room room-a "$ISSUE" "$RETURNED" "$AUDIT" --round "$ROUND" --batch batch-a "$PANEL"
python -m tools.pilot draft-review check round-a --archive "$ARCHIVE" --prepared "$PREPARED" \
  --room room-a "$ISSUE" "$RETURNED" "$AUDIT" --round "$ROUND" --batch batch-a "$PANEL"
```

Use `--room` for the batch's own commission at every panel step. Each panel manifest includes the audit digest covering those exact originals. A single-batch check cannot enforce the dates of other commissions. The custodian must prevent early access and check all aliases against the joint register. Preserve the [panel forms and signed decisions](authoring.md#check-independent-reviews).

In [cross-batch review](authoring.md#compare-completed-batches), repeat `--room` for each commission and `--batch` with its panel fingerprint for every batch exactly once. Give the actual preparation date as `PREPARED`. `--round` is required for more than one commission. The tool checks the retained scope, all returns, conflicts with commissioning and outside aliases, and that every panel decision followed the latest audit. Keep commissioning roles fixed across commissions. The standalone form workflow for unregistered fixtures cannot establish a clean-room history. `commission_person_hours` counts the work in each `effort.tsv` once per commission. Preserve the separate review fingerprint. Refer to the [synthetic tests](../tests/test_clean_room.py) for changed files, holds, role conflicts and chronology.

## Stop and investigate

If anyone encounters a restricted source, model suggestion, undeclared input, unexplained similarity, log gap, premature comparison or other concern, **stop immediately**. Disable access and transfers, inform the custodian and project lead privately and record the incident independently. On the working copy run `python -m tools.pilot clean-room hold room-a`. It creates a local stop marker, including before all returns exist. It cannot withdraw copies, stop another checkout or replace independent custody. No command clears a hold.

Quarantine the affected brief, people, packets, drafts, assessments, subsequent batches and derivative outputs until the extent is known. Preserve dates, exact versions and the evidence lawfully needed for investigation. Use the [safety](../SAFETY.md) and [publication](publication.md) procedures for downstream risk and corrections. Have independent reviewers decide the disposition, record reasons and obtain legal advice where necessary. If independence remains in doubt, exclude the work. Use a fresh commission starting from an independently established need, with new personnel where required. Never solve an incident by rewriting suspect material, deleting a record or silently rerunning the check.
