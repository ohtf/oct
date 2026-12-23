<!--
SPDX-FileCopyrightText: 2022-2026 Dr Marcus Baw and Baw Medical Ltd
SPDX-License-Identifier: CC-BY-4.0
-->

# Registry and package manager for Clinical Knowledge Artefacts

R14 proposes a package manager for [portable codelists](codelists.md). A consumer must be able to answer two questions independently: which exact members did this analysis use, and has any part of that selection since been withdrawn? The first answer comes from an immutable lockfile. The second requires current notices, including notices for indirect dependencies.

**Design for review.** The [offline examples](../tests/conformance/registry/) and their [contract tests](../tests/test_registry.py) use synthetic drafts. No registry, account service, publication, signing service or clinical approval process is running. `oct codelist` reads local files only. Decisions `Q-REG-1` to `Q-REG-5` remain open.

## 1. Scope

The first design covers one `.codelist` per package. A clinical knowledge artefact is a versioned, reviewable unit of clinical knowledge for software. Other formats would have their own validation and change rules:

- **Codelists** - nested selections using one or more namespaces.
- **FHIR artefacts** - ValueSets, CodeSystems and ConceptMaps inside existing Implementation Guide packages.
- **openEHR artefacts** - archetypes and templates maintained in the Clinical Knowledge Manager.
- **Maps** - directional assertions with editions, conditions and [rights at both endpoints](snomed-convergence.md).
- **Calculator inputs** - exact numerator and denominator codelists used during validation.

Start with references to external catalogues. Ingest a format only after agreeing its licence, system identity, dependency and review semantics. Never silently translate external clinical content into OCT.

## 2. Design principles

1. A published coordinate always names the same bytes and dependency graph. A correction needs a new version. Never reassign a coordinate, even after a legal takedown. Retain a reason and digest where lawful. Report unavailable content explicitly.
2. Publish only material cleared for open redistribution at every level. Keep access-controlled datasets, licence keys, private account details and patient records outside the public registry, its logs and its mirrors. Obtain consent for public attribution. A publisher's licence field cannot grant rights in a dependency.
3. Separate immutable releases from withdrawals, endorsements and safety notices. A successful reproduction must never suppress a current warning.
4. Require attributable publishing, independent review evidence and verification of each clinical reference in its declared release. There is no automatic deployment of a new selection.
5. Make public downloads anonymous and mirrorable. Support local verification of an exported snapshot with a visible expiry date.

## 3. Prior art

