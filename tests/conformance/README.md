<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Reference cases

`cases.json` contains hand-written, non-clinical fixtures and expectations for the [experimental storage format](../../spec/standard.md#3-concept-representation) and [identifier behaviour](../../spec/namespace-decisions.md). Schema 1 uses paths relative to a fresh temporary namespace directory. For each named case:

1. Write `files`, then apply `replace` if present. Strings are exact UTF-8 bytes, objects are JSON, integer arrays are raw bytes and `null` removes a fixture.
2. Pass `--terms <temporary directory> --format json` followed by `args` to the reference tool, or pass the same arguments to an implementation's adapter.
3. Compare parsed JSON with `expected`. Preserve array order. For `error`, require failure, no partial output and the given substring in the diagnostic.

`cargo test --locked --test conformance` exercises the Rust executable. With the [wheel installed](../../tools/README.md), `python -m unittest discover -s tests -p test_mint.py` exercises the Python API in process. Both use the same Rust implementation. A separate implementation can use the fixture without Rust or Python. Review proposed changes to the expectations with the specification. No automatic golden regeneration or external data is required.

The [evidence cases](evidence.json) exercise HTTPS syntax in the Rust register, Python wheel and independent pilot forms. The examples use reserved domains or addresses and no network requests. Acceptance says nothing about the contents or availability of a resource.

## Revisions

For each case in [revisions.json](revisions.json), put the `files` from `cases.json` in two separate temporary directories. Apply `replace` only to the current directory. Use `--terms CURRENT changes PREVIOUS --format json`. Check `changes` against `expected` or require the specified failure with no partial output. Verify the log and snapshot digests against the [documented bytes](../../tools/README.md#reviewing-a-revision). All strings and evidence are synthetic. Both adapters run these cases.

## Codelists

The hand-written [synthetic lists](codelists/) exercise [CL001 to CL008](../../spec/codelists.md). The expected rows give the qualified reference, display, source slug and one-based physical line, in effective membership order. No numeric string is asserted to be an assigned SCTID. Run `s/test --test conformance` and `s/test-python` to exercise these expectations. With the wheel and an independent `sct` installed, run `python -m tools.check_sct` to compare the classic list and check that older readers reject the extension. It reads only fixtures and needs no clinical database.

## Registry design

Run `s/test-python -p test_registry.py` to check the reduced [manifest, lockfile and decisions](registry/) against the [R14 design](../../spec/registry.md). The source files are the same codelist fixtures above, including two pending rows. Version ranges use an inclusive lower bound and exclusive upper bound. The notice cases give the expected outcomes for new resolution, isolated replay and current-use audit, in that order. `allow` means this one test places no restriction on the operation. All examples remain ineligible for publication. No live registry, credentials or signing keys are used.
