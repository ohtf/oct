<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# What do alternative descriptions add?

Adding 28,440 alternatives to the [six sources](pilot.md) raised the share of English GP additions with matching wording from 1.80% to **3.04%**. Ten identifiers accounted for 84.31% of the gain. A review of alternatives needs to check which existing matches become ambiguous too. Keep the [two samples](pilot.md#record-the-first-500-reviews) unchanged. No alternative enters the candidate count, authoring, review forms or namespace.

## General practice

Each cell gives the number of GP identifiers with matching spelling and the share of estimated additions within that row in [2025-26](coverage.md#english-general-practice). Some small differences are grouped. The nine include the [three measurement and action sources](measurements.md) for comparison only. The final column requires a unique match on both sides after adding alternatives to all nine.

| GP population | Six, preferred | Six, expanded | Nine, preferred | Nine, expanded | Nine, expanded and unique |
| --- | ---: | ---: | ---: | ---: | ---: |
| All 174,909 | 4,880 (1.80%) | 6,889 (3.04%) | 5,286 (15.85%) | 7,436 (17.71%) | 5,871 (11.73%) |
| Current top 20,000 | 883 (1.80%) | 1,177 (3.03%) | 1,082 (15.90%) | 1,438 (17.76%) | 1,231 (11.75%) |
| Earlier top 20,000 | 882 (1.80%) | 1,179 (3.03%) | 1,077 (15.91%) | 1,437 (17.78%) | 1,226 (11.76%) |
| Disorder | 3,146 (33.37%) | 4,846 (44.48%) | About 33% | About 44% | 3,885 (38.17%) |
| Finding | 291 (2.74%) | 359 (3.26%) | About 3% | About 3% | 330 (3.06%) |
| Observable entity | Below 0.1% | Below 2% | 167 (32.77%) | 188 (35.87%) | 160 (22.33%) |
| Procedure | 154 (0.09%) | 188 (0.12%) | 383 (0.68%) | 516 (1.10%) | 447 (0.96%) |

Use both activity states and the [GP comparison rules](pilot.md#how-much-does-the-spelling-rule-change-the-result): remove one final suffix, normalise to NFC, fold case and collapse whitespace. Count each GP identifier once, regardless of how many sources match. Check uniqueness across the full year and all source identifiers in that selection before any rank, group or evidence filter. Repetition within one source identifier counts once here. The earlier ranking uses 2024-25. The sources are from 2026, so the wording comparison is retrospective.

- **Six sources.** Of the 2,009 additional GP matches, 969 also agreed verbatim after suffix removal and 1,848 agreed when folding only the first character. These two tests accounted for just 0.126 and 0.325 percentage points of the 1.233-point gain. Almost all the gain for observations required folding case throughout, even where the historical wording agreed.
- **Gains and losses.** The six started with 3,743 unique matches. They gained 1,865 and lost 188, leaving 5,420 (2.81%). The nine started with 4,071, gained 2,000 and lost 200. Among observations the number of unique matches rose but the share of additions they accounted for fell from 22.78% to 22.33%.
- **CMO alone.** The observation share rose from 26.18% to 34.35%, but the share with unique matches rose only from 22.76% to 22.80%. Inspect ambiguity and case before estimating how much a synonym collection would help users.

The [rounding and suppression bounds](coverage.md#english-general-practice) put the overall expanded shares within 3.0357% to 3.0372% for six sources and 17.7112% to 17.7157% for nine, rounded outwards. These intervals cover only count uncertainty. A shared string can refer to different meanings. A missing spelling can hide a valid alternative or a composed answer.

The [separate MeSH comparison](mesh.md) adds screened English strings to both expanded selections. Against the nine, the number of unique GP matches rose while the volume they represented fell. The distinction matters for review priorities.

## Emergency care and laboratory lists

Use the five national [A&E fields](emergency.md#how-much-of-the-wording-do-the-six-sources-share) in 2025-26. Each cell gives matching identifiers and their share of coded counts in the field, with small counts omitted or grouped. Retain codes without a display in the denominator. Count an identifier seen in several fields just once per spelling when testing uniqueness across the five fields.

| Field | Six, preferred | Six, expanded | Nine, preferred | Nine, expanded | Nine, expanded and unique |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chief complaint | 45 (47.78%) | 53 (52.37%) | About 48% | About 52% | 47 (50.28%) |
| First diagnosis | 1,191 (22.81%) | 1,838 (25.76%) | About 23% | About 26% | 1,574 (22.03%) |
| Secondary diagnosis | 911 (28.94%) | 1,403 (32.75%) | About 29% | About 33% | 1,200 (28.18%) |
| Investigation | Below 1% | Below 1% | Below 1% | About 26% | About 25% |
| Treatment | Below 1% | Below 1% | Below 1% | Below 1% | Below 1% |

With nine sources, a few additional investigation identifiers accounted for about a quarter of the 59,794,972 coded counts. The comparison included wording from a pattern file. Requiring the preferred and alternative wording to agree across four releases removed this gain. Shares for small groups and small differences are deliberately coarse to reduce [disclosure by subtraction](publication.md#disclosure-review). “Below 1%” includes zero. Recheck the distinction between a procedure, request and result in the [clinical study](clinical-pilot.md).

On the [Scottish lists](laboratories.md), the six rose from nine to 11 matching spellings out of 112. The nine rose from nine to 13. These lists give no volumes.

## Which alternatives counted?

Start from the exact preferred selection for each source. For the six, verify identity against the original harvest. Screen the alternative text for outer whitespace, missing or unprintable text and the [precautionary hold flags](pilot.md#investigations-and-findings). Read no new RxNorm fields. Use each publisher's stated scope for comparison only. Check the provenance of each description independently before any proposal.

| Source | Preferred | Identifiers with alternatives | Alternative lines |
| --- | ---: | ---: | ---: |
| SYMP | 895 | 160 | 241 |
| DOID | 12,468 | 7,084 | 15,080 |
| Orphanet, English | 6,316 | 4,707 | 10,483 |
| RxNorm | 21,093 | 0 | 0 |
| OBI | 1,092 | 236 | 279 |
| NCI Thesaurus | 4,721 | 1,240 | 2,357 |
| CMO | 4,133 | 1,513 | 2,413 |
| MMO | 853 | 225 | 388 |
| MAxO | 1,930 | 1,448 | 4,396 |
| Unit Ontology, separate control | 573 | 286 | 418 |

1. **OBO files.** Use plain, untyped `synonym` lines ending in `EXACT []` on active native classes. Exclude qualifiers, references and other scopes. For SYMP and DOID check equality including repeats with the plain `hasExactSynonym` assertions in each [editor file](pilot.md#trace-symp-and-doid-names) before excluding any text. All 242 and 15,123 agreed respectively.
2. **Orphanet.** Read only direct `SynonymList/Synonym` entries in the declared language on selected disorder records with an eligible preferred name in that language. Check each list count. Exclude English fallbacks for all other languages.
3. **OBI.** Require the same `IAO_0000118` entries in both files by native subject, literal, English or absent language tag and multiplicity. The editor annotation on the class cannot establish who wrote each alternative.
4. **NCI.** Check that the asserted `P90` literals on each selected class are exactly the targets of its `P90` annotations in each [asserted OWL edition](pilot.md#trace-the-investigations-sample). Use the untagged text. In 26.11e there were 7,282 distinct subject and text pairs with 7,298 annotations. Sixteen pairs had more than one. Require `P384=NCI`, no subsource and the expected preferred `PT` on each current class. Of 2,456 `P383=SY` annotations, exclude 76 on classes with a different `P384` or any `P386` on an earlier `P90`, then 23 hold flags. The earlier evidence concerned 446 classes. Nine preferred texts and seven `SY` texts themselves occurred under such an annotation on the same class. Of the 2,357 remaining alternatives, 1,532 had both the same `PT` and `SY` wording on the same identifier at all four dates. This checks those roles only, independently of the [full historical candidate screen](review-time.md#what-survives-repeated-checks).
5. **Measurement and action sources.** Check the same native identifier, active preferred name and plain exact alternative in all [four releases](measurements.md#how-much-depends-on-the-evidence-rule). The stable counts were CMO 711, MMO 109 and MAxO 624. Also requiring the current marker, no preferred hold flag and, for MAxO, an alternative found only in the editor file left 696, 109 and 268 respectively. Excluding direct reference flags too left 389, 105 and 107. Across all 4,396 MAxO alternatives, 2,356 occurred in the editor file only, 2,039 in the pattern file only and one in both. Check each exact assertion separately from the location of the preferred name.

The `additional_from_` counts refer to new matches beyond **all** preferred names in that comparison. Subsets and sources can overlap. Adding sources can move a spelling from an additional match to a preferred one. A stable pair establishes neither unchanged meaning nor authorship.

## Repeated and shared descriptions

[Profile 1](standard.md#identity-and-descriptions) rejects repetitions on one identifier and shared active descriptions across identifiers in a language. Test the actual Rust lookup key, verbatim spelling, NFC with whitespace folded but case retained, and the Python comparison key. The latter uses full case folding. Its aggregate collision counts agreed with profile 1 here, although the functions differ on [synthetic cases](../tests/test_alternatives.py). These are separate tests of possible input, with no assignments.

| Population | Shared spellings, preferred only | Shared with alternatives, retaining case | Shared with alternatives, profile 1 | Identifiers sharing a spelling | Identifiers with repeated lines |
| --- | ---: | ---: | ---: | ---: | ---: |
| Six English sources | 1,289 | 1,521 | 3,805 | 4,901 | 24 |
| Nine English sources | 1,375 | 1,582 | 3,961 | 5,189 | 33 |
| Unit Ontology | 0 | 21 | 32 | 70 | 1 |

Only the second results column retains case. The others use profile 1. In the six, 1,020 shared spellings involve just one preferred description and 1,496 occur only as alternatives. There are 71,186 distinct keys and 4,923 identifiers with either problem. In the unit control up to five identifiers shared a key, compared with three using verbatim text. Keep case and original text visible and require explicit review of homonyms. Never merge on the lookup key.

The eight additional [Orphanet packs](pilot.md#triage-published-translations) yielded 71,673 alternative lines. Exclusions: 3,603 English fallbacks, 106 without a usable preferred name, 47 with unsuitable text and 53 hold flags, applied in that order. Assess each language separately. Only Portuguese had a shared preferred spelling (one). Adding alternatives gave shared spellings in all nine languages.

| Language | Preferred | Alternative lines | Shared spellings, profile 1 | Identifiers with repeated lines |
| --- | ---: | ---: | ---: | ---: |
| English | 6,316 | 10,483 | 20 | 0 |
| Czech | 6,002 | 9,007 | 20 | 2 |
| German | 6,316 | 10,000 | 25 | 5 |
| Spanish | 6,314 | 9,714 | 2 | 2 |
| French | 6,316 | 9,785 | 25 | 0 |
| Italian | 6,279 | 9,028 | 30 | 56 |
| Dutch | 6,316 | 11,257 | 24 | 6 |
| Polish | 6,078 | 7,841 | 22 | 106 |
| Portuguese | 6,299 | 5,041 | 20 | 16 |

## Reproduce privately

Install the [Python bindings](../tools/README.md#python-313) for this checkout. Obtain the [Orphanet packs separately](pilot.md#orphanet-packs). Only `fetch` uses the network. The [register](../tools/pilot/releases.py) pins 47 inputs (457,409,457 bytes including the retained Scottish sections). The [reader](../tools/pilot/alternative_sources.py) completes all selections before the [comparison](../tools/pilot/alternatives.py) opens any NHS file. Output contains only aggregate counts, descriptions of scope and file digests. Keep all originals private.

```bash
python -m tools.pilot fetch alternatives
python -m tools.pilot alternatives > .private/pilot/results-alternatives.json
```

## Source notices

See the [six sources, dates, citations and licences](pilot.md#source-notices) and [measurement, action and unit notices](measurements.md#sources-and-rights). Used the stated releases and fields for local selection, history and spelling checks. Omitted other fields. No source records distributed. The conflicting CMO and MMO licence notices remain unresolved.

ORPHAcode.org: Data and tools to implement the Orphanet nomenclature of rare diseases. © INSERM 1999. Available on [www.orphacode.org](https://www.orphacode.org/). Data version July 2026. Orphanet © 2026. Accessed 22-23 December 2026. [Issuer terms](https://www.orphacode.org/legal-notice/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Selected preferred names and synonyms, omitted other fields and normalised spelling locally. The results of this AI-assisted analysis may not accurately reflect Orphanet/Orphadata data. Orphanet is not responsible for the quality of these outputs.

**Courtesy of the U.S. National Library of Medicine.** RxNorm Current Prescribable Content, 7 December 2026. These comparisons do not reflect the most current or accurate data available from NLM. No endorsement implied. Retain the [RxNorm statement and citation](pilot.md#articles-and-other-sources).

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Contains public sector information licensed under the Open Government Licence v3.0. Scottish Government, Crown copyright. [Third-party exclusions apply](laboratories.md). No endorsement implied.
