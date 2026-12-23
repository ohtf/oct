<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Representation and identifier decisions for the pilot

Recommendation for R9 and R10: keep [experimental profile 1](standard.md#3-concept-representation) and six-character identifiers through the pilot. The project lead and reviewers still need to decide [Q-REPR and Q-ID](queries.md). None of the proposed migration thresholds change the current reader or authorise assignments.

## R9: one assignment, several descriptions

| Question | Proposed decision | Consequence |
| --- | --- | --- |
| Q-REPR-1 | Keep separate language files. Join by exact identifier, including leading zeroes. | A translator can edit one language independently. Updating the shared credits still requires coordination. Use `build --format json` for the combined view. |
| Q-REPR-2 | Keep first-line preference, ordered alternatives and one activity flag in the shared JSON record. | A changed line or order needs matching credits. A claimed synonym, changed preferred description, withdrawal or new translation needs human review. Never infer equivalence from the duplicate check. |
| Q-REPR-3 | Keep the append-only log as the assignment record. Use the register for provenance and version control for changes. | Validate the previous log as a prefix on integration. Keep inactive records addressable. Archive every published snapshot with its log and evidence. Restore missing history before assigning anything. |

Keep the current layout for the pilot so reviewers can inspect one language as plain text with the existing tools. Use indented JSON for human edits to the shared register. Revisit the file count and ask translators to compare both workflows before a multilingual expansion. Discuss legitimate homonyms, case-sensitive units, language registration and whether independent review needs its own record before adopting a permanent format.

In the [R9 comparison of alternatives](alternatives.md#repeated-and-shared-descriptions), the six sources had 1,521 shared spellings with case preserved and 3,805 under the current lookup rule. The unit control had 21 and 32 respectively. Even exact spelling can be ambiguous. Keep the duplicate check during the pilot. Before permitting homonyms, agree how clinicians will distinguish the meanings in search, selection and display. Preserve the original case in every credit and interface.

### Scale test

On 23 December 2026 the release executable at `3d1536d` read disposable fixtures on Linux (Btrfs). Each of 20,000 synthetic identifiers had one short, non-clinical string per language and one credit per string. The timed commands read and validate all source files. `build` also serialises the full snapshot to a pipe. Timings are medians of three warm runs following one warm-up per command. Repeats had identical output.

| Languages | Files | Payload bytes | JSON build bytes | Validate | Build |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 40,001 | 6,048,890 | 6,888,941 | 0.292 s | 0.279 s |
| 9 | 200,001 | 26,760,010 | 28,080,061 | 1.400 s | 1.494 s |

This supports batch checks at pilot scale. For repeated queries use one validated snapshot in memory. Each CLI invocation currently rereads the whole checkout. The test excludes Git operations, filesystem allocation overhead, cold caches, real source evidence and authoring. The fixture generator writes only into a new temporary directory. Allow room for 200,001 small files and select the filesystem with `TMPDIR` if necessary.

```bash
s/build --release
python3.13 -m tools.namespace_benchmark --binary ./target/release/oct
```

### One file or several?

At nine languages a single JSON file per concept cut the file count by 90% and the Git pack by 30%. **Both layouts had the same 15 conflicts in 65 pairs of edits.** Formatting the JSON as one line caused a conflict in every pair. This experiment supports keeping human-edited JSON readable. It gives no evidence that separate language files alone prevent conflicts.

The [experiment](../tools/compare_layouts.py) used a new fixture with 20,000 identifiers. Each language had a preferred and alternative description, with a separate origin for the alternative. The examples include a decomposed accent, internal non-breaking spaces, a joiner, non-Latin scripts, reversed credit order and 1,539 inactive concepts. The alternative layout puts `descriptions`, `active`, `origin` and `credits` in `concepts/<identifier>.json`. Both keep the same creation log. Only profile 1 is supported by the reference tool.

| Languages | Layout | Files | Payload bytes | Git index bytes | Git pack bytes |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | Separate | 40,001 | 13,419,317 | 3,360,214 | 5,009,330 |
| 1 | Joined | 20,001 | 14,679,317 | 1,760,178 | 4,316,735 |
| 9 | Separate | 200,001 | 88,421,557 | 16,320,479 | 29,565,317 |
| 9 | Joined | 20,001 | 95,741,557 | 1,760,178 | 20,827,116 |

Each fixture uses two-space indents in JSON. With nine languages the joined layout adds 8.28% to the uncompressed payload. Git 2.56.1 on Linux packed one tree per layout at compression 6, window 10, depth 50, one thread. The index is the checkout index, version 2. The figures exclude history, filesystem overhead and the pack index. Actual text, source evidence, file paths, Git versions and packing settings will affect these results.

The tool restores both joined fixtures to profile 1 and checks every restored file against the original. The creation log uses CRLF with no final newline. The description files use LF with a final newline. The restored log and full JSON builds were byte-identical in each comparison. This does not promise preservation of arbitrary line endings or JSON formatting in other inputs. The reference tool rejected the joined layout with no partial output.

**Parallel edits.** Start with five languages on one concept and four possible additions. Change one thing on each side, including the credit hash for any changed text. Use `git merge-file` on files changed on both sides. Different additions at the same path conflict. Compare each clean result byte for byte with the intended combination of the two changes. A separate `git merge-tree` check on disposable commits reproduced all 260 results.

| Edit pair | Pairs | Conflicts per indented layout |
| --- | ---: | ---: |
| Different languages: both change preferred, both append or both edit a credit | 30 | 0 |
| Two different new languages | 6 | 1 |
| Adjacent preferred and alternative in the same language | 5 | 5 |
| Preferred wording and withdrawal or a change to the shared origin | 10 | 0 |
| Alternative wording and the evidence for that same position | 5 | 0 |
| Incompatible changes to the same line or two versions of the same new language | 9 | 9 |

The 50 clean results per indented layout all matched the expected bytes. The five simultaneous changes to an alternative and its evidence could silently attribute a new description to a source that supplied different wording. The [test](../tests/test_layouts.py) confirms that the combined credit hash validates and [revision comparison](../tools/README.md#reviewing-a-revision) flags both changes. Require [review of the integrated revision](contributions.md#rehearse-review-of-the-integrated-revision), including translations, origin and activity. Conflict counts from this fixed set cannot predict real editing rates.

```bash
python3.13 -m tools.compare_layouts
s/build --release
python3.13 -m tools.compare_layouts --binary ./target/release/oct --git-storage
```

The first command runs just the edit comparison. The second experiment makes temporary trees and Git indexes. Allow space for over 420,000 files plus loose Git objects, or try `--count 20`. The tool takes no existing namespace as input and makes no assignments.

## R10: six characters and a mandatory uniqueness check

**Q-ID-1.** Six characters give `N = 32^6 = 1,073,741,824` possible strings. At `k` assignments the next uniform independent draw is already taken with probability `k/N`. Across `n` successful assignments the probability of at least one redraw is `1 - product(1 - k/N)` and the expected total number of redraws is `sum(k/(N-k))`, for `k = 0…n-1`. These figures assume a single correct register, independent draws and no extra drafts. They measure the cost of rejecting proposed identifiers. The tolerated number of duplicate assignments is zero.

| Assignments | Chance of any redraw | Expected total redraws | Next draw already taken |
| ---: | ---: | ---: | ---: |
| 5,000 | 1.157% | 0.012 | 0.00047% |
| 20,000 | 16.994% | 0.186 | 0.00186% |
| 50,000 | 68.781% | 1.164 | 0.00466% |
| 100,000 | 99.050% | 4.657 | 0.00931% |
| 1,000,000 | >99.999% | 465.950 | 0.09313% |

Run `python3.13 -m tools.namespace_benchmark` for the calculation alone. The reference tool checks history, the provenance path, all language directories and the draft destination under an exclusive filesystem lock. Supply `new --baseline-log PATH` to detect a truncated or rewritten log [even after a successful preview](../tests/cli.rs). It retries up to 1,000 draws. [Forced collisions and a failed allocation](../src/assignments.rs) exercise these rules. A failed write can leave a reservation. Freeze writes and reconcile the log and files against the last verified copy. Never release a known assignment.

Before opening content contributions, designate one authoritative allocator. External proposals should use source keys or temporary references until acceptance. Apply assignments serially against the current integrated register, preserving every older line. A lock in one clone cannot prevent collisions across clones. If different meanings are found under one identifier, stop integration, retain the published assignment, trace any uses of the disputed copy and arrange human review and notification. Never silently change a published reference.

**Q-ID-2.** Keep all six positions for identity. Reserving one for a check would cut capacity by 32 and invalidate existing references. [Crockford's optional modulo-37 check](https://www.crockford.com/base32.html) appends an extra symbol from an expanded alphabet including `*`, which is unsuitable for portable filenames. Test a separate display check in a [transcription trial](#transcription-and-read-back). Keep the namespace explicit, e.g. `oct:r9j3jq` in a qualified reference. Six digits alone do not identify a namespace. Do not autocorrect ambiguous input. The current resolver accepts the bare canonical string only.

**Q-ID-3.** Count inactive assignments towards capacity. Proposed triggers: start migration planning at 1% occupancy (10,737,419 identifiers) or earlier if observed allocation failures or projected growth require it. At 10% (107,374,183), stop issuing six-character strings. These are conservative policy choices. At 10% a draw takes 1.111 attempts on average, far from mathematical exhaustion. Repeated failures much earlier should prompt an integrity check. Never switch lengths on a failed draw.

If approved, first version the format and test every reader, exporter, index, codelist and client with coexisting six- and seven-character strings. Require exact full-string identity. Do not trim, pad, recalculate or reinterpret old identifiers. Test all-numeric and prefix-related examples in both lengths and verify old snapshots. Upgrade readers and keep a read-only rollback path before switching the allocator to seven characters. Old readers must reject the unsupported profile. Stop new allocations if readers are unready, the active space is exhausted or integrity cannot be established. Keep every existing identifier resolvable indefinitely (NS003), including if the independent namespace stops growing.

### Transcription and read-back

At 20,000 uniformly chosen distinct six-character identifiers, expect **34.64 pairs differing by one symbol**. A wrong entry can resolve to another concept. There is no evidence yet about how often people make those mistakes. Tests use synthetic strings and make no assignments.

| Distinct strings of one length | One substitution, length 6 | Adjacent swap, length 6 | One substitution, length 7 | Adjacent swap, length 7 |
| ---: | ---: | ---: | ---: | ---: |
| 20,000 | 34.64 | 0.90 | 1.26 | 0.03 |
| 100,000 | 866.12 | 22.56 | 31.58 | 0.85 |
| 1,000,000 | 86,612.91 | 2,255.54 | 3,157.76 | 84.58 |

For length `k`, each string has `31k` neighbours differing by one symbol. On average `(k−1) × 31/32` adjacent swaps change the string. Multiply each figure by `n(n−1)/2` unordered pairs and divide by `32^k−1` alternatives. Of 20,000 six-character strings, expect 18.63 to be entirely numeric. Always carry the namespace separately (NS008).

In a mixed namespace each six-character string has `32 + 6 × 31 = 218` distinct seven-character neighbours obtainable by inserting a symbol. Count only the leftmost insertion within a run of identical symbols. With 20,000 independent selections of each length, expect `20,000² × 218 / 32^7 = 2.54` such pairs across lengths. This includes loss of a leading zero on the return journey.

**What would a separate check catch?** Assume a correct, unchanged check field containing the base-32 value modulo 37. At length six, all 5,952 one-symbol substitution patterns and 14,880 swaps of unequal symbols in any two positions change the check. The counts include position and ordered before/after symbols for substitutions, or the two positions and ordered original symbols for swaps. The untouched positions cancel. Two substitutions leave the check unchanged in 409,952 of 14,760,960 patterns (2.78%). The extra symbols `*~$=U` would be required for 145,100,245 of the 1,073,741,824 six-character values (13.51%).

Of 234,075,717,632 distinct insertion pairs from length six to seven, **6,444,344,633 (2.75%)** have the same check, including every leading-zero insertion. For prefix value `p`, inserted digit value `c` and a suffix of length `r`, the numeric difference is `(31p+c) × 32^r`. Count prefixes by remainder modulo 37, skipping insertions of a symbol identical to its left neighbour. The check cannot distinguish values differing only by leading zeroes. Keep the expected length with the original. A wrong namespace, incorrect source or recalculated check can still give a misleading result.

Run `python3.13 -m tools.check_transcription` for the [arithmetic](../tools/check_transcription.py). The [tests](../tests/test_transcription.py) compare small populations with exhaustive enumeration. These proportions describe strings and edit patterns only. No human trial has taken place.

**Can speech software distinguish the strings?** With [eSpeak NG](https://github.com/espeak-ng/espeak-ng) 1.52.0, the British English voice gives `0000aa`, `0000ah` and `0000ar` identical phonetic output. Separating the characters with spaces gives three different readings. Use `python3.13 -m tools.check_transcription --espeak` for a larger offline test. This optional run takes several minutes. It neither plays nor records sound.

Test all 32,768 possible three-character endings for each fixed prefix. Compare the exact International Phonetic Alphabet output within each group and voice, including stress and spacing. Each table entry counts strings with at least one other string giving an identical reading. The prefixes deliberately test different patterns. They are not a random sample.

| Prefix | Bare, `en-gb` | Bare, `en-us` | Spaced, either voice | Spelling words, either voice |
| --- | ---: | ---: | ---: | ---: |
| `000` | 2,106 | 2,006 | 0 | 0 |
| `a1b` | 2,089 | 1,979 | 0 | 0 |
| `xyz` | 11,687 | 10,445 | 0 | 0 |

Spelling words use [the NATO alphabet](https://www.nato.int/en/about-us/nato-history/history-by-theme/symbols-of-nato/nato-phonetic-alphabet) for letters and ordinary English names for digits. Both spaced characters and spelling words produced distinct readings within each set. A difference in a phonetic string can be inaudible to a listener. These tests say nothing about confusion across prefixes, human error rates or other screen readers.

**Proposed user test.** The [offline exercise](read-back.md) randomises 48 first entries and 96 separate comparisons across copying, spoken read-back and screen reader use. It records wrong valid references, abstentions, error detection and correction times with and without a separate check. Commission independent tests with intended users. Report accessibility and language results separately.

### Can a bare identifier identify the namespace?

**No.** The January 2026 Global Patient Set (GPS) contains 782 identifiers with exactly six decimal digits. All fit the OCT alphabet and length. The [2025-26 GP and A&E files](emergency.md) contain 235 distinct six-digit identifiers between them. A client cannot determine the namespace from this format. Require an explicit namespace and release in mixed data. Treat a bare identifier as meaningful only in an already established context, such as `oct resolve` against a specified OCT directory.

The [comparison](../tools/pilot/recognition.py) counts exact local identifiers as text. For the [six source selections](pilot.md) use the `source_id` without the separate source designation. For example, retain leading zeroes in OBI and the capital `C` in NCI identifiers. Count an identifier once within SNOMED CT across GP, the five emergency fields and optionally GPS, including inactive entries. Then count each distinct string once across all namespaces. These are selected inputs, not complete national or global catalogues. No identifier or wording leaves the comparison.

| Foreign strings in scope | Six characters | Chance of any overlap | Seven characters | Chance of any overlap |
| --- | ---: | ---: | ---: | ---: |
| Recorded in GP or A&E | 235 | 0.437% | 2,392 | 0.139% |
| GPS alone | 782 | 1.446% | 7,825 | 0.454% |
| GP, A&E and the six sources | 10,778 | 18.189% | 23,007 | 1.330% |

For each length separately, assume 20,000 distinct uniform OCT assignments, independent of a fixed list of `m` foreign strings fitting that alphabet and length. With `N = 32^length`, the probability of at least one identical string is `1 − product(1 − m/(N−j))` for `j = 0…19,999`. This models a whole namespace. It says nothing about a particular assignment, an individual's error rate or the equivalence of two meanings. Seven characters are hypothetical.

In the GP, A&E and six-source comparison, 27 of the six-character strings and 248 of the seven-character strings already occur in multiple foreign namespaces. All exact matches to the format were numeric. Requiring at least one letter in **new** assignments would remove those particular overlaps at the cost of `10^length` possible strings. A client that incorrectly lowercased ASCII would introduce another 2,841 and 1,684 strings respectively from NCI. Even with the letter requirement, this gives a 5.159% chance of overlap at length six in that client. Other vocabularies may already use lower-case letters. No change to allocation or existing identifiers follows from this test.

Keep the combined GPS results private. Compare totals, intersections and [what can be inferred by subtraction](publication.md#disclosure-review) across all the reports. Even the probability column can identify the size of a small intersection when the other inputs are known.

Six-digit identifiers account for less than 0.1% of estimated GP additions and seven-digit ones for less than 1%. Six-digit identifiers also account for less than 0.1% of coded A&E first diagnoses. A single short identifier can account for substantial activity in a small field. These counts cannot establish human confusion. Keep the [GP](coverage.md) and [emergency](emergency.md) denominators separate.

```bash
python3.13 -m tools.pilot fetch recognition
python3.13 -m tools.pilot recognition
python3.13 -m tools.pilot recognition --gps /path/to/SnomedINTL_GPSRelease_PRODUCTION_20260101T120000Z.txt
```

The first command verifies the 14 pinned source and NHS files, including [separately obtained Orphanet packs](pilot.md#orphanet-packs). Obtain [GPS separately](coverage.md#reproduce-with-a-separately-obtained-package) for the optional third command. See [source notices](pilot.md#source-notices). Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Global Patient Set © 2026 International Health Terminology Standards Development Organisation (SNOMED International), [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/). SNOMED CT® was originally created by the College of American Pathologists. The comparison uses the unchanged file.

**Courtesy of the U.S. National Library of Medicine.** RxNorm Current Prescribable Content, 7 December 2026. These comparisons do not reflect the most current or accurate data available from NLM. No endorsement implied. Retain the [RxNorm statement and citation](pilot.md#articles-and-other-sources).

The [NS008 recognition exercise](read-back.md#does-the-user-notice-a-missing-namespace-or-release) distinguishes requests for the missing namespace or release from guesses, abstentions and errors on complete references. It uses 72 fresh synthetic identifiers that fit both fictional namespaces. The separate [read-back exercise](read-back.md) tests wrong qualifiers on returned references. No human recognition result is available.

### Mixed length rehearsal

On 23 December 2026 a disposable namespace with a six-character log and an unknown `profile.json` exposed a problem. At `675546b`, `validate` rejected the layout but `new` still appended a line. The [shared layout check](../src/namespace.rs) now stops preview, allocation and identifier-specific `provenance` as well. The [executable test](../tests/cli.rs) checks both a marker before any longer assignment and an unmarked log with a longer identifier. The [shared cases](../tests/conformance/cases.json) exercise both clients. Unvalidated searches over draft files remain outside these checks.

A second experiment used a temporary, read-only build of the Rust reader with a mandatory test marker, six and seven permitted lengths, snapshot schema 2 and qualified codelist profile 3. These numbers were local to the experiment. **The reference tool still supports only six characters.** Repeat before any proposal to change length:

1. Archive a validated unmarked fixture with 20,000 synthetic six-character assignments. Keep its log bytes, snapshot, both language files per assignment and credits. Include inactive concepts. Add the marker and check that the current reader refuses even a known identifier and the prototype returns every original record unchanged.
2. Append 20,000 seven-character test records, including `0000001` and `0000010` alongside `000001`. Validate against the original log, compare every old record and check leading zeroes, common prefixes, exponent-like strings, inactive references and locale lookup. Reject edited history and repeated keys.
3. Round-trip the snapshot through a strict SQLite table with `TEXT PRIMARY KEY`. Compare all 40,000 identifiers against qualified codelist membership. Verify refusal by the earlier codelist reader, including for longer strings in pending or excluded rows. Check that the separate archived fixture still builds identically.

The experiment preserved all 20,000 earlier records and both 40,000-key comparisons, with 36,922 active records. Exact resolution and provenance templates agreed on 16 selected examples. This tests a storage choice. No production writer, third-party client or clinical migration has been approved. A rollback must preserve the newer history and keep those references resolvable even if only the archived version can be served to a particular client.

### Spreadsheet interchange

Treat every identifier as text. In a CSV round trip with automatic number detection, LibreOffice Calc converted `000001` to `1`. It read `1234e2` as a number and exported either `1.23E+05` or `123400`, depending on whether it saved the displayed text or the underlying value. **`123400` is another valid six-character string.** Even successful exact lookup cannot detect this error if both are assigned. The [shared cases](../tests/conformance/cases.json) resolve these synthetic examples independently of any real assignment.

There are 100,000 all-digit strings starting with zero and 400,000 strings of the form digits, `e`, digits (four positions for `e`, five digits). Uniform assignment without replacement would give an expected 9.31 of these 500,000 strings in a namespace of 20,000, with a 99.991% chance of at least one. For `m` affected strings that probability is `1 - product(1 - m/(32^6 - k))` for `k = 0…19,999`. This measures exposure to two patterns. It cannot predict how often a user will import, convert or misidentify one.

On 23 December 2026 the [interchange test](../tools/check_interchange.py) sent all 500,000 through LibreOffice 26.8.3.1 on Linux, each as a bare value, a CSV-quoted value and an `oct:` qualified reference. No other patterns were tested in this run.

| Import and export | Bare changed | Quoted changed | Qualified changed | Bare changed to another valid string |
| --- | ---: | ---: | ---: | ---: |
| Detect numbers, export displayed text | 500,000 | 500,000 | 0 | 0 |
| Detect numbers, export underlying value | 500,000 | 500,000 | 0 | 11,106 |
| Import columns explicitly as text, export underlying value | 0 | 0 | 0 | 0 |

Reproduce the calculation with `python3.13 -m tools.check_interchange`. Add `--libreoffice` to run Calc on disposable files under an isolated profile. The [CSV filter](https://help.libreoffice.org/latest/en-US/text/shared/guide/csv_params.html) uses US English (1033), special-number detection on, quoted-as-text off and standard columns or explicit text (`1/2/2/2/3/2`). Software, locale and settings can change the results.

Use `build --format json` and validate the strings against the original export. Keep release and namespace with every reference. For spreadsheets explicitly import identifier columns as text, disable formula evaluation and check every value after export. Quoting alone can lose information. Keep qualified references intact in mixed lists. Recover changed values from a verified original. Never guess missing zeroes or reverse a numeric conversion.
