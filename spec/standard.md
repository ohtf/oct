<!--
SPDX-FileCopyrightText: 2022-2026 Dr Marcus Baw and Baw Medical Ltd
SPDX-License-Identifier: CC-BY-4.0
-->

# `oct` standard

The normative specification for Open Clinical Terminology. Requirement codes (`NS001` etc.) are stable and may be cited from commits, issues, and discussion. Sections still under active RFC are marked; where this document and the root `README.md` disagree on detail, this document is authoritative.

## 1. Concept identifiers (namespace)

One core function of `oct` is to provide a namespace of concept identifiers. Each concept has exactly one identifier that can be referenced from clinical systems and from separate ontology layers.

- **NS001 Unique** - each identifier uniquely identifies a single concept within the terminology.
- **NS002 Non-semantic** - the identifier conveys no meaning about the concept it represents.
- **NS003 Persistent** - once assigned, an identifier is never reused for a different concept and is never deleted. Inactive concepts are marked inactive but retain their identifiers.
- **NS004 Short** - the identifier is as short as is compatible with the other requirements.
- **NS005 Human-communicatable** - it can be spoken aloud without ambiguity.
- **NS006 URL- and filename-safe** - usable in URLs and filenames with no special encoding.
- **NS007 Future-proof** - the identifier space is large enough to accommodate a very large number of concepts.
- **NS008 Recognisable** - the format is recognisable as belonging to `oct`.

### 1.1 Identifier format

