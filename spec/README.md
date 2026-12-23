# `oct` specification

This folder holds the durable design decisions for Open Clinical Terminology (`oct`) - the things that need to outlive any single chat, issue, or pull request. If you are new to the project, read this folder before touching code or terminology.

## Reading order

1. [standard.md](standard.md) - the normative specification: what a concept is, the identifier scheme, and the namespace/hierarchy separation. Requirements carry stable codes (`NS001` etc.).
2. [ubiquitous-language.md](ubiquitous-language.md) - the canonical vocabulary. Use these exact terms in code, CLI, docs, and discussion.
3. [roadmap.md](roadmap.md) - what is built, in progress, and planned, with stable `R<n>` item codes.
4. [populating-the-initial-release.md](populating-the-initial-release.md) - how to investigate rights and human authorship separately for adoption and independent writing.
5. [queries.md](queries.md) - open questions awaiting a human decision (the RFCs).
6. [snomed-convergence.md](snomed-convergence.md) - strategic notes on the SNOMED GPS release and a possible SNOMED-official namespace + codelists + registry effort, and what `oct` should build that holds value on either path.
7. [registry.md](registry.md) - R14 registry design, release and withdrawal rules, dependency resolution and a tested example lockfile.
8. [coverage.md](coverage.md) - seven years of English primary care frequency, exact lookup in GPS and the limits of each as a measure of clinical coverage.
9. [pilot.md](pilot.md) - the open-source harvest, provenance, review queue and aggregate comparisons with GP recording and dispensing.
10. [contributions.md](contributions.md) - OHTF sign-off, the proposed review process and the temporary R12 hold. See also [clinical safety](../SAFETY.md).
11. [namespace-decisions.md](namespace-decisions.md) - R9 and R10 proposals, storage measurements, redraw costs and a migration plan.
12. [codelists.md](codelists.md) - the portable `.codelist` profile, proposed extension and membership tests for R13.
13. [clinical-pilot.md](clinical-pilot.md) - how to test useful coverage on independently written fictional tasks and record disagreements and potential harm.
14. [emergency.md](emergency.md) - how GP frequency transfers to five emergency care fields and how often their wording occurs in the six sources.
15. [review-time.md](review-time.md) - how to time a sample and budget for independent evidence, clinical review, integration, maintenance and evaluation.
16. [centres.md](centres.md) - how a national selection transfers between diagnostic centres and how much local lists can vary.
17. [hospital.md](hospital.md) - how rankings change with primary and secondary coding, day cases and bed days in admitted care.
18. [laboratories.md](laboratories.md) - how the six sources compare with three Scottish laboratory lists and which UK sources remain on hold.
19. [authoring.md](authoring.md) - how to commission and time original human descriptions separately from adopted content and clinical evaluation.
20. [medicines.md](medicines.md) - how product selections transfer between community dispensing and trust stock records.
21. [settings.md](settings.md) - how many identifiers can serve four settings at once, how often selections change and what happens when products are renumbered.
22. [providers.md](providers.md) - how national selections transfer to individual A&E providers, what changes when each provider is left out and bounds on two fields matching in one attendance.
23. [etos.md](etos.md) - what a published specification adds to earlier recording frequency for three A&E fields.
24. [read-back.md](read-back.md) - proposed human tests of synthetic references, including missing namespaces and wrong identifiers that still resolve.
25. [measurements.md](measurements.md) - what CMO, MMO and MAxO add to the spelling comparisons, how much depends on a few observations and why all three remain outside the review pools.
26. [alternatives.md](alternatives.md) - how alternative descriptions affect matching and ambiguity, including case-sensitive units and nine Orphanet languages.
27. [mental-health.md](mental-health.md) - how the four-setting selection transfers to recorded mental health diagnoses and a new presenting complaint field.
28. [community.md](community.md) - how often community care activities could carry a coded observation, value and unit together.
29. [source-history.md](source-history.md) - changes between releases, editor annotations, conflicting identifiers and historical licences in SYMP, DOID and OBI.
30. [mesh.md](mesh.md) - what ten English MeSH editions add to the spelling comparisons and which frequent matches lose uniqueness.
31. [publication.md](publication.md) - how to check permissions, notices, denominators and what a reader could infer from several reports together.
32. [clean-room.md](clean-room.md) - how to document independent selection, isolate each writer's commission and reconcile signed returns before review.
33. [model-evidence.md](model-evidence.md) - limits on AI assistance, evidence for indirect training inputs and a proposed non-clinical test of provenance.

## How this folder relates to the rest of the repo

- The normative rules that were historically embedded in the root `README.md` (the `NS0xx` requirements) are migrated here. The README remains the public-facing overview; `spec/standard.md` is the source of truth for the specification itself.
- The [conformance suite](../tests/conformance/README.md) defines behaviour shared by the [Rust reference tool and Python bindings](../tools/README.md).
- When code and spec disagree, that is a bug in one of them. Fix it in the same change, or record the divergence in [queries.md](queries.md).
