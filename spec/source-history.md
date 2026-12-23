<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# What can a release comparison miss?

**Seven apparent matches across four releases had a break in between.** Three were SYMP names and four were DOID names. In one of the 125 sampled SYMP records the identifier had been marked inactive and restored. Check that history before assuming that the same string still conveys the same meaning.

This R1 comparison follows each exact active source identifier and current preferred description. Keep a source's editor file and distributed OBO file separate. One can change before the other. A commit, a creator annotation or an unchanged string cannot establish who wrote the description, the right to use it or continuity of clinical meaning.

## Rules for the check

1. Use local Git objects at a pinned release commit. Start at a named first-parent ancestor and include it even if the file itself last changed earlier. Walk subsequent changes in first-parent order. Verify the expected number of snapshots, the ordered digest of commits, paths and file hashes and the last file against the current pin. Check merge results against the proposed file separately.
2. Use exact identifiers, including leading zeroes. Compare wording after parsing, with no case or whitespace folding. Record inactivity separately. Quarantine identifier conflicts and check both the subject and any other affected identifier. A separate valid assertion about the other identifier can still match. Never transfer a description or credit by repairing a key.
3. Count first observations separately from later losses and returns. A first observation at the start of the window cannot date an introduction. For a later first match, record what was present immediately before it. Locate creator annotations only on matching active names. Compare OBI term editor text separately from the preferred description.
4. Check the [original candidate sample](pilot.md) before writing private evidence. Keep sample and population counts separate. Preserve the queue, reviews and permanent namespace unchanged. Write only evidence locations, flags and digests in a new private directory. Do not export descriptions, personal details, messages, definitions or source mappings.

## What changed between releases?

