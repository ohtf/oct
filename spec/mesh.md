<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# What does MeSH add to the spelling comparison?

Adding selected English Medical Subject Headings (MeSH) wording to the [nine sources with alternatives](alternatives.md) matched another **2,817 GP identifiers**. More than two thousand existing matches ceased to be unique. The share of GP additions with a unique match on both sides fell from 11.73% to 9.49%. Procedures were an exception, rising from 0.96% to 1.98%. Keep MeSH outside the [review pools](pilot.md), authoring, supply forecasts and namespace.

**Courtesy of the U.S. National Library of Medicine.** [MeSH](https://www.nlm.nih.gov/databases/download/mesh.html), fixed English descriptor editions 2019 to 2027, accessed 23 December 2026. RxNorm Current Prescribable Content, 7 December 2026. These comparisons do not reflect the most current or accurate data available from NLM. No endorsement implied. Retain the [RxNorm statement and citation](pilot.md#articles-and-other-sources).

## General practice

Compare the selected 2027 strings with [2025-26 English GP additions](coverage.md#english-general-practice) retrospectively. Use the [same six or nine sources](alternatives.md#general-practice) throughout, with all their selected alternatives. Count each GP identifier once even if several sources match. Each cell gives identifiers and the percentage of estimated additions within that row. The last two columns require uniqueness on both sides.

| GP population | Nine | Nine plus MeSH | Nine, unique | Nine plus MeSH, unique |
| --- | ---: | ---: | ---: | ---: |
| All 174,909 | 7,436 (17.71%) | 10,253 (19.14%) | 5,871 (11.73%) | 6,395 (9.49%) |
| Current top 20,000 | 1,438 (17.76%) | 1,898 (19.19%) | 1,231 (11.75%) | 1,012 (9.51%) |
| Previous top 20,000 | 1,437 (17.78%) | 1,895 (19.20%) | 1,226 (11.76%) | 1,004 (9.52%) |
| Disorder | 4,848 (44.49%) | 5,700 (50.37%) | 3,885 (38.17%) | 3,490 (17.27%) |
| Finding | 363 (3.26%) | 613 (4.82%) | 330 (3.06%) | 409 (1.09%) |
| Observable entity | 188 (35.87%) | 323 (37.24%) | 160 (22.33%) | 255 (18.40%) |
| Procedure | 516 (1.10%) | 784 (2.54%) | 447 (0.96%) | 586 (1.98%) |

Check the whole year before filtering by rank or group. Remove one final parenthesised suffix from each GP description, then compare NFC, case-folded text with whitespace collapsed. Check uniqueness against every source identifier in the baseline and every topical MeSH concept with its non-permuted strings, **including those excluded from the evidence screen**. Count each source identifier once per spelling. This flags possible duplicates even if the MeSH match would need to be held back.

- MeSH alone matched 4,288 identifiers (7.32%), including 973 in the current top 20,000. Adding it to the six raised matches from 6,889 to 9,835 (3.04% to 8.61%). Unique matches rose from 5,420 to 6,177 (2.81% to 3.81%). Ten identifiers accounted for 80.72% of the additional volume.
- Adding MeSH to the nine gained 2,613 unique matches worth 58.4 million additions and lost 2,089 worth 204.8 million. Of the losses, 976 matched only excluded MeSH strings. Counting those as unique again would give 9.80%. The full topical selection had no internal collisions under the comparison key, so this also gives the result of testing uniqueness against screened MeSH alone alongside the nine.
- The 2,817 extra matches represented 93.5 million additions. Of these matches, 1,323 were headings, 662 other preferred strings and 832 alternatives. Only 1,167 matched verbatim after suffix removal, accounting for 42.49% of the extra additions. Folding just the first character made little difference. Ten identifiers accounted for 69.08% of the gain under full case folding. With rounding and suppression, the expanded total spans 19.1386% to 19.1436%, rounded outwards.
- For procedures, ten of 268 new matches accounted for 95.09% of the extra 21.6 million additions. The same fields across all ten editions accounted for 97.53% of this gain. Restricting MeSH to [category E](https://www.ncbi.nlm.nih.gov/mesh/1000069) retained 232 of the 268 matches but only 32.78% of the extra volume. A category for techniques and equipment cannot define clinical suitability.

These measurements cannot distinguish synonyms of one meaning from similar wording for different meanings. A lost unique match means another source identifier warrants inspection. It says nothing about whether the original match was safe. With [profile 1](standard.md#identity-and-descriptions), the selected MeSH strings alone had no repeated or shared spelling. Adding them to the six raised shared spellings from 3,805 to 6,371. Adding them to the nine raised shared spellings from 3,961 to 6,818 across 10,367 identifiers. Do not assign or merge on that key.

## Emergency care and laboratory lists

Use [2025-26 A&E coded counts](emergency.md), including those without a display. Test unique spelling across all five fields, counting the same identifier once per spelling. The percentages below have separate denominators.

| Field | MeSH alone | Nine | Nine plus MeSH | Nine, unique | Nine plus MeSH, unique |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chief complaint | 46.82% | About 52% | 55.26% | 50.28% | 7.92% |
| First diagnosis | 19.26% | About 26% | 30.06% | 22.03% | 8.95% |
| Secondary diagnosis | 25.32% | About 33% | 38.67% | 28.18% | 11.82% |
| Investigation | About 5% | About 26% | About 30% | About 25% | About 29% |
| Treatment | Below 1% | Below 1% | About 1% | Below 1% | About 1% |

The last three rows use coarse shares where the differences involve only a few matches. “Below 1%” includes zero. Even after restricting MeSH to category E and requiring agreement across editions, there were gains for investigations and treatments. Among complaints, eight new unique matches gained about half a million counts but 36 lost matches cost about 8.6 million. Check qualifiers and the distinction between requests, procedures and results with clinicians.

Of 112 distinct spellings in the [Scottish lists](laboratories.md), MeSH matched 14. Adding it to the six raised matches from 11 to 20 and adding it to the nine from 13 to 22. In each case seven of the nine additional spellings matched all checked fields throughout. There are no volume estimates for these lists.

## What passed the screen?

Use English descriptor XML only, class 1 (topical). Exclude publication types, check tags, geographical descriptors, qualifiers, supplementary records and translations. [NLM groups strict synonyms by concept](https://www.nlm.nih.gov/mesh/concept_structure.html). Several concepts can share a descriptor. Use `ConceptUI` for a distinct MeSH concept and `TermUI` for each original string. A heading is the preferred string of the preferred concept in a descriptor. Do not treat every string in a descriptor as a synonym of the heading.

| Selection | Headings within preferred | Preferred | Alternatives | Concepts with alternatives |
| --- | ---: | ---: | ---: | ---: |
| Topical, 2027 | 30,618 | 61,332 | 73,145 | 29,931 |
| Screened, 2027 | 26,327 | 44,264 | 51,172 | 21,698 |
| Screened, 2027, any category E path | 2,989 | 4,837 | 5,065 | 2,267 |
| Same wording throughout | 24,302 | 39,148 | 40,003 | 17,463 |
| Same checked fields throughout | 24,277 | 39,082 | 39,937 | 17,434 |

1. Check the pinned production year, English root, identifiers and preference flags. Require verbatim agreement of each preferred string with the concept name and each heading with the descriptor name. Omit the 132,105 automatically generated topical permutations in 2027. Each must have a non-permuted parent in its concept with the same `TermUI` and `LexicalTag`.
2. Of the remaining 134,477 strings, exclude 31,595 where the `ThesaurusID` entries do not consist solely of dated `NLM (YYYY)` occurrences. Check no date exceeds the production year. Then exclude 2,555 with `TRD`, `LAB` or `HIST` lexical tags and 262 [precautionary holds](pilot.md#investigations-and-findings). Exclude a further 4,629 alternatives whose own preferred string failed. [NLM defines the thesaurus field](https://www.nlm.nih.gov/mesh/xml_data_elements.html) as where the string occurs. It does not identify the author.
3. Check each selected string in every 2019 to 2026 edition, including both 2022 files. Require the same descriptor, concept and string identifiers, both preference roles and exact text. For field agreement also require the same lexical tag, ordered thesaurus entries and eligibility in each edition. Repeat the same test on the preferred string for every alternative. Of the screened 2027 strings, 96 had an earlier matching wording and roles but a different or undated thesaurus source. Do not infer human authorship, permission or stable meaning from agreement.
4. The `2022` file contains three topical concepts and six strings absent from `2022V2`. The reverse differences are zero. The common strings agree on the checked fields. Six strings in `2022` have later NLM years. Keep the two files separate without assuming publication order. Ignore untested fields such as dates of creation, definitions and tree changes. The category E comparison uses only the 2027 category.

## Reproduce privately

Install the [local bindings](../tools/README.md#python-313). Review the terms before downloading and obtain the [Orphanet packs separately](pilot.md#orphanet-packs). Only `fetch` needs a network connection. The [register](../tools/pilot/releases.py) pins ten English files plus the unchanged 47 inputs to `alternatives`, 918,939,183 bytes in all. The 2027 production year was [available in December 2026](https://www.nlm.nih.gov/pubs/techbull/nd26/nd26_mesh_amp.html). Use the verified plain XML for that year. The nine earlier gzip archives gave identical uncompressed bytes to their corresponding ZIPs.

```bash
python -m tools.pilot fetch mesh
python -m tools.pilot mesh > .private/pilot/results-mesh.json
```

The [reader](../tools/pilot/mesh.py) and [comparison](../tools/pilot/mesh_wording.py) finish source selection before opening comparator records. `alone`, `six` and `nine` specify the baseline, respectively empty, six and nine. `additional_*` subsets can overlap. `ambiguity` profiles the named selection including screened MeSH, with `all_topical` separately. No wording, identifiers, ranked lists or possible links leave the private comparison. [Synthetic tests](../tests/test_mesh.py) cover field changes, preferred strings, permutations, conflicting assertions, exclusions and unique matches.

## Rights and notices

[MeSH terms](https://www.nlm.nih.gov/databases/download/terms_and_conditions_mesh.html) and [NLM general terms](https://www.nlm.nih.gov/databases/download/terms_and_conditions.html) require acknowledgement and no endorsement. State the edition and currency. The MeSH terms exclude MTMS translation files. [NLM's copyright guidance](https://www.nlm.nih.gov/web_policies.html) distinguishes US government works in the US from third-party material. Confirm worldwide adaptation and redistribution rights and the actual production process before considering any use beyond this comparison. No MeSH records distributed.

See the [other source notices](alternatives.md#source-notices), [measurement and action sources](measurements.md#sources-and-rights) and [six original sources](pilot.md#source-notices).

ORPHAcode.org: Data and tools to implement the Orphanet nomenclature of rare diseases. © INSERM 1999. Available on [www.orphacode.org](https://www.orphacode.org/). Data version July 2026. Orphanet © 2026. Accessed 22-23 December 2026. [Issuer terms](https://www.orphacode.org/legal-notice/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Selected preferred names and synonyms, omitted other fields and normalised spelling locally. The results of this AI-assisted analysis may not accurately reflect Orphanet/Orphadata data. Orphanet is not responsible for the quality of these outputs.

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Contains public sector information licensed under the Open Government Licence v3.0. Scottish Government, Crown copyright. [Third-party exclusions apply](laboratories.md).
