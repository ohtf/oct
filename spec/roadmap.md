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

- [~] **R9 - Finalise concept representation (`standard.md` §3)** - resolve one-file-per-locale vs one-file-per-concept, define the `.oct` file format, and specify per-concept provenance fields. Blocked on `Q-REPR-*`.
- [ ] **R10 - Specify identifier length/checksum/exhaustion behaviour** - close `Q-ID-*`.

## Tooling

- [~] **R2 - Port the `oct` CLI to Rust** - house `rust-cli` shape (thin `main.rs` over `lib.rs`, `clap` derive, `--format text|json`), offering a Python FFI/bindings surface. Current Python/Click `tools/oct.py` is the interim reference implementation.
- [ ] **R11 - Complete the tool's specified commands** - `validate` (duplicates, UTF-8, orphans), `build`, and `find --lang`, per `tools/.spec.md`. Applies to whichever implementation is current.
- [ ] **R4 - Conformance suite** - shared fixtures/expected outputs so the Rust port and any other implementation validate against the same behaviour rather than by hand.

## Terminology population

- [ ] **R1 - Populate the initial release** - stand up the first substantial body of terminology via the adopt + crowdsource strategy in `populating-the-initial-release.md`.
- [ ] **R5 - Provenance register** - a per-concept record of adopted-vs-crowdsourced origin and, for adopted content, the upstream source and licence. Make it a required, tested field.
- [ ] **R3 - Agentic mapping/gap-analysis pipeline** - scaled de-duplication, gap analysis, and translation triage that propose to humans and never author clinical content.

## Ontology layer / codelists

See [snomed-convergence.md](snomed-convergence.md) for the strategic context: these items retain full value whether `oct` stays independent or converges with a SNOMED-official namespace effort.

- [ ] **R13 - Specify the codelist format** - a versioned, nestable codelist artefact (codelists may contain codelists) as the first concrete ontology-layer artefact, namespace-agnostic so entries may reference `oct` identifiers, SCTIDs (e.g. via GPS), or both. Converge with the embryonic `.codelist` spec in the `sct` project rather than forking a second format.
- [~] **R14 - Design the codelist registry / package-manager model** - publisher accounts, versioned releases, a declarative resolvable dependency manifest, and crowdsourced quality signals (downloads, citations, maintainers, freshness). Design document first ([registry.md](registry.md), drafted); implementation later.

## Governance / content

- [ ] **R12 - Contributor Covenant / CLA** - formalise the contribution-licensing terms the README describes, so external content PRs (e.g. GitHub #24) have a clear provenance and licensing gate before merge.

## House-Style Audit

Audit date: 2026-12-22. Baseline: `e97430c`. `HS-` numbers track maintenance work independently of the `R` milestones. Standards reviewed: repository setup and presentation, agents, commits, security, licensing, dependencies, CI, testing, clinical safety, scripts, specs, writing, UI and docs.

The agent guides point to one set of instructions. The spec separates the namespace from ontology layers and records open decisions. The Pages workflow pins actions by commit, REUSE passes and the clean Zensical build uses local fonts. The home page links to the attribution guide, whose canonical URL matches the sitemap.

### P1 - Identifier integrity and CI

- [x] **HS-1 - Prevent identifier reuse across locales.** `tools/oct.py` serialises creation within a checkout and checks historical assignments and locale files. `tests/test_mint.py` covers concurrent writers and custom destinations. Separate clones still require integration review.
- [x] **HS-2 - Run checks before merge.** `.github/workflows/ci.yml` checks REUSE, Zensical, workflows and Python tests including the joined records from PR #24. The GitHub ruleset `Protect main` requires both jobs and blocks deletion and force pushes.
- [x] **HS-3 - Limit Pages permissions.** `.github/workflows/deploy-docs-to-ghpages.yml` restricts write permissions to deployment, disables credential persistence and supports manual runs and site-specific path filters.
- [x] **HS-4 - Cover both Python environments in dependency updates.** Both `requirements.txt` files contain pinned resolutions. `.github/dependabot.yml` covers both pip directories and Actions with weekly minor and patch groups, cooldowns and separate major updates.

### P2 - Contributor workflow and documentation

- [ ] **HS-5 - Fix and test documentation navigation.** `mkdocs.yml` links to `README.md`, producing a missing `./README.md` target on the built home page. Eight Markdown files are absent from the nav, including `docs/specification/README.md`. Done when the specification link resolves to the intended current document and CI checks navigation, built links and justified exclusions, including the archived conversation.
- [ ] **HS-6 - Make the contribution checks visible.** `docs/contributors/how-to-contribute.md` is a placeholder. Document the OHTF DCO, private reporting route, R12 status and R5 provenance requirements. Done when a contributor can prepare a scoped, signed-off change and a reviewer can identify the human evidence needed before accepting terminology. Link the organisation’s existing security policy.
- [ ] **HS-7 - Make setup reproducible from a clone.** `README.md` shows the docs install alone, `docs/developers/tooling.md` is unfinished and R11 points to an ignored `tools/.spec.md`. Done when a clean checkout has a tested CLI quick start with prerequisites and expected output, a link to the public docs and a tracked reference for the planned commands. Keep the early status and intended use prominent.
- [ ] **HS-8 - Correct cross-references in the spec.** `spec/populating-the-initial-release.md` refers to absent PR003 and Q3 and points to R7 and R10 for representation and population. Done when these references resolve to the relevant policy, queries, R9 and R1, with existing identifiers preserved.
- [ ] **HS-9 - Keep disposable files out of contributions.** `.gitignore` misses the editor history, Caddy state and binary seen in PR #24, plus linked worktrees and browser output. Done when `git check-ignore` covers those paths, local agent output and `.private/` while test sources and shared configuration remain trackable. Document local commits, push approval and branch cleanup in `agent-instructions.md`.

### P3 - Routine maintenance

- [ ] **HS-10 - Document and simplify Compose wrappers.** `s/up` and `s/down` discard arguments and `s/README.md` gives no usage. Done when the wrappers forward arguments, propagate exit status and document ports, prerequisites and the image removal behaviour of `s/remove-containers-and-images`.
- [ ] **HS-11 - Align project discovery links.** `mkdocs.yml` and `docs/attribution.md` still use the former repository address. GitHub lists the HTTP homepage and no topics. Done when generated source links and attribution point to `ohtf/oct`, the homepage uses HTTPS and relevant topics are set.

### Exceptions and scope

- Retain Apache-2.0 for software and CC-BY-4.0 for original data and docs, with separate third-party notices. See Q-GOV-1.
- Rust release tooling, desktop apps, presentations and skill packaging are not applicable to the current Python tool and documentation site. Reassess Rust gates with R2 and clinical safety documentation before any patient-facing use.
