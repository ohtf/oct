# Populating the initial release

How `oct` gets its first substantial tranche of concepts **without infringing the copyright of any licensable terminology**, and without breaking the project's rule that no AI/LLM-generated clinical content enters the terminology.

## The governing constraint

Two rules pull in opposite directions and must both hold:

1. **No LLM-authored clinical content** ([project policy](../README.md#use-of-aillms-rfc)). An LLM cannot be the source of a concept or description.
2. We still want to move fast and at scale.

The resolution: **LLMs orchestrate; humans and licence-compatible corpora author.** Every concept and its canonical description must trace to either a human contributor (clean-room) or a licence-compatible source (adopted). LLMs do clustering, mapping, gap-finding, routing, and lint - never invention of clinical meaning.

## A. Licence-compatible seed corpora

Candidates to *adopt* from, each requiring a provenance record and a licence check on the **current** release before use (do not assume yesterday's licence still applies):

- **CTV3 / Read Codes** (Crown Copyright, potentially OGL) - a strong English clinical spine. Caveat: historically distributed via NHS TRUD under terms that are not automatically OGL; confirm the exact licence on the specific file before adopting.
- **NHS Data Dictionary and dm+d** - inspect the [exceptions for Information Standards](https://www.datadictionary.nhs.uk/notices/terms_and_conditions.html), [TRUD account condition](https://isd.digital.nhs.uk/trud/users/guest/filters/0/licence/1) and third-party rights separately. A public statistical extract does not clear the underlying dictionary.
- **OBO Foundry ontologies** - verify each release, its imported content and each selected field. [The pilot](pilot.md) screens native preferred names in two CC0 releases and a separately checked selection of OBI labels. No hierarchy enters the namespace.
- **NCI Thesaurus** - [screened preferred names](pilot.md#investigations-and-findings) only. Exclude partner content, staging systems and instruments. Check individual provenance even where the term source says NCI.
- **Wikidata** - use structured CC0 data to locate primary evidence. Check revisions for automated contributions and copied descriptions.
- **WHO classifications and LOINC** - exclude from development unless expressly authorised. Check the [WHO digital agreement](https://icd.who.int/en/docs/icd11-license.pdf) and [LOINC licence](https://loinc.org/kb/license) before considering any other use.

Exclude SNOMED CT and GPS from authoring. A cross-map or curated subset may itself be subject to licensing conditions even if descriptions are removed. Check both endpoints and distribution rights separately.

## B. Where LLMs and agents are safe (and powerful)

1. **Mapping and de-duplication at scale** - cluster candidate labels across corpora and propose "these strings denote the same concept" for human confirmation. The reference tool's `similar` command is v0 of this.
2. **Gap analysis** - "which concepts in this OGL corpus have no `oct` equivalent yet?" Massively parallel triage into a human-reviewed queue.
3. **Translation candidates** - flag concepts lacking a description in a target language and show only verbatim, licence-compatible source wording for a bilingual clinician to assess.
4. **Consistency and QA** - UTF-8 enforcement, identifier-collision detection, orphan detection, schema lint. Pure engineering, zero copyright exposure - this is the `validate`/`build` half of the tooling.

Agents may retrieve existing descriptions and route them for review. Only human authors supply missing wording, including rewrites and translations. Record provenance and obtain human sign-off.

## C. Provenance discipline

Every adopted concept records, at minimum: source name, source identifier, source licence, retrieval date, and whether the content was taken verbatim or transformed (and how). Keep clean-room contributions separable from adopted content (see [Q-POP-2 and Q-POP-3](queries.md#population-and-provenance-q-pop-)).

## D. Suggested sequence

1. Test the [candidate pilot](pilot.md) and [coverage benchmark](coverage.md) in isolation. Neither mints a permanent identifier.
2. Confirm the [representation](standard.md#3-concept-representation) (R9), provenance register (R5) and contribution agreement (R12).
3. Trace a bounded set of candidates to human authors and confirm the rights and intended meaning of each before adoption. Measure time, disagreements and exclusions. Rehearse the [clean-room process](clean-room.md) with non-clinical fixtures. The [original authoring pilot](authoring.md) requires a separate team and prior agreement on the controls.
4. Consider CTV3 once the exact release and downstream rights have been confirmed in writing (Q-POP-1).

The population milestone is [R1](roadmap.md#terminology-population).