| Feature | Reference | Application |
| --- | --- | --- |
| Sparse HTTP index, no DB needed to resolve | crates.io sparse index / Go module proxy | Resolution metadata as static JSON files by name prefix; CDN-cacheable |
| Trusted publishing via OIDC | PyPI (pioneer), now npm/RubyGems | No long-lived API tokens; CI proves its identity per-publish |
| Keyless signing + transparency log | Sigstore (cosign, Rekor) | Every publish signed and logged in an append-only public log |
| Build provenance attestations | SLSA / npm provenance | "This artefact was built from commit X of repo Y by workflow Z" |
| Publisher scopes | npm `@scope/name` | Separates identically named packages from different publishers |
| Yank semantics | crates.io | Extended with [safety notices](#withdrawals-and-safety-notices) |
| Package format for health IG content | FHIR npm packages | Where an artefact *is* FHIR, publish in FHIR-package-compatible form so existing FHIR tooling consumes it unchanged |
| Community curation of codelists | OpenCodelists (OpenSAFELY), LambdaConsult, CALIBER | Prior art for codelist metadata and review workflow, not for distribution |
| DOI per release | Zenodo/DataCite | Makes artefacts citable in research; citations become a quality signal |

Test compatibility against [FHIR packages](https://hl7.org/fhir/packages.html), [OpenCodelists](https://www.opencodelists.org/docs/) and the [openEHR Clinical Knowledge Manager](https://ckm.openehr.org/ckm/) before specifying an adapter. Interoperability and rights must be demonstrated separately.

## 4. Publisher identity

### Accounts and scopes

Each person has a stable account with verified contact details, multifactor authentication and auditable recovery. A scope is a publisher name such as `@example`, distinct from a terminology namespace. Require [slugs](codelists.md#file-contract) for the scope and package name. Reserve institutional names pending verification. Record control changes without rewriting earlier attribution. Suspend disputed scopes during review. Never reissue a retired name.

An individual can maintain a project. An organisation needs two owners for recovery and changes of control. Owners manage membership. Maintainers submit revisions. Reviewers independently attest to the exact scope, intended use and content digest. A publisher can release only an attested build. The registry safety team can quarantine a release independently of its publisher. Separate the author and clinical reviewer on every release, including personal projects. A clinical reviewer needs the relevant expertise and authority.

### Publish a revision

1. Register an authorised workflow with its issuer, repository, environment, protected ref and scope. Use short-lived credentials limited to that job and package. Revoke the binding and audit affected versions on loss of control.
2. Bind the payload and dependencies to an immutable source revision, publisher, licence evidence, upstream releases, transformations, credits, jurisdiction, intended use, misuse, review date and next review. Record the reviewer, scope, date, outcome and digest for each attestation. Apply the [contribution rules](contributions.md) to OCT material.
3. Verify the entire graph against the authorised terminology snapshots. Require the exact identifiers, displays, status, resolution of pending entries and warnings, and sign-off on the effective membership diff. Confirm distribution rights for the selection and every field. Stop on any missing evidence. Publishing requires a future approved profile with reviewed sign-offs. The current `draft` profile is ineligible.
4. Sign, verify, log and atomically expose the release only after all dependencies and notices are available. Reserve each coordinate once. A repeated identical request returns the existing record. Reject different bytes under an existing coordinate.

### Identity signals

Distinguish a registered publisher, verified institutional control (for example, a dated DNS proof), and endorsement by a named body. Scope endorsements to the exact versions, jurisdiction and intended use they cover. Display their issue, expiry and revocation dates. None replaces review of the particular release or the consumer's local safety assessment.

## 5. Artefact model

Identify releases by registry origin and `@scope/name@major.minor.patch`. For profile 1 use stable [SemVer](https://semver.org/) triples only, compared numerically. Reject leading zeroes, build tags and prereleases. Keep the package version separate from the codelist format, its integer revision and each terminology edition. The package name matches the file's `id`.

| Minimum change | Example |
| --- | --- |
| Major | Any change to effective membership, including additions and changes inherited from children. Changed clinical meaning, inclusion criteria, intended use, jurisdiction or terminology edition. |
| Minor | A new reviewed translation with the same meaning or new machine-readable metadata, with unchanged membership and intended use. |
| Patch | A correction to non-clinical metadata, such as a contact URL. |

Use the highest applicable category. Treat uncertain clinical impact as major pending review. A new code can change the cohort as much as a removed one. A correction to a display can change a selection even where membership is identical. `Q-REG-2` needs clinical agreement before use. No version change bypasses the diff.

Each published package declares every direct include, in source order, as a local slug, exact child coordinate and descriptor digest. Map `base` and `base.codelist` to the same slug. Verify a one-to-one match against `includes`. A parent must be republished to adopt a new child. A diamond may share a node only if both paths give the same binding. Reject cycles, unbound includes, inconsistent releases or two coordinates competing for one slug in a graph. Never search a second registry or silently rename a file.

## 6. Distribution architecture

- `index/<scope>/<name>.json` enumerates versions and descriptor digests. `sha256/<digest>` holds immutable bytes of descriptors, payloads and verification bundles. Descriptors refer to the exact file size and SHA-256 of the original bytes. Exclude executable content and install hooks.
- Sign releases using a maintained [Sigstore](https://docs.sigstore.dev/) implementation. Verify issuer, workflow identity, log inclusion, descriptor and payload against independently configured trust roots. Record the verifier and trust policy version. A digest alone cannot establish who published something.
- A signed, expiring snapshot binds the index and `notices.json` to a monotonically increasing sequence and issue time. Use an established update framework such as [TUF](https://theupdateframework.io/) for metadata freshness, delegation and key rotation. Reject rollback, missing versions and inconsistent snapshots. Track the highest verified sequence outside the mirror.
- Mirror static files and verification evidence together. Keep the origin identity even for an offline copy. Test restoration, handover of governance and notice updates before launch. Quarantine incomplete or expired imports. Search, account administration and publication use a separate service.

### Withdrawals and safety notices

The append-only notice stream carries a stable notice ID, sequence, issue time, issuer, affected coordinates and digests, reason, required action, severity, review contact and optional replacement coordinate. A later signed event can supersede a notice. Preserve both. Accept confidential reports through a private route and keep identifiable details out of public notices. The operator records who investigated, notified consumers and authorised reinstatement. Pending `Q-REG-5`, treat credible high-risk reports as grounds to quarantine immediately and investigate independently.

| Condition anywhere in the graph | New resolution | Reproduce a historical result | Current-use audit |
| --- | --- | --- | --- |
| Deprecated, successor available | Warn | Warn | Warn, propose a separate diff |
| Yanked or past `review_by` | Exclude | Isolated replay with warning if lawful | Block |
| Safety recall | Exclude | Quarantine, investigation only | Block, notify local safety lead |
| Missing, invalid or expired notice snapshot | Stop | Isolated replay only with previously verified evidence and unknown current status | Block |
| Invalid signature, changed bytes, prohibited use or legal removal | Stop | Stop | Block |

Apply the strictest outcome to every affected parent. A review is valid through the stated UTC calendar date. Record the audit time, sequence and outcome separately from the lockfile. A deployment must declare an audit owner, maximum notice age and local stop procedure. Check before use, periodically thereafter and on receipt of a notice. Test a recall through a mirror and a transitive dependency. Notify known consumers directly and expose an anonymous feed for others. Downloads cannot establish who is still using a version. Never silently substitute a successor or roll back to an unverified version.

## 7. Tooling

### CLI (the task runner)

Proposed commands for a separate Rust package manager. These names describe responsibilities. They are not commands in the current `oct` binary.

```text
init            scaffold manifest in current repo
add @scope/name[@range]
resolve         propose a complete new lockfile and diff
install         require a reviewed lockfile, verify bytes and current notices
update          propose changes within the manifest, never apply them
audit           report yanks, safety notices, passed review-by dates, licence conflicts
validate        check schema, permissions, review evidence and terminology snapshots
diff a b        show changes to effective membership, displays, editions and dependencies
build           expand nested codelists to a flat, deduplicated set for consumption
publish         validate, sign, push
yank --reason   withdraw from new resolution, with machine-readable reason
login / whoami
```

`diff` compares two locked graphs. `audit` checks the current status of an existing graph without changing it.

### Manifest and lockfile

See the [consumer manifest](../tests/conformance/registry/manifest.json) and [expected lockfile](../tests/conformance/registry/lock.json). Both are UTF-8 JSON. Reject duplicate keys, unsupported profiles, unknown fields and empty policies. Examples are reduced to the resolution fields for an offline exercise. They have no signatures, real terminology bindings or permissions and must fail a publication check.

1. Require one registry origin, purpose, jurisdiction, explicit publisher and licence allowlists, permitted systems and root requirements. Each requirement is an exact version or a closed lower and open upper bound within a major version, with the next major allowed as the exclusive endpoint. Pin each system slug to its authoritative URI, edition, release and snapshot digest. Reject conflicts rather than guessing from an identifier.
2. Against one verified snapshot, order roots lexically and eligible versions highest first. Expand exact child bindings in declared order. Backtrack on a dependency conflict to the next eligible root version. Choose the first whole graph satisfying every constraint. Report unsatisfied paths if none exists. Fail immediately on corrupt or unauthenticated data. Never use a fallback version to hide a verification error. Apply the [R13 limits](codelists.md#composition) and stop after 10,000 attempted root version assignments. On exhaustion return an error without a partial lock.
3. Stage only declared files in an empty directory. Check names, sizes, source digests, revisions, licences, scope, evidence and system bindings on **every** path. Run R13 composition. For each root, record SHA-256 of its ordered UTF-8 `qualified-reference`, tab, `display`, LF rows, with an empty list encoded as zero bytes. Tabs and line breaks are forbidden in either field. Keep source hashes too. A change to review metadata can leave this membership digest unchanged.
4. Record the manifest digest, origin, resolver and profile versions, snapshot, roots, exact graph, original file and descriptor digests, system bindings, policy and evidence digests. Write a candidate lock atomically after successful verification. Store the reviewed lock with the consumer's source. For replay use only the locked graph. Reject missing or extra nodes, digest mismatches, policy changes and drift in effective results. A new index must never rewrite an existing lock.
5. Review the effective diff by qualified reference: additions, removals, changed displays, order and source changes. Show changed editions, context, exclusions, unresolved decisions, dependencies, withdrawals and rights separately. Identify affected roots even if only a child changed. Record review of each proposed lock and keep the prior one for audit.

The [test cases](../tests/conformance/registry/cases.json) exercise numeric version ordering, range boundaries, withdrawals, a shared indirect dependency, effective member order and the decision table. `@example/qualified` selects 1.10.0 ahead of 1.9.0. Its direct child `classic` includes `base` both directly and through `left`. A notice on the pinned `base` affects the whole selection. Even a clear notice record would leave this example ineligible for publication: it is a draft with pending reviews.

### Proposed CI

- A **GitHub Action** (and GitLab component) for publishers: on tag push, validate -> build -> publish via trusted publishing, no secrets to configure. Pin by SHA per house style.
- A consumer-side action: `audit` in CI so a yanked or safety-noticed dependency fails the build - this is how safety notices actually reach running systems.
- A repository template: manifest, sample codelist, review checklist and publish workflow. A merged PR alone cannot establish clinical review or permission to publish.

## 8. Trust and quality signals

Show status and notices first, followed by scope, named reviewers, evidence and unresolved limitations. Display these community signals separately with an observation date and collection method. Never convert popularity into an assurance rating.

| Signal | Count and limitation |
| --- | --- |
| Citations | Distinct citing works with a verified link to this release. Show ambiguous project-level citations separately. |
| Dependants | Distinct public packages with an exact dependency, excluding the publisher's own test packages. Private and offline consumers remain unknown. |
| Maintainers | Active maintainers and verified publisher identity, with last activity. Distinguish reviewers from maintainers. |
| Freshness | Last content change, terminology edition, last clinical review and next review. Downloads and documentation edits cannot renew a review. |
| Downloads | Completed primary registry downloads over 30 days, excluding known automation and retries where measurable. Mirrors, caches and repeat downloads make this a poor proxy for use. Discard raw identifiers after aggregation. |

Allow attributed corrections and challenges to any signal. Preserve the moderation history. Missing evidence is unknown, never a zero or an implicit endorsement.

## 9. Naming

Requirements: meaningful to clinicians *and* developers, short CLI-friendly form, not already a major package/registry name, no trademark landmines (avoid "SNOMED" in the community name; if it becomes official it can live at `packages.snomed.org` regardless of branding).

Shortlist:

- **Formulary** (CLI `formulary`) - the original recommendation. Check that it does not imply medicine-specific scope or approval of every entry.
- **Vademecum** (CLI `vade`) - the pocket handbook clinicians carry; charming, international (Latin), but harder to spell and say.
- **Dispensary** (CLI `dispense`) - the place you get exactly what was prescribed; good verb form, slightly long.
- **Compendium** (CLI `comp`) - BNF-ish resonance ("Compendium of Clinical Knowledge Artefacts"); `comp` is a crowded abbreviation.
- **Mary Anne** - homage to the steam shovel from the meeting's analogy; lovely story, too obscure to self-explain.

Whatever the choice, check the name against crates.io/PyPI/npm/GitHub orgs and domain availability before committing; that check has not been done yet.

## 10. Open questions

- **Q-REG-1** - Governance of the registry itself: who operates it, and what happens to the namespace if the operator fails? (Escrow of the static index + transparency log makes community resurrection possible; say so explicitly.)
- **Q-REG-2** - Is the SemVer-for-clinical-meaning mapping in §5 right? Needs review by working clinicians and analysts, not just developers.
- **Q-REG-3** - Relationship to FHIR package registries and openEHR CKM: publish adapters, federate, or ingest? Interop posture per §3, but the mechanics are undecided.
- **Q-REG-4** - Licence floor for published artefacts: require an OSI/CC licence field always; do we *mandate* openness (e.g. CC-BY or freer) or merely surface the licence and let policy filter?
- **Q-REG-5** - Moderation and clinical-harm reporting: who can trigger a safety notice on someone else's artefact, and by what due process?
