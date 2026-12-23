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

Run `python3.13 -m tools.namespace_benchmark` for the calculation alone. The reference tool checks history, the provenance path, all language directories and the draft destination under a shared filesystem lock. It retries up to 1,000 draws. [Forced collisions and a failed allocation](../src/assignments.rs) exercise these rules. A failed write can leave a reservation. Freeze writes and reconcile the log and files against the last verified copy. Never release a known assignment.

Before opening content contributions, designate one authoritative allocator. External proposals should use source keys or temporary references until acceptance. Apply assignments serially against the current integrated register, preserving every older line. A lock in one clone cannot prevent collisions across clones. If different meanings are found under one identifier, stop integration, retain the published assignment, trace any uses of the disputed copy and arrange human review and notification. Never silently change a published reference.

**Q-ID-2.** Keep all six positions for identity. Reserving one for a check would cut capacity by 32 and invalidate existing references. [Crockford's optional modulo-37 check](https://www.crockford.com/base32.html) appends an extra symbol from an expanded alphabet including `*`, which is unsuitable for portable filenames. Trial a separate display check only if human testing supports it. Measure errors and correction time in spoken handover and manual entry, including leading zeroes, similar letters, transpositions and pre-existing identifiers. Keep the namespace explicit, e.g. `oct:r9j3jq` in a qualified reference. Six digits alone do not identify a namespace. Do not autocorrect ambiguous input. The current resolver accepts the bare canonical string only.

**Q-ID-3.** Count inactive assignments towards capacity. Proposed triggers: start migration planning at 1% occupancy (10,737,419 identifiers) or earlier if observed allocation failures or projected growth require it. At 10% (107,374,183), stop issuing six-character strings. These are conservative policy choices. At 10% a draw takes 1.111 attempts on average, far from mathematical exhaustion. Repeated failures much earlier should prompt an integrity check. Never switch lengths on a failed draw.

If approved, first version the format and test every reader, exporter, index, codelist and client with coexisting six- and seven-character strings. Require exact full-string identity. Do not trim, pad, recalculate or reinterpret old identifiers. Test all-numeric and prefix-related examples in both lengths and verify old snapshots. Upgrade readers and keep a read-only rollback path before switching the allocator to seven characters. Old readers must reject the unsupported profile. Stop new allocations if readers are unready, the active space is exhausted or integrity cannot be established. Keep every existing identifier resolvable indefinitely (NS003), including if the independent namespace stops growing.