Identifiers use the [Crockford Base32](https://www.crockford.com/base32.html) alphabet in lowercase (`0123456789abcdefghjkmnpqrstvwxyz`). Omitting `i`, `l` and `o` reduces visual confusion with digits. The alphabet also omits `u`. These characters work in URLs and filenames. Speech and recognition (NS005 and NS008) still need human testing. [Identifiers from other namespaces fit this format](namespace-decisions.md#can-a-bare-identifier-identify-the-namespace). Never infer the namespace from the format.

The current implementation mints **6-character** identifiers, giving 32^6 ~= 1.07 billion values. Identifiers are generated randomly (not sequentially) so they carry no ordering or issuance information, reinforcing NS002.

`resolve` requires exactly six lower-case alphabet characters, including leading zeroes. It returns the full record of a known concept, active or inactive, and fails on any other input. `find` does a broader text search. The [proposed allocation and migration rules](namespace-decisions.md) await decisions on length, checksums and exhaustion in [queries.md](queries.md) (`Q-ID-*`).

Store and exchange identifiers as exact strings. [Spreadsheet conversion](namespace-decisions.md#spreadsheet-interchange) can turn one identifier into another valid string. Check the original text before relying on a round trip.

## 2. Namespace/hierarchy separation `RFC`

Trying to hold both a permanent namespace **and** a comprehensive evolving hierarchy in one artefact has proven intractable for existing terminologies. `oct` separates them:

- The **namespace** (this project) owns identifiers and their internationalised descriptions, and guarantees their permanence.
- One or more **ontology layers** express hierarchy and relationships by *referencing* `oct` identifiers. They may be maintained by `oct` or by third parties, may disagree with one another, and may evolve freely without threatening namespace stability.

This keeps the guarantee `oct` most needs to make (permanent, stable identifiers) decoupled from the part that must be free to change (clinical hierarchy).

## 3. Concept representation

> Status: experimental profile 1, implemented to test R9. The final choice remains open in [queries.md](queries.md) (`Q-REPR-*`). Do not distribute a clinical release under this profile.

### Identity and descriptions

One assignment in the creation log defines one concept. Each description file refers to that assignment by its filename. Translations share the identifier and the provenance record. Keeping text in separate directories lets translators work without changing other languages. Storing the activity flag once prevents conflicting states between languages. The JSON build supplies a joined view for testing. In the [file layout experiment](namespace-decisions.md#one-file-or-several), both layouts gave the same number of merge conflicts. Review the final integrated wording and credits even after a clean merge.

```text
terms/
|-- terms
|-- provenance/
|   `-- <identifier>.json
`-- <language>/
    `-- <identifier>.oct
```

`terms/terms` is append-only. Write one UTC RFC 3339 timestamp, a single space, the canonical identifier and a newline per assignment. The reader accepts a final record without a newline and both `Z` and `+00:00`. Preserve the order and contents of existing lines on integration. Git records changes to wording and provenance. A deleted file or a rewritten Git history cannot release an identifier for reuse. Before merging, compare the log with the target branch and check that each previous identifier still names the same meaning. A change of meaning requires a new assignment. Retain the old descriptions and mark the previous concept inactive.

When supplied to `validate`, `build` or `new`, `--baseline-log` must be a non-empty, valid creation log. Its exact bytes must prefix the current log, including line endings. A final unterminated record can acquire a line ending before the next record. Take the baseline from a trusted independent copy. Comparing the log with itself or with an earlier truncated copy cannot detect lost assignments. `new` checks the baseline inside the allocation lock. A dry run has no lock and reserves nothing.

Each assigned identifier needs at least one `<language>/<identifier>.oct` file. Line 1 is preferred. Each subsequent line is an alternative description, in display order. Use UTF-8 without a byte order mark, one non-empty description per line, with LF or CRLF separators and an optional final newline. No surrounding whitespace or embedded control characters. The language directory uses a restricted BCP 47 spelling: two or three lower-case ASCII letters, an optional title-case four-letter script and an optional two-letter upper-case or three-digit region, separated by hyphens. Examples: `en-GB`, `ja`, `zh-Hant-TW`, `es-419`. Registration of the tag and the suitability of a translation require human review.

The same one-line rule applies to provenance text. Reject [Unicode format controls](https://www.unicode.org/Public/17.0.0/ucd/extracted/DerivedGeneralCategory.txt) except the joiners U+200C and U+200D. Combining marks, joiners, Hangul fillers and the Braille blank cannot by themselves supply the text. Preserve the original bytes, including accents and internal non-breaking spaces. Check rendering and language-specific use of these characters with a reader of the language.

Profile 1 admits only the creation log, the allocator's optional `.mint.lock` file, `provenance/` and language directories at the namespace root. An unrecognised entry stops validation, allocation (including preview) and preparation of a provenance record for an identifier. A [migration rehearsal](namespace-decisions.md#mixed-length-rehearsal) tested this before introducing any longer strings.

`validate` rejects repeated descriptions within a file or across active concepts in a language after NFC, Unicode lowercasing and whitespace folding. This deliberately sends even legitimate homonyms for review. It cannot detect all synonyms or establish that two meanings coincide. The provisional rule needs a review of ambiguity and case-sensitive units before clinical use. `find` uses this same key and only the requested language. `missing` lists active concepts without that exact language.

### Provenance register

`terms/provenance/<identifier>.json` records `active` (Boolean), `origin` and a complete `credits` array. Use `./oct provenance --schema` for the structural JSON Schema and `./oct provenance <identifier>` for the blank template with computed description hashes. `--adopted` selects the adopted template. Only a human can decide which origin applies and complete the evidence. The [existing record](../terms/provenance/r9j3jq.json) credits the original Git contributor. Its wording is byte-identical to the [first recorded contribution](https://github.com/ohtf/oct/commit/b1dea1ca2b0fe65ce4d05240dc5389828a87ad59). The log timestamp dates the assignment record, which came later.

| `origin.kind` | Required evidence |
| --- | --- |
| `crowdsourced` | `contributor` and public HTTPS `evidence` of the human contribution. Keep attribution separate from the contribution agreement. |
| `adopted` | `source`, `source_id`, `release`, `url`, original download `sha256`, selected `field`, `licence`, `licence_url`, `attribution`, `retrieved` (actual `YYYY-MM-DD`), `transformation` (write `verbatim` if unchanged) and public HTTPS `human_authorship_evidence`. |

Every credit identifies `language` and one-based line `position`, with lower-case `sha256` of that line's exact UTF-8 bytes excluding LF or CRLF. An optional credit `origin` overrides the concept origin for a separately sourced description or translation. Every description must have exactly one matching credit. The validator rejects orphan records, unknown fields, blank evidence, changed wording without updated hashes and malformed source data. Nothing here permits AI-authored descriptions.

Use the same [HTTPS syntax](../tests/conformance/evidence.json) in the register and private review. Start with `https://` and a dotted ASCII domain name without a port or user information. Use percent encoding for non-ASCII characters and spaces in paths, queries and fragments. The tool checks syntax offline. A reviewer must verify that the reference is public, safe to share, stable and relevant to this specific contribution. Never include personal details or access tokens in a link.

The provisional licence list is `CC0-1.0`, `CC-BY-4.0`, `OGL-UK-3.0`. A licence string alone cannot clear the release, database rights, third-party material or authorship. Check the actual field, any transformations and the required notices before merging. Keep other cases, including the US public-domain question, in the [private pilot](pilot.md) until reviewed. `active` describes namespace state only. It conveys no clinical assurance.

## 4. Encoding

All terminology files are **UTF-8**. Tooling MUST verify this and MUST reject or flag non-UTF-8 content.

## 5. Reference implementation and tooling `RFC`

The [Rust reference tool](../tools/README.md) and Python bindings share a single library. Its JSON build contains `schema: 1`, `status: "research-only"` and an array of `concepts`, sorted by canonical identifier. Each contains `identifier`, `created`, `descriptions` (language to ordered lines), `active`, `origin` and `credits`. A failed validation emits no partial snapshot. The text view is a TSV for local inspection and omits provenance. Keep the complete register with any reviewed data.

`changes PREVIOUS` compares the selected namespace with a separate earlier directory. It validates both, checks that the creation log preserves the earlier assignments and [reports changes](../tools/README.md#reviewing-a-revision) for human review. A current description can have a valid credit even if its intended meaning has changed. Always review both versions.

The [conformance suite](../tests/conformance/README.md) defines expectations shared by the executable and the installed Python wheel.
