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

This is draft wording for discussion. It does not vary the [DCO](https://developercertificate.org/), amend existing licences or bind previous contributors. Preserve third-party rights and notices separately. Do not suggest that authorisation to inspect, analyse or map a source includes permission to redistribute it.

## Before making text public

1. Describe the proposed scope and the evidence available without pasting unverified wording. Keep restricted source files and decisions in an approved private workspace. GitHub issues, pull requests, forks, screenshots and CI logs can all publish material.
2. For original work, establish the identity, authority and independent authorship of the contributor. For adopted work, pin the source and inspect the selected field and any underlying imports. Check copyright, database rights, adaptation, commercial use, onward redistribution without a separate account, attribution and required notices. Record separate evidence for translations and edits. Do not copy comparator wording or lists into authoring.
3. A release-wide attestation must identify the issuing authority, exact release and digest, applicable fields, languages, production method, exclusions and exceptions. Retain a verifiable reference. The [private evidence inventory](pilot.md#check-authorship-and-rights-against-the-sample) checks the archived bytes against the sampled rows and records additional review time. A licence, unchanged historical spelling, Git history or a human agreeing with generated wording cannot establish human origin alone. Hold every unsupported row.
4. Obtain independent clinical review of meaning, specificity, qualifiers, local suitability, distinctness, confusing neighbours and ambiguity. A bilingual clinician must review translations. Resolve disagreements with a third reviewer. [Pilot recommendations](pilot.md#record-the-first-500-reviews) cannot clear rights, release or assignment.

## Review of a future content pull request

Once the project approves the process, require one reviewable change per pull request. Recheck the following against the **final commit** after every update:

- The author signs off each commit. A reviewer records the scope, public reference to the rights decision, required credit, licences, exceptions and any transformations. Protect private correspondence and personal details.
- A second person with the appropriate clinical expertise records their decision, role, date, evidence, any risk and the resolution of disputes. Record conflicts of interest. Neither self-approval nor a mechanical spelling match suffices.
- Check every [origin and credit](standard.md#provenance-register) against the integrated bytes. A [clean merge](namespace-decisions.md#one-file-or-several) can put new wording beside evidence that covered the earlier wording. Verify the intended meaning independently. Exercise display, exact-language search and absence, and check [hazards](../SAFETY.md). Keep the old assignment when wording changes without a meaning change. Never reuse an identifier.
- Compare the previous creation log, changed files, activity flags and downstream notices. For two profile 1 revisions, [compare the frozen directories](../tools/README.md#reviewing-a-revision). Record the revision and snapshot hashes and check for a description moving between identifiers. Assign a new identifier only after the reviewers have cleared the meaning. Retain prior identifiers and document withdrawals. A release needs a separate safety decision.
- Decline or hold if any evidence is missing, a licence condition cannot be met, clinical origin is uncertain, the final diff differs from the reviewed one, or an unresolved safety concern remains. Escalate sensitive reports [privately](https://openhealthtechnology.org/community/security/).

## Current enforcement

`python -m tools.check_content origin/main` checks the committed branch against an up-to-date target. In pull request CI, the two parents of the test merge identify the target and the contributor's tip. The check looks for an author-matching `Signed-off-by` trailer in each incoming commit affecting `terms/` and inspects the resulting diff. The DCO requirement also applies to code and documentation, which reviewers check separately. Git metadata cannot verify identity.

Pending R12, CI blocks changes to assignments, descriptions and existing evidence. This includes incoming commits later reverted, since Git retains their contents. The only exception is a first provenance record for an existing assignment. The new file must remain identical in the contribution and the tested merge. Namespace validation separately rejects unassigned records. The historic credit in this branch documents a pre-existing contribution and supplies no retrospective DCO or clinical clearance. Review any change to this check or its workflow independently.

Run the check locally before pushing. CI cannot prevent disclosure through a public branch, earlier commit, path outside `terms/`, issue or discussion. If any unapproved material has already been made public, stop and report it privately.

Before lifting the hold, the project lead and OHTF must record the agreed wording, who can accept evidence and clinical review, how to retain it, and the effective date in [Q-GOV-5](queries.md#licensing-and-governance-q-gov-). Agree the representation and allocation policy and replace the temporary check with the approved review process in a separate change. Reassess outstanding contributions on their own evidence.
