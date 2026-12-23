# Preview an assignment

Use `new --dry-run` to see the destination without reserving an identifier. The current command is `new`. The old `term new` example is obsolete.

```bash
./oct new --lang en-GB --dry-run
```

**Omitting `--dry-run` permanently reserves an identifier.** New terminology is on hold pending [the contribution decision](https://github.com/ohtf/oct/blob/main/spec/contributions.md). Use temporary namespaces for tests. Reuse an existing identifier for another language.

For a real assignment the tool locks the namespace, checks for prior use, creates an empty draft and appends the UTC timestamp and identifier to `terms/terms`. `--directory` changes where the draft goes. It does not create a separate namespace. The lock protects writers sharing the same checkout. Integrating separate copies still requires review.

An empty draft fails validation until a human supplies descriptions and evidence. Inspect the log and destination after any write failure before attempting recovery. Never remove an assignment to fix an error. See the [draft workflow](https://github.com/ohtf/oct/blob/main/tools/README.md#working-with-a-draft).
