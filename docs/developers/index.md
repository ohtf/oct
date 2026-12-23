# Developer guide

The reference tool and the `oct_terminology` Python extension share a Rust library. Use them in an isolated checkout for development and research. Do not integrate their outputs into patient care.

1. [Install and test](tooling.md) the reference tool.
2. Read the [experimental storage rules](../specification/overview.md) and [command reference](../specification/cli-commands.md).
3. Test behaviour against the [shared cases](https://github.com/ohtf/oct/tree/main/tests/conformance) using temporary data.
4. [Build and check these docs](docs-setup.md) and follow the [contribution guide](../contributors/how-to-contribute.md).

The [pilot tools](https://github.com/ohtf/oct/blob/main/spec/pilot.md) are separate. They process public aggregate data or candidate descriptions in a private workspace. They cannot approve content or assign identifiers.
