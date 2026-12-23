# Documentation setup

From the repository root, use Python 3.13 and a virtual environment. Reuse the [developer environment](tooling.md#python-bindings) if you have it.

```bash
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

## Check the site

```bash
s/check-docs-nav
s/linkcheck
```

The first command checks page coverage and exclusions. The second builds `site/` with [Zensical](https://zensical.org/) and checks rendered navigation, local links, fragments, canonical URLs and source links. External services are never contacted. The historical design conversation is retained in Git and excluded from the site.

## Preview locally

```bash
s/docs
```

Open the printed loopback URL. Use `s/docs --dev-addr 127.0.0.1:8020` to select a specific port. The [Compose wrappers](https://github.com/ohtf/oct/blob/main/s/README.md) provide a container alternative. Keep research files outside `docs/` and `terms/`.
