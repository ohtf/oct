# Development scripts

## Reference tool

Run from the checkout, with Rust installed via rustup. For the Python tests activate a Python 3.13 virtual environment with the [development requirements](../tools/README.md).

| Command | Effect |
| --- | --- |
| `s/build` | Build the locked `oct` executable. Add `--release` for optimisation. |
| `s/lint` | Check formatting and run Clippy across the workspace. |
| `s/test` | Run the Rust and command-line tests. |
| `s/test-python` | Build and unpack a fresh wheel in a temporary directory, run the Python tests against it and remove it. Add `-v` for individual names. |

## Documentation

Activate the [documentation environment](../docs/developers/docs-setup.md) for Zensical.

| Command | Effect |
| --- | --- |
| `s/check-docs-nav` | Check the navigation and named exclusions with Python alone. Use `--built` to check an existing clean build too. |
| `s/linkcheck` | Build from scratch, then check navigation, source and local links, fragments, sitemap, search index and canonical URLs. |
| `s/docs` | Preview on the first available loopback port from 8000 to 8030. Override with `--dev-addr 127.0.0.1:PORT`. |

## Preview with Docker Compose

Use Bash and Docker with the Compose plugin. Start the Docker daemon and run these scripts from the checkout. They forward arguments and return the Compose exit status.

| Command | Effect |
| --- | --- |
| `s/up` | Serve the [documentation](http://127.0.0.1:8764/) and browse the [terminology files](http://127.0.0.1:8765/) locally. Use `s/up -d --build docs` to rebuild and run only the documentation in the background. |
| `s/down` | Stop and remove the project's containers and networks. Keep images and volumes by default. |
| `s/remove-containers-and-images` | Run `docker compose down --rmi local`. Also remove service images without a custom tag. The next start may need to rebuild them. Volumes are retained unless you pass `--volumes`. |

Keep unreviewed inputs out of `docs/` and `terms/`. These directories are mounted read-only and served as they appear in your checkout. Put local research under `.private/`, which is excluded from Git, the build context and the mounts.
