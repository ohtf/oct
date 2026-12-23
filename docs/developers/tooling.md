# Install and test

## Rust reference tool

On Linux, install Git, Bash, a native linker and [rustup](https://rustup.rs/). Start outside an existing checkout. Rustup reads `rust-toolchain.toml`. The first run needs access to the Rust distribution and crates.io.

```bash
git clone https://github.com/ohtf/oct.git
cd oct
rustup toolchain install --no-self-update
./oct validate --format json
```

Expected output for the initial namespace:

``` { .json .no-copy }
{"active":1,"concepts":1,"valid":true}
```

Find the existing identifier and run the Rust checks:

```bash
./oct find --lang en-GB r9j3jq
s/lint
s/test
```

See the [command reference](../specification/cli-commands.md) for other operations. The [research snapshot](https://github.com/ohtf/oct/blob/main/spec/standard.md) carries no clinical approval.

## Python bindings

From the same checkout, use Python 3.13 with development headers and `venv` support. The tests build a fresh wheel. The final two commands install the local package in the virtual environment and check the namespace through it.

```bash
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -r tools/requirements.txt
s/test-python
python -m pip install --no-build-isolation --no-deps ./tools
python -c 'import oct_terminology as oct; print(oct.validate("terms"))'
```

Expected output:

``` { .text .no-copy }
{'active': 1, 'concepts': 1, 'valid': True}
```

Use `--force-reinstall` on the local package after modifying Rust. The [full reference](https://github.com/ohtf/oct/blob/main/tools/README.md) lists binding functions and environment variables.
