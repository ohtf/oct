# Namespace rules

One identifier stands for one concept. Each language can give the concept a preferred description and alternatives. Adding a translation reuses the assignment. A new meaning needs a new identifier. Keep an inactive concept available for historical lookup.

The [standard](https://github.com/ohtf/oct/blob/main/spec/standard.md) requires unique, non-semantic, permanent identifiers (NS001 to NS003). It also sets requirements for length, spoken communication, filenames, capacity and recognition (NS004 to NS008). The reference tool currently draws six lower-case Crockford Base32 characters.

## Experimental storage

- `terms/terms` records each assignment once with its UTC timestamp. Never delete, rewrite or reorder existing entries.
- `terms/<language>/<identifier>.oct` stores UTF-8 descriptions. The first line is preferred in that language.
- `terms/provenance/<identifier>.json` records activity, the concept origin and a credit for every description. Evidence can differ by language or line.

[Validation](cli-commands.md) checks consistency and spelling collisions. Only an independent reviewer can decide whether the evidence supports the meaning and right to redistribute it. See [how to contribute](../contributors/how-to-contribute.md).
