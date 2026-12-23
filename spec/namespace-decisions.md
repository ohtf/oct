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

A single file for all languages reduces file count but makes each language edit touch the same document. Check the cost of this alternative again before a large multilingual expansion. Discuss legitimate homonyms, case-sensitive units, language registration, changes to authorship evidence and whether independent review needs its own record before adopting a permanent format.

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

**Q-ID-2.** Keep all six positions for identity. Reserving one for a check would cut capacity by 32 and invalidate existing references. [Crockford's optional modulo-37 check](https://www.crockford.com/base32.html) appends an extra symbol from an expanded alphabet including `*`, which is unsuitable for portable filenames. Trial a separate display check only if human testing supports it. Measure errors and correction time in spoken handover and manual entry, including leading zeroes, similar letters, transpositions and pre-existing identifiers. Keep the namespace explicit, e.g. `oct:r9j3jq` in a qualified reference. Six digits alone do not identify a namespace. Do not autocorrect ambiguous input. The current resolver accepts the bare canonical string only.

**Q-ID-3.** Count inactive assignments towards capacity. Proposed triggers: start migration planning at 1% occupancy (10,737,419 identifiers) or earlier if observed allocation failures or projected growth require it. At 10% (107,374,183), stop issuing six-character strings. These are conservative policy choices. At 10% a draw takes 1.111 attempts on average, far from mathematical exhaustion. Repeated failures much earlier should prompt an integrity check. Never switch lengths on a failed draw.

If approved, first version the format and test every reader, exporter, index, codelist and client with coexisting six- and seven-character strings. Require exact full-string identity. Do not trim, pad, recalculate or reinterpret old identifiers. Test all-numeric and prefix-related examples in both lengths and verify old snapshots. Upgrade readers and keep a read-only rollback path before switching the allocator to seven characters. Old readers must reject the unsupported profile. Stop new allocations if readers are unready, the active space is exhausted or integrity cannot be established. Keep every existing identifier resolvable indefinitely (NS003), including if the independent namespace stops growing.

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
