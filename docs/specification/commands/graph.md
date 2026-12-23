# Ontology layers

An ontology can group concepts or assert relationships between them. Its authors must describe the intended use, the population and setting, limits and review status. A grouping suited to one task can introduce errors in another.

The namespace keeps the concept identifiers stable while those groupings change. Multiple ontology layers can refer to the same identifier. They can also use other namespaces if the licences permit it.

## Inspect an example

```bash
./oct codelist tests/conformance/codelists/qualified.codelist --format json
```

The example uses invented identifiers. Its six members include the same digits in three namespaces. A reference includes both the namespace and the identifier. A parent can include lists, override displays and exclude entries. The output preserves pending reviews and credits the file and line supplying each display.

This is an offline structural check. It does not verify clinical meaning, licence, activity or membership of an official release. Older `sct` tools can read the classic example only. Read the [portable codelist specification](https://github.com/ohtf/oct/blob/main/spec/codelists.md) and [registry design](https://github.com/ohtf/oct/blob/main/spec/registry.md) before proposing a change.
