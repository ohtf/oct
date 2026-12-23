# Open Clinical Terminology (`oct`)

An open namespace of permanent clinical concept identifiers with descriptions in multiple languages. Independent ontology layers can group those identifiers for specific uses.

[![CI](https://github.com/ohtf/oct/actions/workflows/ci.yml/badge.svg)](https://github.com/ohtf/oct/actions/workflows/ci.yml)

**Early research project. One assigned concept. Do not use in patient care.** Read the [safety limitations](SAFETY.md), [coverage benchmark](spec/coverage.md) and [source pilot](spec/pilot.md). Unreviewed source rows stay outside the namespace.

## Quick start

On Linux with Git, Bash, a native linker and [rustup](https://rustup.rs/), run the reference tool from the checkout. The first build downloads the pinned Rust toolchain and locked dependencies.

```bash
git clone https://github.com/ohtf/oct.git
cd oct
rustup toolchain install --no-self-update
./oct validate --format json
```

Expected result for the initial namespace:

```json
{"active":1,"concepts":1,"valid":true}
```

Use `./oct find --lang en-GB r9j3jq` for a read-only lookup or `./oct new --dry-run` to preview an assignment. A real `new` reserves a permanent identifier. The [reference guide](tools/README.md) covers commands, Python bindings and tests.

## Documentation

Read the [public docs](https://openterminology.org/), [specification](spec/README.md), [roadmap](spec/roadmap.md) and [contribution guide](docs/contributors/how-to-contribute.md). See [documentation setup](docs/developers/docs-setup.md) to check a local site.

The [Open Health Technology Foundation (OHTF)](https://openhealthtechnology.org/) manages [ohtf/oct](https://github.com/ohtf/oct). [Sponsorship](https://github.com/sponsors/bawmedical) supports development. [Apache-2.0 covers code and CC-BY-4.0 covers original data and documentation](LICENSE.md). Third-party materials keep their own notices, including the code of conduct and fonts.

## Design Philosophy <kbd>[RFC](#rfcs)</kbd>

Each of the following decisions is open for discussion and debate:

- **Open and free**: Anyone can use, adapt and redistribute OCT's original terminology under CC BY 4.0 with attribution.

- **Clinically Relevant**: The terminology will focus on concepts that are relevant to clinical practice, ensuring that it meets the needs of healthcare professionals.

- **Namespace-Hierarchy Separation**: `oct` will focus on defining a namespace of concept identifiers and internationalised descriptions. The hierarchical relationships between concepts will be managed by separate ontologies that reference `oct` concept identifiers.

- **Community-Owned**: The development of the terminology will be driven by the community, with contributions from a diverse group of stakeholders.

- **Implementable**: The terminology will be designed to be easily implementable in clinical systems, with a focus on simplicity and usability. Its design will reinforce high data quality and interoperability, while minimising barriers to adoption and contribution.

## Strategy <kbd>[RFC](#rfcs)</kbd>

I have been told that creating a new clinical terminology is impossible, or just pointless because of the dominance of some existing terminologies.

However, I believe that an open and free terminology can fill a gap in the current landscape. The strategy for developing `oct` is:

0. **If we don't start, it will never happen.** Hence, we are starting **now**.

1. **Crowdsource**: Anyone may contribute to the terminology, following a transparent and open process.

2. **Adopt**: Existing open works which have a compatible license may be incorporated into `oct`.


## Getting Involved

To discuss anything about `oct` please use the [`oct` Category of openhealthhub.org](https://openhealthhub.org/c/oct/58) - this is a good starting point for discussions, questions, and suggestions as well as learning about the project and connecting with existing contributors.

If things need to be changed, raise this as an **Issue**, including as much clarity and reasoning around the proposed change as possible. Ideally, link to relevant discussions on openhealthhub.org, and/or relevant sections of the terminology itself

Discuss proposed changes to the terminology before sharing text. Clinical contributions await the [R12 decision](spec/contributions.md).


# Specification

For ease of referring to specific parts of the specification, each requirement is given a code eg NS001.


## Namespace

See the [current standard](spec/standard.md) and [original discussion](https://github.com/ohtf/oct/issues/1).

One of the key functions of a clinical terminology is to provide a namespace of concept identifiers. Each concept in the terminology will have a unique identifier, which can be used to reference the concept in clinical systems. Below are some of the key properties of the concept identifiers in `oct`, which have led to the choice of the identifier format used.

#### NS001 **Unique** - each identifier must uniquely identify a single concept within the terminology.

#### NS002 **Non-semantic** - the identifier does not convey any meaning about the concept it represents.

#### NS003 **Persistent** - once assigned, an identifier will never be reused for a different concept, and will never be deleted. Inactive concepts will be marked as such, but their identifiers will remain in use.

#### NS004 **Short** - the identifier should be as short as possible, to make it easy to use and remember.

#### NS005 **Human-communicatable** - it should be possible for humans to communicate the identifier verbally without ambiguity or confusion.

#### NS006 **URL and filename-safe** - the identifier should be safe to use in URLs and filenames without requiring special encoding.

#### NS007 **Future-proof** - the identifier namespace should be large enough to accommodate a vast number of concepts, to avoid running out of identifiers in the future.

#### NS008 **Recognisable** - the identifier format should be recognisable as belonging to `oct`, to avoid confusion with identifiers from other terminologies.


## Namespace-Hierarchy Separation <kbd>[RFC](#rfcs)</kbd>

Trying to achieve both a permanent namespace **and** a comprehensive logical hierarchy over time has proven to be an intractable problem for existing clinical terminologies. `oct` aims to address this by separating the namespace of concept identifiers from the hierarchical relationships between concepts.


## Licensing <kbd>[RFC](#rfcs)</kbd>

The licensing model is subject to community discussion and agreement. The initial RFC proposal is as follows:

- `oct` is designed as open public infrastructure.

- `oct` is composed of several types of work: software, data, documentation, and branding.

Licenses have been selected to balance openness, protection of contributors, and sustainability.

| Component                                                        | License                                                                                                    | Description                                                                                                                         |
| ---------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| **Software code**                                                | [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0)                                          | A permissive open-source license providing patent protection and compatibility with commercial and open projects.                   |
| **Terminology data**                                             | [Creative Commons Attribution 4.0 International (CC-BY 4.0)](https://creativecommons.org/licenses/by/4.0/) | Allows full reuse of the `oct` terminology content, including commercial use, provided proper attribution is given.                 |
| **Documentation & specifications**                               | [CC-BY 4.0](https://creativecommons.org/licenses/by/4.0/)                                                  | Ensures educational materials and technical documents remain open and citable.                                                      |
| **Project name and logo (“Open Clinical Terminology”, “`oct`”)** | Trademark protection                                                                                       | The `oct` name and logo will be trademarked to prevent misleading forks or impersonation. Forks must use a different name and logo. |

---

## Attribution <kbd>[RFC](#rfcs)</kbd>

When redistributing or building on `oct` materials under CC-BY 4.0, attribution must include:

- The project name: **Open Clinical Terminology (`oct`)**
- A link to the canonical repository or website
- A statement of any modifications made

#### Example

> This work includes content from [Open Clinical Terminology (`oct`)](https://github.com/ohtf/oct), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). No changes were made.

## Community contributions <kbd>[RFC](#rfcs)</kbd>

Sign off each commit under the [OHTF Developer Certificate of Origin](https://openhealthtechnology.org/community/dco/) using `git commit -s`. Contributors retain copyright and license their original work under the relevant project licence. The [Contributor Covenant](docs/code-of-conduct.md) covers conduct.

New terminology contributions are on hold pending the [R12 evidence and licensing decision](spec/contributions.md). Discuss the scope first. Keep unverified or restricted wording private. See [how to contribute](docs/contributors/how-to-contribute.md) and the [safety limitations](SAFETY.md).

## Decision-Making <kbd>[RFC](#rfcs)</kbd>

`oct` values open, consensus-driven decision-making.  
In case of disputes, decisions default to the principle of **maximising openness and interoperability**. Final decisions rest with the BDFL (Benevolent Dictator For Life).

## Protection Against Hostile Forks

`oct` welcomes forks for innovation and experimentation, but reserves the right to defend the **`oct` name and identity**.

- Forks may not use the names _“Open Clinical Terminology”_, _“`oct`”_, or the official logo without written permission, which can be obtained by contacting the maintainers.

- The canonical version is maintained under the [`ohtf`](https://github.com/ohtf) GitHub organisation, managed by the Open Health Technology Foundation, and represented by the Steering Committee.

- Transparent governance and visible contributor credit ensure the community recognises the authentic lineage of the project.

## Commercial Use <kbd>[RFC](#rfcs)</kbd>

Commercial organisations are encouraged to build upon `oct` data and software.  
They must:

- Preserve attribution under CC-BY 4.0
- Avoid using the `oct` trademarks in ways that imply official endorsement

Collaborations that benefit the open ecosystem are actively encouraged through open governance participation. We welcome contributions from commercial entities that align with `oct`'s open principles.

## Foundation

`oct` is managed by the **[Open Health Technology Foundation (OHTF)](https://openhealthtechnology.org/)**, a neutral, long-term home for open-source health software. The legal entity is Open Health Technology CIC, a community interest company registered in England and Wales. This fulfils the project's long-standing intention to place `oct` under a non-profit foundation rather than any single company, using an existing trusted organisation instead of a foundation created specifically for `oct`. `oct` follows OHTF [governance](https://openhealthtechnology.org/governance/) and its [project lifecycle](https://openhealthtechnology.org/governance/project-lifecycle/), where it is currently at the Incubating stage.

Copyright in existing content (2022-2026) remains as recorded in each file's SPDX header, held by Dr Marcus Baw and Baw Medical Ltd. Dr Marcus Baw continues as project lead.

Major project announcements are also published on the OHTF website, [openhealthtechnology.org](https://openhealthtechnology.org/), and to the [OHTF mailing list](https://openhealthhub.org/t/open-health-technology-foundation-cic-start-here-join-the-mailing-list/3094).

## Use of AI/LLMs <kbd>[RFC](#rfcs)</kbd>

**No AI-generated clinical content.** Each concept and every description, including rewrites and translations, needs a documented human origin and permission for the intended use. Reviewing a model's suggestion cannot establish independent authorship. Keep model suggestions and comparator material out of [independent selection and writing](spec/clean-room.md).

Contributors may use AI to help with software, documentation and authorised research under human supervision. Check the inputs, results and rights before sharing anything. The [population plan](spec/populating-the-initial-release.md) separates research and adoption from original writing. The [proposal for assessing models](spec/model-evidence.md) leaves the prohibition and the R12 hold in place.

## Contact

For questions, discussions, or to get involved, please visit the [Open Health Hub `oct` Category](https://openhealthhub.org/c/oct/58) or contact the maintainers (info@openterminology.org).


## RFCs

A number of aspects of the project are still under discussion, these are labelled <kbd>[RFC](#rfcs)</kbd>. GitHub Issues or [openhealthhub.org](https://openhealthhub.org/c/oct) may be used for discussion, and when consensus is reached these sections will be updated accordingly.
