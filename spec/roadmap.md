<!--
SPDX-FileCopyrightText: 2022-2026 Dr Marcus Baw and Baw Medical Ltd
SPDX-License-Identifier: CC-BY-4.0
-->

# `oct` roadmap

Domain and engineering milestones as stable, citable items. Refer to items by code (`complete R2`, `implements R4`); never renumber or reuse a code.

Legend: `[x]` done, `[~]` in progress / partial, `[ ]` not started.

## Guiding principles (not tasks)

- Permanent, stable identifiers are the one guarantee `oct` must never break (see `standard.md` NS003).
- No AI/LLM-generated clinical content; provenance is recorded, not assumed (see `populating-the-initial-release.md`).
- Namespace and ontology layers stay separate.

## Foundations

- [x] **R6 - Migrate durable design decisions into `spec/`** - this folder.
- [x] **R7 - House-style hygiene** - SHA-pinned CI actions, SPDX headers + `REUSE.toml`, `LICENSE.md` detectable by GitHub.
- [x] **R8 - Thin `AGENTS.md`** - read-first order (this `spec/`), invariants, and validation commands, with vendor-neutral `agent-instructions.md` and a `CLAUDE.md` pointer.

## Standard

- [~] **R9 - Finalise concept representation** - [experimental profile 1](standard.md#3-concept-representation) implements one assignment with separate language files and shared provenance. Tested [storage, restoration and conflicting edits](namespace-decisions.md#one-file-or-several) against a single-file alternative and [ambiguous descriptions](alternatives.md#repeated-and-shared-descriptions) across nine languages. `Q-REPR-*` requires human agreement before adoption.
- [~] **R10 - Specify identifier length/checksum/exhaustion behaviour** - [proposal and measurements](namespace-decisions.md), exact resolution, retry tests, [transcription checks](namespace-decisions.md#transcription-and-read-back), [overlap with other namespaces](namespace-decisions.md#can-a-bare-identifier-identify-the-namespace) and a migration rehearsal in place. The [read-back and recognition exercises](read-back.md) have run with simulated responses only. Human testing and decisions on `Q-ID-*` remain open.

## Tooling

- [x] **R2 - Port the `oct` CLI to Rust** - [reference tool and Python bindings](../tools/README.md) share a library. The original command paths delegate to it.
- [x] **R11 - Complete the tool's specified commands** - `validate`, `build`, `find --lang` and `missing --lang` are part of the [tracked command reference](../tools/README.md).
- [x] **R4 - Conformance suite** - the executable and Python wheel run the [same fixtures and expectations](../tests/conformance/README.md).

## Terminology population

- [~] **R1 - Populate the initial release** - [46,585 candidates from six sources](pilot.md), [independent human authoring](authoring.md), [source and review capacity estimates](review-time.md) and [clinical evaluation tools](clinical-pilot.md) available. No pilot row is an approved concept. Human evidence, rights, clinical review and R12 are required before adoption.
  - Rehearse the [clean-room process](clean-room.md) before commissioning any work. Verify [original contributions and neighbouring drafts across completed batches](authoring.md#compare-completed-batches). Keep all source comparisons with the independent team.
  - Review [the evidence for model assistance](model-evidence.md) under Q-POP-6. No model or clinical exception is approved.
  - Time [commissioning through the last audit](review-time.md#one-audited-round), then the panel. Budget for [evidence, duplicate checks and integrated review](review-time.md#additional-checks) separately. The [combined illustration](review-time.md#combined-illustration) uses assumed rates throughout.
  - Trace the wording of [individual published expert decisions](pilot.md#what-two-expert-publications-establish) and [changes between releases](source-history.md). The two papers checked do not cover the sampled identifiers.
  - Test a shared budget across [four settings](settings.md) and [mental health as a fifth](mental-health.md). See [GP and GPS](coverage.md), [emergency care](emergency.md) and [medicines](medicines.md) for the underlying counts.
  - Check the limits of published aggregates in [community care](community.md), [admitted care](hospital.md), [diagnostic centres](centres.md) and [laboratory lists](laboratories.md). Compare [measurement and action sources](measurements.md), [alternative descriptions](alternatives.md) and [MeSH](mesh.md) separately from the review pools.
- [x] **R5 - Provenance register** - [required, tested per concept and per description](standard.md#provenance-register). Evidence and rights still require review.
- [x] **R3 - Agentic mapping/gap-analysis pipeline** - the [pilot](pilot.md) screens possible OCT matches, [duplicate candidates across pools](pilot.md#check-duplicate-candidates-across-samples) and translation gaps, stages source wording for humans and checks independent decisions. No step authors clinical content or approves adoption.

## Ontology layer / codelists

See [snomed-convergence.md](snomed-convergence.md) for the strategic context: these items retain full value whether `oct` stays independent or converges with a SNOMED-official namespace effort.

- [x] **R13 - Specify the codelist format** - [portable `.codelist` profile and proposed extension](codelists.md) for nested lists and multiple namespaces. The offline Rust and Python resolver shares [classic examples](../tests/conformance/codelists/) with `sct`. Adoption of the extension in `sct` is separate.
- [x] **R14 - Design the codelist registry / package-manager model** - [publisher identity, versions, quality signals and safety notices](registry.md) with [offline manifest and lockfile cases](../tests/conformance/registry/). [Operating policy and clinical agreement](queries.md#codelist-registry-q-reg-) remain open. Registry implementation is separate.

## Governance / content

- [~] **R12 - Contributor Covenant / CLA** - [DCO and terminology evidence proposal](contributions.md), [private evidence inventory](pilot.md#check-authorship-and-rights-against-the-sample), [review of the integrated revision](contributions.md#rehearse-review-of-the-integrated-revision) and interim CI hold in place. Project lead and OHTF decision pending (Q-GOV-5), including for existing proposals such as GitHub #24.

## House-Style Audit

Audit date: 2026-12-22. Baseline: `e97430c`. `HS-` numbers track maintenance work independently of the `R` milestones. Standards reviewed: repository setup and presentation, agents, commits, security, licensing, dependencies, CI, testing, clinical safety, scripts, specs, writing, UI and docs.

The agent guides point to one set of instructions. The spec separates the namespace from ontology layers and records open decisions. The Pages workflow pins actions by commit, REUSE passes and the clean Zensical build uses local fonts. The home page links to the attribution guide, whose canonical URL matches the sitemap.

### P1 - Identifier integrity and CI

- [x] **HS-1 - Prevent identifier reuse across locales.** `src/assignments.rs` serialises creation within a checkout and checks historical assignments, locale files and provenance. Concurrent writers and custom destinations are tested in Rust and Python. Separate clones still require integration review.
- [x] **HS-2 - Run checks before merge.** `.github/workflows/ci.yml` checks REUSE, Zensical, workflows and Python tests including the joined records from PR #24. The GitHub ruleset `Protect main` requires both jobs and blocks deletion and force pushes.
- [x] **HS-3 - Limit Pages permissions.** `.github/workflows/deploy-docs-to-ghpages.yml` restricts write permissions to deployment, disables credential persistence and supports manual runs and site-specific path filters.
- [x] **HS-4 - Cover both Python environments in dependency updates.** Both `requirements.txt` files contain pinned resolutions. `.github/dependabot.yml` covers both pip directories and Actions with weekly minor and patch groups, cooldowns and separate major updates.

### P2 - Contributor workflow and documentation

- [x] **HS-5 - Fix and test documentation navigation.** [Project specification](../docs/specification/README.md) links to the current standard. CI runs `s/linkcheck` on a clean build, including the named exclusion for the historical conversation.
- [x] **HS-6 - Make the contribution checks visible.** [Contributor instructions](../docs/contributors/how-to-contribute.md) cover the OHTF DCO, private reporting, R12 status and independent checks on R5 evidence.
- [x] **HS-7 - Make setup reproducible from a clone.** [Quick start](../README.md#quick-start), [developer setup](../docs/developers/tooling.md) and [command reference](../tools/README.md) checked with a fresh Linux clone, Rust and Python 3.13.
- [x] **HS-8 - Correct cross-references in the spec.** [The population plan](populating-the-initial-release.md) links to the content policy, Q-POP queries, representation (R9) and population (R1).
- [x] **HS-9 - Keep disposable files out of contributions.** `.gitignore` covers the editor history and Caddy artefacts from PR #24, worktrees, local agent output, browser output and `.private/`. `agent-instructions.md` records the local Git workflow.

### P3 - Routine maintenance

- [x] **HS-10 - Document and simplify Compose wrappers.** The three wrappers forward arguments and exit status. See [the scripts guide](../s/README.md) for prerequisites, loopback ports, mounted directories and image removal.
- [~] **HS-11 - Align project discovery links.** Built source links point to `ohtf/oct` on `main` and [attribution](../docs/attribution.md) uses the canonical address. GitHub settings still need approval for the HTTPS homepage and relevant topics.

### Exceptions and scope

- Retain Apache-2.0 for software and CC-BY-4.0 for original data and docs, with separate third-party notices. See Q-GOV-1.
- The Rust tool and Python wheel are local research builds. Public release automation and clinical deployment remain out of scope.
