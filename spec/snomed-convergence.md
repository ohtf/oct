<!--
SPDX-FileCopyrightText: 2022-2026 Dr Marcus Baw and Baw Medical Ltd
SPDX-License-Identifier: CC-BY-4.0
-->

# SNOMED convergence and the GPS development

> Status: strategic notes, not normative. Records the implications for `oct` of (a) the release of the SNOMED Global Patient Set (GPS) and (b) a 2026-09 conversation between Marcus Baw, Rory Davidson (SNOMED CT CTO), and Ed Cheetham (NHS England) about a simpler, SNOMED-compatible terminology built from a namespace + codelists + a package registry. Open decisions arising from this are tracked in [queries.md](queries.md) (`Q-GOV-3`, `Q-GOV-4`).

## What GPS provides

Keep building the independent namespace while testing `sct` and `oct` together at the codelist layer. The [expanded Global Patient Set](https://forums.snomed.org/t/2026-snomed-ct-global-patient-set-gps-production-release/1064) is useful for opaque identifier lookup. A UK deployment would still need UK content. In the [English GP test](coverage.md#exact-identifier-lookup-in-gps), 85.64% of distinct identifiers were present, but they accounted for only 46.05% of recorded additions.

The [content guide](https://docs.snomed.org/implementation-guides/gps-implementation-guide/global-patient-set-content) and the `Readme.txt` shipped with `SnomedINTL_GPSRelease_PRODUCTION_20260101T120000Z.zip` describe the January 2026 **International Edition**. The package supplies the identifier, status, fully specified name and US English preferred term for all active concepts and those inactivated since the January 2012 transition. It does not supply the UK extensions, complete synonyms, translations, relationships, logical definitions or historical associations. Some identifiers that originated in extensions are now in the International Edition. Check the actual file.

The [download portal](https://www.snomed.org/gps), the package notice checked on 23 December 2026 and the [technical guide](https://docs.snomed.org/implementation-guides/gps-implementation-guide/technical-application) specify **CC BY-ND 4.0**. There is [conflicting guidance for 2026](https://conf.spaces.snomed.org/wiki/spaces/RMT/pages/1140229294/SNOMED+International+Global+Patient+Set+GPS+package+Implementation+Guide+-+2026): version 1.0, dated 16 October 2025 on a page marked published 28 July 2026, says CC BY 4.0 and permits derivatives. Those dates cannot settle which grant applies. Use the package notice pending written clarification for these exact bytes. Check each other release independently.

[CC BY-ND 4.0, sections 2 to 4](https://creativecommons.org/licenses/by-nd/4.0/legalcode.en) allows sharing unchanged material in whole or part with the required credits and notices. Necessary technical format changes alone do not create an adaptation. The licence permits making adaptations privately and withholds permission to share them. Incorporating a substantial part into a new database with its own sui generis rights can make that database adapted material. Check partner rights separately. Preserve the package and its notices unchanged. Do not infer permission to distribute an extended namespace, a translation or an annotated subset.

Global Patient Set © 2026 International Health Terminology Standards Development Organisation (SNOMED International). SNOMED CT® was originally created by the College of American Pathologists. The [local comparison](coverage.md#exact-identifier-lookup-in-gps) used the unmodified January 2026 file for identifier and status lookup. Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

## Why this matters to `oct`

The September conversation explored a stable namespace with separately curated lists, as in [the OCT standard](standard.md#2-namespacehierarchy-separation-rfc). It was exploratory. Neither an institutional commitment nor permission to publish content follows from that conversation.

For a known cohort, a fixed list can reproduce membership if the terminology editions and every dependency are also fixed. A mutable child list changes the result. A list alone cannot supply logical definitions, postcoordination or reasoning. Test independently whether lists meet the needs of each use case.

## The strategic fork

The GPS development creates two possible futures for `oct`, and they differ mainly in **who owns the namespace**:

- **Independent path** (status quo): `oct` mints its own identifiers (`standard.md` §1) and remains a fully open, CC-BY namespace with no dependency on SNOMED International's permission or governance.
- **Convergence path**: a sanctioned project could use SNOMED CT identifiers and separately licensed national content. Obtain written terms for creating concepts, turnaround, extensions, translation, distribution across jurisdictions, offline use, successor organisations and continued resolution of existing OCT identifiers before changing course.

### Governance context: why SNOMED moves slowly

Rory described SNOMED International's constitution as "like the UN", with a **General Assembly** of member nations. That structure plausibly explains the internal tension visible in the GPS/IPS artefacts: individual leaders (evidently including the CTO) can want greater openness, but assembly-style governance implies a high need for consensus and possibly effective vetoes, so openness advances only as fast as the most reluctant members allow. Terms of reference for the General Assembly have not been reviewed; that would clarify what a sanctioned "new thing" would actually need approved, and by whom.

### The FHIR precedent

The most encouraging analogy: **FHIR emerged from within HL7** as a new lightweight standard under a fully open licence (CC0), at a moment when HL7v3 had become so complex nobody could understand it and HL7v2 was adopted but incomplete. The structural parallel is close: SNOMED's hierarchy, ECL, and postcoordination play the role of v3's complexity; the GPS plays the role of v2's partial adoption. FHIR shows that an incumbent SDO can host a radically simpler, radically more open sibling without destroying itself - and that the sibling can become the main event. "All of `oct` inside SNOMED" is the FHIR play. It also shows what made that work: a small motivated team, a genuinely open licence from day one, and developer-first ergonomics - which is exactly what the registry design ([registry.md](registry.md)) must deliver.

Cautions on the convergence path, so enthusiasm doesn't obscure them:

- A GPS download gives the recipient no authority to issue new SNOMED CT identifiers. An authorised extension has its own arrangements.
- An official project would depend on SNOMED governance and priorities. The earlier [GPS and IPS analysis](https://pacharanero.github.io/sct/gps-ips/) gives background. Check current package terms before relying on any earlier account.
- GPS supplies two English text fields per concept. Test UK usage and bilingual review independently.

## The hedge: invest in the namespace-agnostic parts

The correct response to the fork is not to pick a side now but to notice which `oct` work retains full value in **both** futures:

1. **The [codelist format](codelists.md)** - an offline subset shared with `sct` and a proposed extension for qualified references. Publishing any particular list needs a separate rights check.
2. **The registry and package-manager model** - publisher accounts, versioned releases, declarative resolvable dependency manifests, and crowdsourced quality signals (downloads, citations, maintainer count, last-updated). This is the genuinely novel piece from the conversation and is entirely namespace-agnostic.
3. **Provenance discipline** (`R5`, `populating-the-initial-release.md`) - required per-artefact provenance applies identically to codelists as to concepts, and is what makes a registry trustworthy rather than merely popular.
4. **Tooling** (`R2`, `R11`) - validate/build/find over concepts and codelists, regardless of whose identifiers appear inside.

Work that is namespace-*specific* (identifier length/checksum decisions, `Q-ID-*`; minting) continues, but should be recognised as the part at risk of being superseded if the convergence path wins - and as the insurance policy if it doesn't.

## What `oct` must not do

- Keep SNOMED CT and GPS out of [authoring](populating-the-initial-release.md), including prompts, candidate selection and gap lists. This is an OCT independence safeguard. The GPS technical guide supports standalone identifier exchange, validation and display without an Affiliate licence. It directs users to the full licensed release for semantic analysis, hierarchy-based selection, terminology-driven analytics and reasoning.
- Do not assume that an identifier-only map or list may be published. The [International Affiliate Licence, Appendix A and sections 2 to 4](https://www.snomed.org/_files/ugd/b17a0e_eb9ad064a1774ccaa7e53000b108afd5.pdf) addresses cross-maps, subsets and extensions. Check the terms actually accepted, [UK National Release terms](https://isd.digital.nhs.uk/trud/users/guest/filters/0/categories/26/items/101/licences), both endpoints, intended use and territories. Obtain written clearance before building or distributing a bridge. Keep any authorised map separate, with versions, direction, uncertainty and review history. An [AI position statement](https://www.snomed.org/_files/ugd/900274_eaad325e79654a63af8fb454186d614e.pdf) or [research fee exemption](https://www.snomed.org/fee-exemptions) cannot supply that clearance.
- Do not present `oct` to SNOMED as a competitor. The framing that worked in the conversation is the Mike Mulligan/Mary Anne one: reverent of the existing technology, taking it with us, not "move fast and break stuff".
