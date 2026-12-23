# How to contribute to Open Clinical Terminology (`oct`)

Code, documentation and study design are open for contributions. **New terminology is on hold** until the project agrees the [R12 review process](https://github.com/ohtf/oct/blob/main/spec/contributions.md). Discuss clinical scope without posting unverified descriptions.

## Prepare one change

1. Check the [roadmap](https://github.com/ohtf/oct/blob/main/spec/roadmap.md) and [open issues](https://github.com/ohtf/oct/issues). Describe the problem and intended result. Link the issue or discussion and cite the roadmap item.
2. Fork [ohtf/oct](https://github.com/ohtf/oct), clone your fork and make a branch from current `main`. Follow the [developer setup](../developers/tooling.md). Use fictional, non-clinical fixtures. Never include patient data in examples, logs or screenshots.
3. Check the diff, update tests and documentation together and run the [repository checks](https://github.com/ohtf/oct/blob/main/agent-instructions.md#before-every-commit). Stage only the files you mean to change. Keep local data and reports in `.private/`.
4. Read the [Developer Certificate of Origin](https://openhealthtechnology.org/community/dco/) and confirm any employer permission you need. Sign off each commit using your real name and an email you control. The sign-off becomes public. You keep your copyright. See [attribution and licensing](../attribution.md).

```bash
git diff --cached --check
git diff --cached
git commit -s
git log -1 --format=full
```

Check the `Signed-off-by` line. Push your branch to your fork and open a pull request against `ohtf/oct` on `main`. State the change, how you checked it and any effect on safety, evidence or licensing. Respond to review on the same branch.

## Review clinical evidence

Each concept needs an origin and a credit for every language and description under [R5](https://github.com/ohtf/oct/blob/main/spec/standard.md#provenance-register). For adopted content, verify the release, file checksum, precise field, authorship, modifications, rights to adapt and redistribute, and attribution. Check translations separately.

AI-generated clinical content is prohibited, including rewrites and translations. For original work, document how people chose the meanings and wrote the descriptions independently. Keep model suggestions, comparison lists and evaluation tasks away from the people choosing or writing content. Stop and report any unexpected input privately. See the [population plan](https://github.com/ohtf/oct/blob/main/spec/populating-the-initial-release.md).

Check the meaning, distinguishing qualifiers, ambiguity and existing identifiers independently. Obtain bilingual review where needed. Keep prior assignments, including inactive ones. Do not reserve a new identifier while evidence is incomplete. A DCO sign-off or a passing validator cannot establish clinical correctness. Keep [review forms](https://github.com/ohtf/oct/blob/main/spec/pilot.md#record-the-first-500-reviews) out of Git.

## Report concerns privately

Follow the [OHTF security policy](https://openhealthtechnology.org/community/security/) for suspected vulnerabilities, sensitive safety problems or exposed data. Use **Security → Report a vulnerability** on GitHub when available, or email [security@openhealthtechnology.org](mailto:security@openhealthtechnology.org). Give the affected revision and potential impact without credentials or patient details. Keep the report out of public issues. Use the [code of conduct](../code-of-conduct.md#reporting-an-issue) for behaviour concerns.
