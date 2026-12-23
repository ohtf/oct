# OCT reference tool

Use `./oct` from a checkout with Bash, a native linker and [rustup](https://rustup.rs/). The first run builds the locked Rust executable. The CLI requires no Python installation. These are local research tools. Do not use the results in patient care.

```sh
rustup toolchain install --no-self-update
./oct version
./oct validate --format json
./oct find --lang en-GB r9j3jq
./oct new --dry-run
```

The initial checkout reports `{"active":1,"concepts":1,"valid":true}`. The last command previews the log and destination without reserving an identifier. `s/build --release` builds `target/release/oct`. Both `./oct` and the former `python tools/oct.py` entry point invoke the Rust executable. Existing `new`, `search`, `similar`, `-d`, `-l` and `--language` calls still work.

## Command reference

Use `--terms PATH` to select a different namespace, then `OCT_TERMS` if no flag is set. The wrapper defaults to this checkout's `terms/`. The standalone binary defaults to `terms/` in the current directory. Explicit relative paths are relative to the caller. Path options accept `~` and `~/`. A missing selected namespace never falls back to another checkout.

| Command | Behaviour |
| --- | --- |
| `oct build` | Validate everything before emitting a TSV for inspection. `--format json` includes the full provenance register, inactive concepts and `research-only` status. Use `--baseline-log PATH` to check history. |
| `oct changes PREVIOUS` | Compare the selected namespace with a separate earlier namespace directory. Print the identifiers, activity and description or evidence changes that need review. See [reviewing a revision](#reviewing-a-revision). |
| `oct codelist FILE` | Compose an offline [draft `.codelist`](../spec/codelists.md) and print JSON. `oct_terminology.codelist(path)` returns the same result. This structural check ignores `--terms` and never looks up a clinical release. |
| `oct completions install --shell zsh` | Create `~/.zfunc/_oct`. Put `fpath=(~/.zfunc $fpath)` before `compinit` in your shell setup. Omit `--shell` for detection, use `--dir PATH` for a different location or `--dry-run` to preview. Existing files and shell profiles are left alone. `oct completions bash` prints the script. Also supports fish, PowerShell and Elvish. |
| `oct find --lang en-GB QUERY` | Validate, then match a substring of the identifier or any description. Return at most one hit per active concept in that exact language. Use `--include-inactive` for historical lookup. |
| `oct missing --lang es-419` | List identifiers of active concepts without that language. No text is generated. |
| `oct new --lang en-GB` | Permanently reserve an identifier and create an empty draft. `--directory PATH` changes the draft destination only. Supply `--baseline-log PATH` to check the previous assignments under the allocation lock. See the precautions below. |
| `oct provenance [IDENTIFIER]` | Print a blank JSON record. An identifier supplies line hashes from the language files. Use `--adopted` for upstream fields or `--schema` for the JSON Schema. No file is changed. |
| `oct resolve IDENTIFIER` | Validate, then return exactly one concept as JSON, including activity, all languages and full provenance. Requires an exact canonical identifier. Unknown identifiers are errors. Use `find` for search. |
| `oct search QUERY` | Search identifiers and UTF-8 `.oct` draft text recursively without validating the namespace. |
| `oct similar QUERY --threshold 0.2` | Rank `.oct` drafts directly in the chosen directory by TF-IDF cosine similarity. The query contributes to the fitted corpus. Use at least one word of two or more characters. Scores run from 0 to 1 and measure wording only. |
| `oct validate` | Check [the experimental profile](../spec/standard.md#3-concept-representation), including inactive concepts, orphans, duplicate descriptions, UTF-8, source evidence and description hashes. `--baseline-log PATH` requires all previous assignments in their original order. |
| `oct version` | Print the version from `Cargo.toml`. |

`--format json` gives structured data on stdout. The default is `--format text`. Failures write a diagnostic to stderr. The executable exits 0 on success (including no hits), 1 on an operation failure and 2 on invalid arguments. `search` and `similar` default to `en-GB` and accept `--lang` or `--directory`. Both fail on unreadable input. Similarity ignores unrelated files. Unlike the former Python implementation, the tool rejects invalid language tags and unparseable or duplicate assignments before writing.

Use `build --format json` for interchange. Keep identifiers as strings. The text view is for terminal inspection. In spreadsheets disable formula evaluation, set columns to text before importing and check the export against the original. [Number detection can silently change an identifier](../spec/namespace-decisions.md#spreadsheet-interchange), even in a quoted field.

## Reviewing a revision

Take two frozen, complete profile 1 directories from independently checked revisions. Use `./oct --terms CURRENT changes PREVIOUS --format json` or `oct_terminology.changes(current, previous)`. Both directories must validate. A missing assignment, edited earlier log line or invalid credit stops comparison. The [first historical contribution](../spec/standard.md#provenance-register) predates this profile. Use its Git history and the earlier log directly for that initial check.

The report gives SHA-256 of each exact log (`log_sha256`) and each `build --format json` output including the final LF (`build_sha256`). The pilot's private `snapshot_sha256` uses a different encoding, with sorted JSON keys. Keep the correct hashes with the Git revisions and the review. A digest only identifies the bytes. Restrict access to the report, which contains identifiers and may disclose changes to a private proposal.

- `active_before: null` indicates a new assignment. A Boolean change indicates withdrawal or reactivation. Existing inactive concepts count too.
- `origin_changed` on a concept flags a change to its own evidence. `credit_sequence_changed` flags a change in the sequence of language and position pairs in the credits array.
- Each changed description has a language, one-based position and `wording` (`added`, `removed`, `replaced` or `unchanged`). Position 1 is preferred. A change in order can replace several positions. `origin_changed` here compares the evidence for this position, including whether it inherits the concept origin. Adding or removing a position changes its evidence.
- For a new or replaced active description and on reactivation, `previous_identifiers` lists other assignments that had the same [folded spelling](../spec/standard.md#identity-and-descriptions) in that language in the earlier directory. This includes inactive assignments. Earlier releases, synonyms and other languages still need checking.

Review both complete records with `resolve` and inspect the Git diff. The comparison ignores JSON formatting and description line endings. The [private Git review](../spec/contributions.md#rehearse-review-of-the-integrated-revision) includes those differences, checks the two parents of a merge and assigns independent checks. Neither tool can detect a change of intended meaning with no change to the records. A successful comparison provides no clinical or rights decision. The [R12 hold](../spec/contributions.md#current-enforcement) remains in force.

## Working with a draft

Reserve an identifier only after human review and permission to proceed. Never use a patient record or an unreviewed candidate as input. To experiment, use `--terms` with a separate empty directory outside the public checkout. Tests use disposable namespaces.

1. Check for existing meanings. Add translations to an existing identifier without minting again.
2. For an existing namespace take a verified, separate copy of the last integrated log. Preview with `new --dry-run --baseline-log PATH`. The preview checks history, the namespace root layout and destination without locking or writing. Supply the same option on the real `new`. It checks again under an exclusive lock before creating the draft and appending a UTC assignment. The baseline must be a valid, non-empty byte prefix ending at a record boundary. Keep it outside the namespace. An unfamiliar root entry can indicate a newer format. Stop writing and check the [profile](../spec/standard.md#identity-and-descriptions). Omit the baseline only for a new disposable namespace. Writers must share a checkout and a filesystem supporting file locks. Independent clones need an integration check. Recover any failed reservation manually before retrying.
3. The author supplies UTF-8 descriptions. The first line is preferred. Move any external draft to its language directory. Until it has wording and provenance, `validate` and `build` will fail.
4. Run `provenance IDENTIFIER` or `provenance IDENTIFIER --adopted`. Review the output before saving `terms/provenance/IDENTIFIER.json`. Preserve any existing credits. Supply the activity flag and human evidence for the concept and each description. Use a separate `origin` on a credit when its source differs.
5. Validate against the prior log. Inspect the diff for changed meaning, authorship, licensing and attribution. A successful build cannot verify these decisions.

## Python 3.13

From the repository root with rustup and Python development headers installed:

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -r tools/requirements.txt
s/test-python
python -m pip install --no-build-isolation --no-deps ./tools
python -c 'import oct_terminology as oct; print(oct.validate("terms"))'
```

`s/test-python` builds and tests a temporary wheel, independent of any installed copy. Reinstall after Rust changes with `--force-reinstall`. `oct_terminology` calls the Rust library in process. `validate`, `build`, `find`, `missing`, `new`, `resolve`, `search` and `similar` take the namespace path first. `run("--terms", path, "provenance", "--schema")` exposes the full command surface. The functions return Python values and raise `ValueError` for rejected calls. The [conformance suite](../tests/conformance/README.md) exercises the binary and the bindings.

`validate`, `build` and `new` accept `baseline_log=path`. Use `new(root, baseline_log=path, dry_run=True)` to preview.

`oct_terminology.description_key(text)` returns the [profile 1 lookup key](../spec/standard.md#identity-and-descriptions) used by `validate` and `find`. It applies NFC, Unicode lowercasing and whitespace folding in Rust. It neither validates the text nor identifies a concept. Preserve the original string for display and provenance.

The separate [source pilot](../spec/pilot.md) uses Python's standard library. Its `gaps` command, [alternative description](../spec/alternatives.md) and [MeSH](../spec/mesh.md) comparisons, [original panel checks](../spec/authoring.md) and `revision` command also need the installed bindings. The [clean-room rehearsal](../spec/clean-room.md) prepares separate writer packets and checks the returned record before any comparison. None has an automatic route into the namespace.

## Dependency choices

Reviewed 22 December 2026 against [crates.io](https://crates.io/) and [PyPI](https://pypi.org/project/maturin/). The [locked workspace](../Cargo.lock) uses `anyhow` for errors, `clap` and `clap_complete` for arguments and shell scripts, `serde`, `serde_json` and `schemars` for typed evidence and schemas, `sha2` for change detection, `time` for UTC records, `getrandom` for unbiased draws, `unicode-normalization` for NFC and `libc` for Unix pipe handling. `tempfile` is test-only. The separately built Python extension uses PyO3 0.30.1 and maturin 1.17.0 with the Python 3.13 stable ABI. Removing it leaves the CLI independent of Python. This replaces the Click, filelock and scikit-learn toolchain.

Direct dependencies offer MIT or Apache-2.0 terms, with Unicode notices for normalisation. Preserve applicable third-party notices before distributing binaries. Derive macros, Rust build scripts and the wheel backend execute at build time. Review lock changes and run `cargo audit`, the Rust checks and the Python wheel tests before upgrading. Packages are local only.

On 23 December 2026 the codelist reader adopted [`noyalib` 0.0.65](https://github.com/sebastienrousseau/noyalib/releases/tag/v0.0.65), the YAML parser used by `sct`. This avoids a separate YAML implementation. The [registry release](https://crates.io/crates/noyalib/0.0.65) requires Rust 1.89. The six added packages offer MIT or Apache-2.0. `cargo audit` found no advisory in the lockfile. The build script checks the compiler version and coverage flag. Only `std` and `lossless-u64` are selected. File includes in YAML are disabled. The reader limits input and nesting and rejects duplicate keys, anchors and tags. Recheck the [security policy](https://github.com/sebastienrousseau/noyalib/blob/main/SECURITY.md) and run the portable cases against `sct` on updates. The parser is confined to codelist metadata, so it can be replaced without changing the namespace.