The four anchors are the [OBI editor](pilot.md#trace-the-investigations-sample) and [SYMP and DOID OBO](pilot.md#trace-symp-and-doid-names) file hashes at the previously checked releases, starting in 2019. Count a match at all four, then require agreement at every observed file change from the first anchor onwards. The earlier starts below answer a separate question.

| Source and file | Current | Four anchors | From first anchor | From start of history window | Matched, lost and returned at least once |
| --- | ---: | ---: | ---: | ---: | ---: |
| OBI editor | 1,092 | 959 | 959 | 892 | 0 |
| SYMP OBO | 895 | 821 | 818 | 807 | 3 |
| DOID OBO | 12,468 | 9,078 | 9,074 | 9,074 | 6 |
| SYMP editor | 895 | - | - | 834 | 2 |
| OBI editor, sample | 125 | 109 | 109 | 103 | 0 |
| SYMP OBO, sample | 125 | 115 | 114 | 113 | 1 |
| DOID OBO, sample | 125 | 93 | 93 | 93 | 0 |
| SYMP editor, sample | 125 | - | - | 115 | 1 |

The last column includes descriptions that first matched after the start and those that differed at an anchor. Each lost match returned once. Both temporary SYMP retirements appear in both files. The other SYMP interruption and all six DOID interruptions in the OBO files were wording differences. The full OBO histories add no further matching identifiers with `created_by` beyond the four anchors: 14 for SYMP and 807 for DOID, zero and nine respectively in the samples. Keep [supply scenarios](review-time.md) based on their stated releases. The seven differences do not establish seven clinical changes.

### Symptom and disease histories

- [Symptom Ontology](https://github.com/DiseaseOntology/SymptomOntology/tree/aa73475d7d3f34b6591c34f26b9a276f6e91e96b), through 30 July 2026. Start the OBO series with the [repository notice on 4 August 2017](https://github.com/DiseaseOntology/SymptomOntology/blob/e5e719b5d1e3412b231821cbdbe7bdcc6e9915f1/License). The first file declares a data version of 3 June 2013. Verify `License` at the first three commits, which have no embedded licence. The other 28 files have one. There were 31 snapshots, 30 distinct files and 20 declared versions. The first 13 used `symp.obo`, the remainder `src/ontology/symp.obo`.
- The [SYMP editor series](https://github.com/DiseaseOntology/SymptomOntology/tree/70700080f01fd0542c8f3c4507e54c85dbfa7f29) covers 103 `src/ontology/symp-edit.owl` revisions from 26 May 2022. The first matched 836 current names. Nine files contained 64 disagreements between a class identifier and its asserted `oboInOwl:id`. Seven current identifiers, two sampled, were affected. This historical reader permits previously used literal types. The [current release check](../tools/pilot/obo_history.py) still requires complete agreement.
- [Human Disease Ontology](https://github.com/DiseaseOntology/HumanDiseaseOntology/tree/15b461c7805b044064c1fa436fa90c7bfb99bc00), [12 December 2019](https://github.com/DiseaseOntology/HumanDiseaseOntology/tree/db7df3ba24270dcb20368beeeec79b9004173f8f) to 30 November 2026. The 105 distinct OBO files had 102 declared versions. Use 58 `src/ontology/HumanDO.obo` revisions and then 47 `src/ontology/doid-base.obo` revisions. At the [March 2023 change](https://github.com/DiseaseOntology/HumanDiseaseOntology/tree/58f42148f0e55439752353cd332327994c3694c2/src/ontology) both paths existed. The older file still declared February's version and differed on 18 active keys or names. A [February 2020 file](https://github.com/DiseaseOntology/HumanDiseaseOntology/tree/31b506274cd72f59ef1b4a8bd243c13a11d9b9c0) used an HTTP-form identifier resembling one current key outside the sample. It received no match.

### What the DOID editor file adds

Over the same 2019-26 period, **20 current names changed and returned in the editor history**, including all six seen doing so in the OBO files. Two further classes became absent and returned. Five others had two competing English labels, including the current name. Those five interrupted the single-label comparison. Counting them as lost wording would be wrong.

Follow the [file used to edit disease names](https://github.com/DiseaseOntology/HumanDiseaseOntology/blob/15b461c7805b044064c1fa436fa90c7bfb99bc00/src/ontology/README-editors.md), `src/ontology/doid-edit.owl`. The 2,216 snapshots contain 2,210 distinct files. Of 74 merge commits, 13 retained the exact second-parent file. The [historical reader](../tools/pilot/doid_editor.py) checks 2,163 functional OWL and 49 RDF/XML files with CC0 notices. It projects selected fields from these particular serialisations. The [current release reader](../tools/pilot/obo_history.py) has stricter requirements.

Four files contain unresolved Git conflicts: [4 March 2020](https://github.com/DiseaseOntology/HumanDiseaseOntology/commit/39dfdb826331609d2129ef29a9b36ba84dda6a13), [two](https://github.com/DiseaseOntology/HumanDiseaseOntology/commit/d7b2d2577cebb454ea491edf9db60406956562e8) [on 23 June 2023](https://github.com/DiseaseOntology/HumanDiseaseOntology/commit/9297d7fde063c7ecbcbff49cae43a8eefb734b86) and [18 August 2023](https://github.com/DiseaseOntology/HumanDiseaseOntology/commit/5d3b8f85309f351d297623adf647ef9321482b78). The first conflict regions alone mention 9,815 current identifiers, 98 sampled. Pin the exact commits, file hashes and block counts (4, 6, 6 and 2). Keep the files in the sequence, mark the entire snapshot `unreadable` and compare the readable files on either side. Never select a side of a conflict. A gap supplies neither matches nor losses. If the first match follows a gap, its immediate predecessor is unknown.

| Before the first match | Current names | Sample |
| --- | ---: | ---: |
| Already matched at start | 9,078 | 93 |
| Absent | 2,698 | 27 |
| Different wording | 618 | 5 |
| Ambiguous assertion | 28 | 0 |
| Unreadable file | 21 | 0 |
| Inactive | 17 | 0 |
| Identifier mismatch | 8 | 0 |
| **Total** | **12,468** | **125** |

Of the 9,078 matching at the start, 9,065 matched in every readable editor file, including all 93 in the sample. The initial OBO file had one further match where the editor identifier disagreed. None of the 27 interruptions involved the sample. The same 807 identifiers had a creator annotation on matching wording as in the OBO history, nine sampled.

Across 580 readable snapshots, 754 locations warranted inspection. Distinguish a name with competing labels, an incomplete class and an unexpected `@en` on an identifier or deprecation from different wording. Flag malformed identifiers without repairing them. Flag both keys when an assertion points to another identifier. A non-native URI cannot supply a match. These flags affected 56 current identifiers, none sampled. Ten also had a valid matching assertion in a file where another assertion raised a flag. Retain both observations for review.

The [contributor guide](https://github.com/DiseaseOntology/HumanDiseaseOntology/blob/15b461c7805b044064c1fa436fa90c7bfb99bc00/CONTRIBUTING.md) recommends GitHub issues. Six of the 32 later first matches in the sample had a possible issue number in the commit message. A separate check on 23 December 2026 found six issues and 21 comments. Just one contained both the current wording and its explicit identifier in the same item. The check used the word boundaries described below, with `DOID:` or `DOID_`. Check the source of the text and authority to contribute it independently.

### OBI editor history and licence

Start on [13 March 2017](https://github.com/obi-ontology/obi/tree/f0159cfdcd6c0cc8bbef893df17883096dff52e3). The first 21 files used `branches/obi.owl`, the next 192 `src/ontology/obi-edit.owl`. The file last changed on 13 July 2026 before the [3 November release](https://github.com/obi-ontology/obi/tree/954ec6ab81015db25e1bd756d18ec3fa6a8fd534), committed 18 November. There were 211 distinct files. Compare native non-deprecated editor classes with a label, non-blank editor text and no direct `source`. Only the four earlier release comparisons check corresponding distributed labels too.

For 889 of the 892 matching throughout, the sorted editor literals, including repetitions, also agreed throughout. From the first 2019 anchor the corresponding figure was 957 of 959. Of 200 later first matches, 184 followed absence and 16 followed a different name. All 178 two-parent merges retained the proposed editor file exactly. For 177 later matches the merge message also supplied a possible pull request number.

In the sample, 19 of 22 later first matches led to 17 pull requests. On 23 December 2026 a separate public metadata check confirmed all 17 merge and proposal commit pairs. A search of those requests and 20 associated discussions, including 134 ordinary comments, eight reviews and six review comments, located the exact current wording for 12 of the 22 in their related discussions. Only two had the wording and the explicit identifier together in a single item. The check used case-sensitive word boundaries, `OBI:` or `OBI_` plus the exact digits, and references in commit messages and request text. The discussions can change. The offline command reports possible numbers only. One intermediate proposal contained an unreadable XML revision. Agreement at integration does not cover the entire proposal history.

The first 38 OBI files carried [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Of the current selection, 915 first matched under that notice, 106 in the sample. The project [requested a version change](https://github.com/obi-ontology/obi/issues/919#issuecomment-388371129). The next 175 files carried [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) from [11 May 2018](https://github.com/obi-ontology/obi/commit/ffd2ea69be4968d90ac162de876fdb8fb45b7396). The [distributed file changed on 30 May](https://github.com/obi-ontology/obi/commit/ff6fc0003d91eb8e739bdbdfd50a0c6f4d90de35) and the [repository licence followed in 2022](https://github.com/obi-ontology/obi/pull/1529). Confirm authority and third-party exceptions for the intended release. Keep earlier material under its own notice.

## Repeat the comparison

Use the [pinned pilot inputs and review queues](pilot.md#reproduce-the-harvest). Obtain the relevant non-shallow Git histories separately. The following bare clones can take substantial disk space. Use a private location and check the upstream, tag and exact release commit against the [pins](../tools/pilot/source_git.py). The comparison works offline and does not fetch missing objects.

```sh
mkdir -p .private/pilot/research
base=.private/pilot/research
git clone --bare --single-branch --branch v2026-11-03 https://github.com/obi-ontology/obi.git "$base/obi-source.git"
git clone --bare --single-branch --branch v2026-07-30 https://github.com/DiseaseOntology/SymptomOntology.git "$base/symp-source.git"
git clone --bare --single-branch --branch v2026-11-30 https://github.com/DiseaseOntology/HumanDiseaseOntology.git "$base/doid-source.git"
python -m tools.pilot source-history obi-editor "$base/obi-source.git" investigations-2026
python -m tools.pilot source-history symp-editor "$base/symp-source.git" first-review
python -m tools.pilot source-history symp-obo "$base/symp-source.git" first-review
python -m tools.pilot source-history doid-obo "$base/doid-source.git" first-review
python -m tools.pilot source-history doid-editor "$base/doid-source.git" first-review
```

Omit the review name for population counts only. The ordered digest covers one ASCII `COMMIT PATH SHA256` line per observation with a final LF, oldest first. The file digest covers raw bytes. A merge comparison includes the path and file mode. An issue number in a message is a lead and can refer to a different project.

To save a trace, add `--route NAME --retrieved YYYY-MM-DD` with a new name and the actual UTC date of Git retrieval. Keep the returned `manifest_sha256` independently. Reproduce it with `--check NAME --retrieved YYYY-MM-DD --expect SHA256` using the same input and date. The [comparison](../tools/pilot/source_history.py) rechecks the source selection and the original review manifest and candidates. An extra or changed trace file fails replay.

The trace retains the calendar date in the committer's time zone for `committed` and `release_committed`. The checker converts the release and each observed revision to UTC before comparing dates. For example, the SYMP release commit at 20:50:27 on 30 July 2026 (UTC-04:00) falls on 31 July in UTC. Both the review and Git download must also meet the [minimum date for the pinned release](pilot.md#dates-for-the-pinned-files). A Git timestamp cannot establish publication.

Under the review, `NAME/snapshots.jsonl` records each observation. `history.jsonl` holds one row per sampled key. Its `runs` record the first and last snapshot and locations for each successive state, including changes of wording, editor text or presence of creator or conflict evidence. All locations count from one. Use OBO lines (identifier line if inactive), functional OWL lines, or direct RDF root children excluding comments for RDF/XML. Check intervening files directly when positions change. The DOID editor comparison reads about 36 GB of uncompressed data. For an unreadable snapshot the match, marker and conflict location counts are `null`.

`manifest.json` binds the inputs and file hashes. Keep the traces and hashes private. Replaying a digest cannot authenticate an author or clear a hold. See [synthetic history tests](../tests/test_source_history.py), [DOID editor tests](../tests/test_doid_editor.py) and [independent evidence requirements](pilot.md#check-authorship-and-rights-against-the-sample).

## Source notices

[OBI contributors](https://obi-ontology.org/), 2017-2026. Licence history above. Bandrowski et al. [The Ontology for Biomedical Investigations](https://doi.org/10.1371/journal.pone.0154556). PLOS ONE 2016;11:e0154556. Compared verbatim labels and editor annotations locally. Other fields omitted. No discussion text reproduced.

Disease Ontology team, Symptom Ontology and Human Disease Ontology, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). See [source citations](pilot.md#source-notices). Compared active native names and selected historical metadata. No endorsement implied.
