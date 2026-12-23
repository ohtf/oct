# Command reference

Run `./oct --help` in a [working checkout](../developers/tooling.md). The [tracked reference](https://github.com/ohtf/oct/blob/main/tools/README.md) describes flags, file selection and exit status. `--format json` writes structured results to standard output. Errors go to standard error.

| Task | Command | What happens |
| --- | --- | --- |
| Check the namespace | `./oct validate` | Checks assignments, descriptions and provenance, including inactive entries. |
| Build a research snapshot | `./oct build --format json` | Validates and prints all concepts with credits in identifier order. |
| Review a revision | `./oct changes PREVIOUS` | Compares with a separate earlier namespace directory and flags changes to assignments, activity, descriptions and evidence for human review. |
| [Compose draft codelists](commands/graph.md) | `./oct codelist FILE` | Reports structural membership and sources. There is no clinical validation. |
| [Resolve an identifier](commands/search.md) | `./oct resolve r9j3jq` | Returns the exact record in JSON, including inactive entries. |
| Search concepts | `./oct find --lang en-GB r9j3jq` | Uses one language. Add `--include-inactive` for historical lookup. |
| Find missing translations | `./oct missing --lang fr` | Lists active identifiers without that language. |
| [Preview an assignment](commands/term.md) | `./oct new --dry-run` | Leaves the log and files unchanged. |
| Inspect evidence requirements | `./oct provenance --schema` | Prints the JSON Schema. `provenance r9j3jq` prints a template with description hashes. |
| Inspect drafts | `./oct search r9j3jq` | Finds matching filenames or descriptions recursively. |
| Rank drafts | `./oct similar "sample text"` | Compares words in files directly in the chosen directory. |
| Print completions | `./oct completions bash` | Prints a shell script. The separate `install` command can write a file. |
| Report the version | `./oct version` | Reads the version built into the tool. |

The `./oct` wrapper uses this checkout's `terms/` unless you supply `--terms PATH` or set `OCT_TERMS`. A standalone binary uses `terms/` relative to the working directory by default. A missing selected path is an error.
