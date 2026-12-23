<!--
SPDX-FileCopyrightText: 2022-2026 Dr Marcus Baw and Baw Medical Ltd
SPDX-License-Identifier: CC-BY-4.0
-->

# Agent instructions

Open Clinical Terminology (`oct`) is an open, community-driven clinical terminology: a permanent namespace of concept identifiers plus internationalised descriptions. It is **not** a hierarchy or ontology (those are separate layers that reference `oct` identifiers), and it is **not** a clinical decision tool. The project is early and on a deliberate slow burn.

This file is the entry point for AI coding agents. Read it before changing anything.

`oct` is a Foundation Project managed by the [Open Health Technology Foundation (OHTF)](https://openhealthtechnology.org/) (legal entity: Open Health Technology CIC). The canonical repository is [github.com/ohtf/oct](https://github.com/ohtf/oct); the old `openterminology/oct` address redirects there.

## Read first

- [README.md](README.md) - public overview, governance, and licensing (much of it RFC-tagged).
- [spec/README.md](spec/README.md) - the durable design decisions and reading order. Start here for anything substantive.
- [spec/ubiquitous-language.md](spec/ubiquitous-language.md) - use these exact terms (concept, identifier, description, namespace, ontology layer, adopt, crowdsource).
- [spec/standard.md](spec/standard.md) - normative `NS` requirements and concept representation.
- [spec/roadmap.md](spec/roadmap.md) - current work as stable `R<n>` items; cite them in commits.
- `~/code/house-style/AGENTS.md` - cross-repo standards.

## Core invariants

- **Identifiers are permanent.** Once assigned, a concept identifier is never reused for a different concept and never deleted (NS003). Inactive concepts are marked inactive, not removed.
- **No AI/LLM-generated clinical content.** Never supply a concept, description, rewrite or translation. Keep model suggestions and comparison results out of independent selection, briefs, writing and decisions. Agents may help with software, documentation and authorised research. Use reproducible rules to flag gaps and route existing source wording for separate human review. See [the population plan](spec/populating-the-initial-release.md) and [model evidence proposal](spec/model-evidence.md).
- **Namespace and ontology layers stay separate.** Do not fold hierarchy into the namespace.
- **All terminology files are UTF-8.**
- **The licensing split is deliberate.** Code is Apache-2.0, data/docs are CC-BY-4.0. This intentionally diverges from the house default (AGPL + CC-BY-SA) because copyleft/share-alike would obstruct embedding a terminology in clinical systems. Do not "correct" it - see `spec/queries.md` `Q-GOV-1`.
- **New source files carry an SPDX header** (Apache-2.0 for code, `#`/`//` comment syntax); content that cannot carry one is covered in bulk by `REUSE.toml`.
- **GitHub Actions are pinned to full commit SHAs** with a `# vX.Y.Z` comment.

## Workflow

The Rust reference tool and the `oct_terminology` Python wheel share one library. Read [the command reference](tools/README.md) and [shared cases](tests/conformance/README.md) before changing behaviour.

- `./oct validate`, `./oct build --format json`, `./oct find --lang en-GB r9j3jq` - read-only operations. Use `./oct new --dry-run` for an allocation preview. Never reserve an identifier just to test it. Use temporary namespaces for tests.
- `s/up` / `s/down` - run the Zensical docs server via Docker Compose (or `zensical serve` directly).
- Preserve the existing creation log as a prefix. Each identifier has one provenance record. Check credit hashes, human authorship and rights for every description. The representation remains experimental pending `Q-REPR-*`.
- Keep local inputs and review queues in the ignored `.private/` directory, outside `terms/` and `docs/`. Never use patient data.
- Work on a descriptive branch off current `main`. Review the diff and commit each validated change locally with a conventional message and the OHTF DCO sign-off (`git commit -s`). Get approval before pushing or opening a PR. `main` is protected. After merge, verify the exact branch and preserve any local work before seeking approval to delete it.

## Before every commit

Use rustup with the committed toolchain and a Python 3.13 virtual environment with `requirements.txt` and `tools/requirements.txt`. For Python dependency changes, update the corresponding `.in` file and run `uv pip compile --universal --python-version 3.13 --no-header requirements.in -o requirements.txt` from the repository root, prefixing both paths with `tools/` for the bindings.

```sh
reuse lint            # licensing/SPDX coverage, if REUSE is installed
s/lint                # cargo fmt --all --check and workspace Clippy with -D warnings
s/test                # cargo test --workspace --locked
s/test-python         # builds and tests a fresh local wheel
./oct validate
cargo audit
zizmor --strict-collection .
s/linkcheck           # clean Zensical build, navigation and offline link checks
```

For changes to `terms/`, also run `git show main:terms/terms > .private/previous-log` in a checkout with `.private/` prepared, then `./oct validate --baseline-log .private/previous-log`. Compare meanings during review. CI checks the first parent of its test merge.

## Assurance

- Review the diff and run the applicable checks after agent changes; a green build is not evidence a terminology decision is correct.
- Terminology content is high-consequence: validate provenance and licence compatibility against an authoritative human source, never against model output. Keep the [R12 content hold](spec/contributions.md#current-enforcement). The Contributor Covenant covers conduct. A DCO sign-off alone cannot clear content.

## Governance and announcements

- `oct` follows OHTF [governance](https://openhealthtechnology.org/governance/) and its [project lifecycle](https://openhealthtechnology.org/governance/project-lifecycle/).
- **Major announcements must also be published on the OHTF website** ([openhealthtechnology.org](https://openhealthtechnology.org/)), not only in this repo. Examples: releases, lifecycle-stage changes, governance or licensing changes, and significant partnerships such as the SNOMED convergence work ([spec/snomed-convergence.md](spec/snomed-convergence.md)). The website is updated through PRs to [ohtf/openhealthtechnology.org-website](https://github.com/ohtf/openhealthtechnology.org-website). The project entry lives in `docs/projects/index.md`.
- When a change in this repo deserves an announcement, say so and offer to draft the website PR. Opening it is an externally visible action, so it needs approval (below).

## Approval required

Ask before publishing releases, deleting branches, force-pushing, changing secrets, merging external content PRs, or any externally visible action.
