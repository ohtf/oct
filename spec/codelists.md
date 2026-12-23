<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Portable `.codelist` files

R13 specifies an offline profile of the [`sct` format](https://github.com/pacharanero/sct/blob/d1c69a336f90ff39093d47920c15688c45ac5d87/docs/commands/codelist.md#file-format) and a proposed extension for more than one namespace. The [reference cases](../tests/conformance/codelists/) contain synthetic data only. `sct` has not adopted the extension. Files describe membership for a stated purpose. They do not create concepts or make different identifiers equivalent.

## Compatibility

- **Classic:** keep `terminology: SNOMED CT`, `snomed_release` and numeric identifiers as used by `sct`. This profile requires an explicit release, including for children. It supports a portable subset of local includes and metadata. Run the [shared example](../tests/conformance/codelists/classic.codelist) in either tool.
- **Qualified:** replace the scalar `terminology` with a mapping containing `profile: 2` and `releases`. Qualify each reference, including exclusions and pending rows. `oct`, `sct` and other namespace keys may appear in the same list. Older readers must fail closed. Never downgrade these files by stripping prefixes or changing the header to a string.

In local tests on 23 December 2026, `sct codelist resolve` 0.29.1 and 0.31.0 treated two qualified members under `terminology: mixed` as comments and emitted an empty list with success. Both rejected the mapping before processing the body. This is why a new optional field alongside a scalar terminology would be unsafe. Recheck both the common behaviour and rejection on every attempted integration with `sct`.

## File contract

**CL001.** Use a UTF-8 file `<id>.codelist` with LF or CRLF. Delimit the initial YAML mapping with two lines of exactly `---`. Do not use a byte order mark, duplicate keys, tags, anchors or aliases. Reject malformed input and unsupported fields. A slug is 1 to 64 lower-case ASCII letters or digits with optional single internal hyphens. File stem and `id` must match.

**CL002.** The required fields are `id`, `title`, `description`, `terminology`, `created`, `updated`, `version`, `status`, `licence`, `copyright`, `appropriate_use` and `misuse`. Require non-blank strings for text, dates `YYYY-MM-DD` in order and an integer revision `version` from 1 to 4,294,967,295. Preserve the revision when reproducing the file. Increment it on any new revision. It is independent of the file profile, terminology release and [registry package version](registry.md). The experimental resolver accepts `status: draft` only. Use only fictional examples in this repository.

`includes` is an ordered sequence of distinct local references. Optional descriptive fields are `authors` (a list of names in `name` mappings, optionally with `orcid`, `affiliation`, `role`), `organisation`, `methodology`, `population`, `care_setting` (list), `tags` (list), `warnings` (list of `code`, `severity`, `message` mappings), `opencodelists_id`, `opencodelists_url` and `canonical_url`. Do not strip review records or other unsupported metadata to get a successful parse. Rich `signoffs` remain in the original `sct` workflow until their validation and preservation are agreed.

**CL003.** In a qualified file, `terminology.releases` maps each namespace slug to one non-blank release string. Use stable, unambiguous edition and release identifiers, including any national extension. A package must bind each slug to a durable system identifier and each release to an exact authorised snapshot. Use `sct` for SNOMED CT regardless of whether the reference was checked in GPS or a full edition. An `oct` identifier is exactly the canonical string in the [standard](standard.md). Represent all identifiers as text, including leading zeroes. Other namespaces use 1 to 128 ASCII letters, digits, dots, hyphens or underscores, starting with a letter or digit. For `sct` the structural check requires 6 to 18 ASCII digits. No reference can contain a space or colon within the identifier.

```yaml
terminology:
  profile: 2
  releases:
    oct: "fixture-1"
    sct: "fixture-2"
```

**CL004.** A body row has one reference, whitespace and a non-empty display. In classic files the reference is a bare numeric identifier. In qualified files it is `<namespace>:<identifier>`. A space followed by `#` starts a trailing comment. A leading `# ` marks an exclusion, `# ? ` a pending review. Keep blank lines and use `# concepts` or `# -- ` headings for other comments. Classic readers also accept the `# Resolved snapshot of ` heading emitted by `sct`. Fail on an unrecognised line. Require one direct entry per reference per file, including exclusions and pending rows. Do not infer new wording. A display is evidence to check against the authorised release. Never use it as the membership key.

```text
oct:123456    Fixture A
sct:123456    Fixture B
# oct:aaaaaa  Fixture C  # Explicit local exclusion
# ? oct:bbbbbb  Fixture D
```

## Composition

**CL005.** Start with an empty ordered set keyed by the case-sensitive pair `(namespace, identifier)`. Load each included list recursively, in the declared order. The first included instance of a reference establishes the position and display. Then apply active rows from the current file in source order. Direct entries override inherited displays and sources without moving earlier positions. Finally remove local exclusions. An exclusion affects only the list declaring it. A sibling can still contribute the same member. Pending rows neither introduce nor remove a member. Keep all pending rows visible in the source report. A pending decision anywhere in a dependency prevents release.

**CL006.** In this offline subset use bare slugs or `<slug>.codelist` in the root list's own directory. Each list declares every namespace and the same release used by its children. A qualified list can include a matching classic list. A classic parent can only include classic lists. Reject missing files, symlinks, path or URL includes, duplicate references to one file from a parent, incompatible releases, cycles and undeclared namespaces. Repeated subtrees reached by distinct paths are legal. Resolve against an immutable checkout.

**CL007.** The pilot limits each file to 4 MiB, front matter to 64 KiB and depth to 16 files including the root. Across the graph allow 64 distinct files, 16 MiB of source, 4,096 file visits and 1,000,000 direct or inherited rows processed during expansion. Reject a limit violation with no partial output. These local limits do not define the capacity of the terminology.

## Verification and release

```bash
./oct codelist tests/conformance/codelists/classic.codelist --format json
./oct codelist tests/conformance/codelists/qualified.codelist --format json
sct codelist resolve tests/conformance/codelists/classic.codelist --codelists tests/conformance/codelists
```

**CL008.** Return `research-only` results with ordered effective `members`, the winning file and line, root slug and a `sources` register. Include the original file digest, metadata, exclusions and pending rows for each contributing file. Preserve originals alongside results for provenance, including losing declarations and comments. The resolver reads no clinical database. It cannot verify assignments, check digits, activity, displays, reviewer identity or permissions. It does not assert that a list is complete or clinically appropriate.

Before any distribution, separately verify every namespace release, identifier and display, confirm intended use and population, resolve contradictions, pending entries and warnings, and obtain clinical review and permission for the whole dependency graph. [SNOMED terms](snomed-convergence.md) can apply to lists even without displays. Keep maps, subsets and adapted wording out of OCT unless rights are independently established. A change to a child can change the effective membership even when the parent is unchanged. Pin the complete graph and review the effective diff before reuse.
