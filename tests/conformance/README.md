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
