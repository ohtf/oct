# Find and search

Use `find` for validated concepts. It matches part of the identifier or any description in the requested language and returns at most one hit per concept. An exact language tag is required. There is no automatic fallback to another language.

```bash
./oct find --lang en-GB r9j3jq
./oct find --lang en-GB --include-inactive r9j3jq
./oct missing --lang fr
```

Use `search` to inspect drafts recursively or `similar` to compare wording directly in one directory. Neither command validates the namespace. Both accept `--lang` or `--directory`, default to `en-GB` and fail on unreadable input.

```bash
./oct search r9j3jq
./oct similar "sample text" --threshold 0.2
```

`similar` uses TF-IDF cosine similarity. It needs at least one word of two or more characters. A score measures shared wording. Check meaning and provenance separately before proposing a match.
