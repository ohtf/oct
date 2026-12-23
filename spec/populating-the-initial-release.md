# Populating the initial release

**No AI-generated clinical content.** Trace every concept and each description, including alternatives and translations, to human authors. Check their authority, rights and intended meaning separately. The [R12 content hold](contributions.md#current-enforcement) applies to both routes below.

## Two routes to a concept

1. **Crowdsource original work.** A commissioner and clinicians establish the service need independently. Record how they chose, distinguished, grouped and omitted meanings as well as how they wrote the descriptions. Keep the [commission](clean-room.md) separate from research, adoption and evaluation. No model suggestions, comparator material, ranked gaps or study tasks may inform the brief or the work.
2. **Adopt existing work.** Verify who chose the meaning, who wrote each field and what the publisher can license. Keep the source, edits, permissions and required credit attached to every contribution. A person checking, editing or translating borrowed material cannot turn its origin into independent authorship.

Research can inform funding and study design. It cannot supply a list for writers to reproduce. The [project policy](../README.md#use-of-aillms-rfc) applies even if a model is open, runs locally or cites sources. The [model evidence proposal](model-evidence.md) records what would need to change.

## A. Sources to investigate

All six [pilot selections](pilot.md) remain on hold. Check the exact release, field and earlier material it inherits. Permission to inspect or compare a source may be narrower than permission to adapt it and redistribute it commercially.

- **CTV3 / Read Codes** - check the [specific release](https://isd.digital.nhs.uk/trud/users/guest/filters/0/categories/9/items/19/releases), account terms, predecessor rights, retirement and any restrictions on reuse of Information Standards. Check the [pathology subset](laboratories.md) separately. Crown copyright alone establishes no grant.
- **NHS Data Dictionary and dm+d** - inspect the [exceptions for Information Standards](https://www.datadictionary.nhs.uk/notices/terms_and_conditions.html), [TRUD account condition](https://isd.digital.nhs.uk/trud/users/guest/filters/0/licence/1) and third-party rights separately. A public statistical extract does not clear the underlying dictionary.
- **OBO Foundry ontologies** - verify each release, its imported content and each selected field. [The pilot](pilot.md) screens native preferred names in two CC0 releases and a separately checked selection of OBI labels. No hierarchy enters the namespace.
- **NCI Thesaurus** - [screened preferred names](pilot.md#investigations-and-findings) only. Exclude partner content, staging systems and instruments. Check individual provenance even where the term source says NCI.
- **Orphanet** - check the [English preferred names and their history](pilot.md#check-eight-orphanet-releases). A published expert decision needs tracing through to the released field. Assess each other language separately.
- **RxNorm** - investigate only the selected `RXNORM` names from unrestricted [Current Prescribable Content](pilot.md#check-19-rxnorm-releases). Trace constituent sources and name assembly. The [public-domain question](queries.md#population-and-provenance-q-pop-) remains open.
- **Wikidata** - use structured CC0 data to locate primary evidence. Check revisions for automated contributions and copied descriptions.
- **WHO classifications and LOINC** - exclude from development unless expressly authorised. Check the [WHO digital agreement](https://icd.who.int/en/docs/ICD11-license.pdf) and [LOINC licence](https://loinc.org/kb/license) before considering any other use.

Exclude SNOMED CT and GPS from authoring. A cross-map or curated subset may itself be subject to licensing conditions even if descriptions are removed. Check both endpoints and distribution rights separately.

## B. What tools can do

1. **Software and documentation.** Agents can assist with code, tests, documentation and authorised analysis. Review the exact inputs and outputs. Keep private records and restricted material out of prompts and external services.
2. **Adoption research.** Use reproducible rules to flag possible duplicates and missing languages and route existing fields for review. `similar` finds text neighbours. The [translation queue](pilot.md#triage-published-translations) shows source wording to bilingual reviewers. Neither establishes equivalence. Preserve the original bytes and the selection rule. Do not let an unaudited model decide inclusion, omission, order or grouping.
3. **Quality checks.** `validate` and `build` check structure, encoding and recorded credits. They cannot verify independent selection, clinical meaning or permission.

If a model or an excluded input influences a decision or draft, [stop and investigate](clean-room.md#stop-and-investigate). Withhold unresolved work. Do not ask a writer to paraphrase it.

## C. Provenance discipline

Use the [provenance register](standard.md#provenance-register) for the concept and every description. Check the exact signed records, including exceptions, in independent custody before publishing a reference. Keep the two origins distinguishable, including on a concept whose descriptions have different sources. Decisions on acceptable evidence and licences remain open in [Q-POP](queries.md#population-and-provenance-q-pop-).

## D. Suggested sequence

1. Test the [candidate pilot](pilot.md) and [coverage benchmark](coverage.md) in isolation. Neither mints a permanent identifier.
2. Agree the [representation and identifiers](namespace-decisions.md) (R9 and R10), evidence for the provenance register (R5), [contribution process](contributions.md) (R12) and [safety responsibilities](../SAFETY.md).
3. Trace a bounded set of candidates to human authors and confirm the rights and intended meaning of each before adoption. Measure time, disagreements and exclusions. Rehearse the [clean-room process](clean-room.md) with non-clinical fixtures. The [original authoring pilot](authoring.md) requires a separate team and prior agreement on the controls.
4. Consider CTV3 once the exact release and downstream rights have been confirmed in writing (Q-POP-1).

The population milestone is [R1](roadmap.md#terminology-population).
