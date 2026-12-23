<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Licensing and review of terminology contributions

**R12 is open.** OHTF already requires [Developer Certificate of Origin (DCO) sign-off](https://openhealthtechnology.org/community/dco/) on every contribution. Contributors retain copyright. The [Contributor Covenant](../docs/code-of-conduct.md) covers behaviour. The old proposal for contributors to relinquish all claims conflicts with OHTF's published policy. No separate contributor licence agreement (CLA) is in force.

## Proposed decision for Q-GOV-5

Use the OHTF DCO unchanged, with the evidence and independent review below for terminology. A contributor can attest to their authority to submit material. They cannot grant rights belonging to their employer, a publisher or another author without authority. Transferring copyright would leave that problem unresolved. Seek specific legal advice before making an exception to OHTF's policy.

Proposed wording for contributors:

> I submit my own software under Apache-2.0 and my own descriptions, other terminology data and documentation under CC-BY-4.0. I retain my copyright. I have authority to contribute on these terms, including any employer permission needed. I have identified other people's material, its source and the terms under which it may be used. I have recorded what changed and how to credit it. I have supplied no patient data or AI-generated clinical material.

This is draft wording for discussion. It does not vary the [DCO](https://developercertificate.org/), amend existing licences or bind previous contributors. Preserve third-party rights and notices separately. Do not suggest that authorisation to inspect, analyse or map a source includes permission to redistribute it. Disclose [model assistance](model-evidence.md) in tools and upstream production, including selection, filtering, translation and editing. Investigate any uncertain origin before accepting a declaration.

## Before making text public

1. Describe the proposed scope and the evidence available without pasting unverified wording. Keep restricted source files and decisions in an approved private workspace. GitHub issues, pull requests, forks, screenshots and CI logs can all publish material.
2. For original work, establish the identity, authority and independent authorship of the contributor. Check [how the work was selected and commissioned](clean-room.md), then [the dated brief, exact draft and signed decisions](authoring.md#check-the-original-records). For adopted work, pin the source and inspect the selected field and any underlying imports. Check copyright, database rights, adaptation, commercial use, onward redistribution without a separate account, attribution and required notices. Record separate evidence for translations and edits. Do not copy comparator wording or lists into authoring.
3. A release-wide attestation must identify the issuing authority, exact release and digest, applicable fields, languages, production method, exclusions and exceptions. Retain a verifiable reference. Where only [some keys are confirmed](pilot.md#when-a-publisher-confirms-only-some-records), record them explicitly for each purpose. The [private evidence inventory](pilot.md#check-authorship-and-rights-against-the-sample) ties each [signed review](pilot.md#signed-source-record) to the sampled row and the exact statements cited. Keep issuers, evidence reviewers and clinicians separate across the batch. A licence, unchanged historical spelling, Git history or a human agreeing with generated wording cannot establish human origin alone. Hold every unsupported row.
4. Obtain independent clinical review of meaning, specificity, qualifiers, local suitability, distinctness, confusing neighbours and ambiguity. [Check candidate pairs](pilot.md#check-duplicate-candidates-across-samples) independently of individual reviews. [Compare original drafts across batches](authoring.md#compare-completed-batches) separately from the writing panel. A bilingual clinician must review translations. Resolve disagreements with a third reviewer. The custodian must verify identities, signatures, dates and independence between teams. [Pilot recommendations](pilot.md#record-the-first-500-reviews) cannot clear rights, release or assignment.

## Review of a future content pull request

Once the project approves the process, require one reviewable change per pull request. Recheck the following against the **final commit** after every update:

- The author signs off each commit. A reviewer records the scope, public reference to the rights decision, required credit, licences, exceptions and any transformations. Protect private correspondence and personal details.
- A second person with the appropriate clinical expertise records their decision, role, date, evidence, any risk and the resolution of disputes. Record conflicts of interest. Neither self-approval nor a mechanical spelling match suffices.
- Check every [origin and credit](standard.md#provenance-register) against the integrated bytes. A [clean merge](namespace-decisions.md#one-file-or-several) can put new wording beside evidence that covered the earlier wording. Verify the intended meaning independently. Exercise display, exact-language search and absence, and check [hazards](../SAFETY.md). Keep the old assignment when wording changes without a meaning change. Never reuse an identifier.
- Compare the previous creation log, changed files, activity flags and downstream notices. For two profile 1 revisions, [compare the frozen directories](../tools/README.md#reviewing-a-revision). Record the revision and snapshot hashes and check for a description moving between identifiers. Assign a new identifier only after the reviewers have cleared the meaning. Retain prior identifiers and document withdrawals. A release needs a separate safety decision.
- Decline or hold if any evidence is missing, a licence condition cannot be met, clinical origin is uncertain, the final diff differs from the reviewed one, or an unresolved safety concern remains. Escalate sensitive reports [privately](https://openhealthtechnology.org/community/security/).

## Rehearse review of the integrated revision

The [offline tool](../tools/pilot/revision.py) ties each decision to the exact Git result. Use a trusted checkout of the tool with its [Python bindings](../tools/README.md#python-313), Git with `--no-lazy-fetch` and a separate local repository with complete objects. Use **synthetic fixtures only** while the process is under discussion. The [tests](../tests/test_revision.py) include a clean merge that changes the credit for a description already edited on the target branch.

```bash
python -m tools.pilot revision prepare round-1 'HEAD^1' HEAD --repo /path/to/fixture --author writer --author editor
python -m tools.pilot revision check round-1 'HEAD^1' HEAD --repo /path/to/fixture --author writer --author editor
```

For a merge use the target first parent and the two-parent merge commit. For a linear change use the trusted earlier commit and its proposed descendant. Verify the full commit identifiers independently and preserve the history. Supply a stable alias for each contributor, including anyone resolving conflicts. The tool ignores the working tree, replacement objects and checkout filters. It extracts committed `terms/` blobs to temporary directories under `.private/pilot/`, then uses the Rust [revision comparison](../tools/README.md#reviewing-a-revision). Each snapshot needs a complete profile 1 namespace with ordinary non-executable files, at most 250,000 files and 256 MiB of content. The earlier historical assignment without a provenance record needs its own manual check.

For a merge the tool compares the common ancestor with the contributor's tip as well as the target with the integrated result. It requires one common ancestor and preservation of both parents' creation logs. If both branches added assignments since they diverged, stop and reconcile their histories independently, even if their logs agree. Never assign from separate clones. A check of the endpoints cannot inspect every intermediate commit. The [history check](#current-enforcement) remains separate.

1. Inspect the private `manifest.json`, including both sets of changes on a merge. `different_from_proposal` highlights affected concepts whose files differ from the contributor's tip. `unchanged_from_target` can indicate either a dropped change or one already present. Account for every difference, including incidental edits to credits, deleted translations and changes in formatting. Inspect the complete records at each revision privately. The manifest omits the wording.
2. Keep the order and first four fields of `rights.tsv` and `clinical.tsv`. Check rights once per affected concept and obtain clinical review for every language seen on that concept, even one removed or dropped at integration. Keep the contributors, rights reviewers and clinical reviewers separate across the entire change. Use lower-case aliases of 2 to 32 letters, digits or hyphens starting with a letter. Limit a round to 10,000 checks and 4 MiB per form.
3. Leave undecided rows blank after the fixed fields. Enter `person`, `reviewed` (UTC date `YYYY-MM-DD`, no earlier than the integrated commit), `decision` and `reason`: `recorded` with `checked`, or `hold` with `authorship`, `rights`, `credit`, `meaning`, `language`, `withdrawal`, `safety` or `uncertain`. A recorded rights decision requires a stable public HTTPS `reference`. Leave it blank elsewhere if unavailable. Never include clinical text, names or private links. Use whole seconds for active time, rework and waiting. Active time must be positive.
4. Keep a separate signed record for each assessed row, including holds. The first line must be the exact first nine fields from `manifest_sha256` through `reference`, separated by tabs, retaining empty cells, then LF. Follow it with the supporting notes, including rationale, evidence and any unresolved risks. Use UTF-8 without a byte order mark, at most 64 KiB. Retain the detached signature separately. Enter the lower-case SHA-256 of the complete record in `review_sha256` and use that digest as the filename without extension in an independent, controlled archive. No symlinks. Run `check` with `--archive /path/to/archive` once responses exist.
5. Retain the output, documents, forms and commits independently. Add `--expect` followed by the saved `inputs_sha256` to repeat a frozen check. It covers the manifest and both forms, including document digests and timings. Any change to the commits or contributors needs a new round with fresh reviews. Preserve earlier holds and resolve them explicitly.

A hold takes precedence over any pending checks. A concept counts as `recorded` only when all its checks are recorded. `additional_person_hours` includes active time and rework. The tool checks bytes and references. A custodian must verify authors, reviewer independence, signatures, actual dates, reasons, competencies and the evidence itself. Git dates and aliases cannot do this. No count grants permission to contribute, allocate, merge or release.

Use [the additional workload model](review-time.md#additional-checks) to budget these checks separately. Include every affected language and each repeated review of an updated commit.

## Current enforcement

Use a trusted checkout with complete local history and Git supporting `--no-lazy-fetch`. Verify the target and proposal independently. `python -m tools.check_content origin/main` checks the committed branch when it includes the current target. If the branches have diverged, use `python -m tools.check_content TARGET PROPOSAL --result MERGE` against a private test merge. The tool requires those exact parents in order. Pull request CI uses `HEAD^1 HEAD^2 --result HEAD`. The check ignores local Git replacement objects and uncommitted changes. It cannot tell whether the supplied target is current.

The check requires an entire `Signed-off-by` trailer value matching the author in every incoming commit affecting `terms/`, including side branches and their merges. It inspects the test merge separately. The DCO requirement also applies to code and documentation, which reviewers check separately. Git metadata cannot verify identity.

Pending R12, CI blocks changes to assignments, descriptions and existing evidence. This includes incoming commits later reverted, since Git retains their contents. The only exception is a first ordinary provenance file for an identifier in the target's committed creation log. Its bytes must survive unchanged in the proposal and the tested merge. The [history tests](../tests/test_content.py) use synthetic repositories. Namespace validation separately checks the log and the contents of the provenance records. The historic credit in this branch documents a pre-existing contribution and supplies no retrospective DCO or clinical clearance. Review any change to this check or its workflow independently.

Run the check locally before pushing. CI cannot prevent disclosure through a public branch, earlier commit, path outside `terms/`, issue or discussion. If any unapproved material has already been made public, stop and report it privately.

Before lifting the hold, the project lead and OHTF must record the agreed wording, who can accept evidence and clinical review, how to retain it, and the effective date in [Q-GOV-5](queries.md#licensing-and-governance-q-gov-). Agree the representation and allocation policy and replace the temporary check with the approved review process in a separate change. Reassess outstanding contributions on their own evidence.
