<!--
SPDX-FileCopyrightText: 2022-2026 Dr Marcus Baw and Baw Medical Ltd
SPDX-License-Identifier: CC-BY-4.0
-->

# Open queries

Questions that need a human decision before the affected part of the spec becomes normative. Each has a stable code so a decision can be recorded against it. Many correspond to `RFC`-tagged sections of the root `README.md`.

## Identifiers (`Q-ID-*`)

The [R10 recommendation](namespace-decisions.md#r10-six-characters-and-a-mandatory-uniqueness-check) includes redraw costs, migration thresholds and the tests needed before changing length or adding a check.

- **Q-ID-1** - Is 6 characters the right length, given random (non-sequential) minting and the birthday-collision rate as the namespace grows? At what fill factor do collisions force a length increase, and how is that migration handled without breaking NS003?
- **Q-ID-2** - Should we use a [separate check for transcription](namespace-decisions.md#transcription-and-read-back), reserve a position within a fixed length at a cost of five bits of capacity, or rely on exact text interchange and read-back? Decide how to protect the length and namespace too. Should NS008 apply to the [qualified reference](namespace-decisions.md#can-a-bare-identifier-identify-the-namespace) and should new assignments require a letter?
- **Q-ID-3** - What is the defined behaviour on namespace exhaustion or on lengthening - are longer identifiers simply added, and is length ever significant?

## Concept representation (`Q-REPR-*`)

The [experimental profile](standard.md#3-concept-representation) tests separate language files, a shared provenance record and a permanent log. Review homonyms, language tags, evidence for translations, the [20,000-concept scale test](namespace-decisions.md#scale-test) and the [storage and merge comparison](namespace-decisions.md#one-file-or-several) before adopting the profile.

- **Q-REPR-1** - One file per locale (current: `terms/<locale>/<id>.oct`) or one file per concept holding all locales? The current layout implies the same identifier is duplicated across locale directories; reconcile with NS001/NS003.
- **Q-REPR-2** - What is the internal `.oct` file format? Fields for descriptions, active/inactive status, and provenance.
- **Q-REPR-3** - Is `terms/terms` (the creation log) the intended long-term record, or should creation/provenance live inside the concept file and/or Git history?

## Population and provenance (`Q-POP-*`)

- **Q-POP-1** - Confirm the actual, current licence of any CTV3/Read Codes distribution before ingestion. Does the specific release grant OGL terms for the code file itself, or is OGL only assumed from Crown Copyright?
- **Q-POP-2** - The reference tool requires and tests adopted or crowdsourced provenance for every concept (R5). Should the final standard adopt these fields and licence checks? What evidence suffices for [attestations covering whole releases](pilot.md#check-authorship-and-rights-against-the-sample)?
- **Q-POP-3** - Where CTV3 is adopted, is that acknowledged as an "adopt" path distinct from the clean-room crowdsourced content, so the clean-room claim remains precise?
- **Q-POP-4** - Should the [provenance register](standard.md#provenance-register) admit documented public-domain material such as the [NLM-created RxNorm names](https://www.nlm.nih.gov/research/umls/rxnorm/docs/termsofservice.html)? Agree what to record for the jurisdiction, rights basis, attribution, currency and upstream exceptions. The provisional list excludes this case. Human authorship and clinical suitability need separate evidence.
- **Q-POP-5** - Will OHTF require the [proposed clean-room record](clean-room.md) for original work? Agree the boundary, prior exposure and recusal criteria, independent roles, signatures, storage, access monitoring, retention and response to a suspected breach. Define what claim the evidence can support.
- **Q-POP-6** - Should OHTF investigate [model provenance](model-evidence.md) in an isolated non-clinical experiment? Decide which influences to exclude and who can verify them. Any change to the prohibition on model-authored clinical content needs a separate, explicit decision about the exact use, evidence, rights, attribution and safety.

## Licensing and governance (`Q-GOV-*`)

- **Q-GOV-1** - Confirm the outbound split stays Apache-2.0 (code) + CC-BY-4.0 (data/docs). This deliberately diverges from the house default (AGPL + CC-BY-SA) because copyleft/share-alike would obstruct embedding a terminology in clinical systems. Recorded here so the divergence is intentional, not drift.
- **Q-GOV-2** - ~~When does custodianship move from Baw Medical Ltd to the proposed `oct` Foundation, and what triggers it?~~ **Resolved 2026:** `oct` is managed by the Open Health Technology Foundation (OHTF), an existing foundation, not one created for `oct`. The repository is at `github.com/ohtf/oct`. Still open: whether and when copyright, trademarks, and domains formally transfer to OHTF.
- **Q-GOV-3** - Does `oct` pursue the SNOMED convergence path (an official SNOMED project using GPS as the namespace, per [snomed-convergence.md](snomed-convergence.md)), stay independent, or hedge by building only the namespace-agnostic layers until SNOMED's position firms up? Who decides, and by when?
- **Q-GOV-4** - If convergence proceeds, what happens to `oct`'s own identifier namespace - frozen, continued in parallel, or mapped into GPS/SCTIDs? NS003 (identifiers are never deleted) constrains the answer: any identifiers already minted must remain resolvable forever regardless of path.
- **Q-GOV-5** - Will the project lead and OHTF adopt the [DCO and terminology evidence proposal](contributions.md) for R12? Agree reviewers, record retention, effective date and the process for earlier contributions. A separate CLA would require OHTF agreement.
- **Q-GOV-6** - Who will take responsibility for [clinical safety](../SAFETY.md) and authorise the [clinical pilot](clinical-pilot.md)? Agree the intended use, regulatory assessment, risk ownership, stopping rules and disclosure process before involving participants. A comparative study also needs permission for its specific comparator.

## Codelist registry (`Q-REG-*`)

The [R14 design](registry.md) includes draft policies for offline testing. The following decisions are needed before operating a registry.

- **Q-REG-1** - Who operates the registry and who can take over if the operator fails? Agree custody of the namespace, index, releases, transparency log and notices. Test restoration and handover of trust before launch.
- **Q-REG-2** - Do clinicians and analysts agree with the [version rules](registry.md#5-artefact-model), including a major change for any change to effective membership?
- **Q-REG-3** - How should the registry work with [FHIR package registries and openEHR CKM](registry.md#3-prior-art)? Choose between references, adapters, federation and ingestion for each format.
- **Q-REG-4** - Which licences can publishers use for each kind of artefact and its dependencies? Decide whether the registry requires open reuse, including adaptation, or lets consumers filter by licence. The draft assumes open redistribution throughout the graph.
- **Q-REG-5** - Who can issue a [safety notice](registry.md#withdrawals-and-safety-notices) on another publisher's release? Agree confidential reporting, emergency quarantine, independent review, appeals, consumer notification and reinstatement.
