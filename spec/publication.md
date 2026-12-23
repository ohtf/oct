<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Sharing results of the R1 pilot

**Keep raw outputs private.** An aggregate can identify an entry when compared with a published count. A public branch, commit message, CI log or slide can disclose as much as a release. The pilot branch was already public on 23 December 2026. Check earlier versions as well as the proposed change. A correction in the latest copy leaves earlier copies in circulation.

These are proposed OCT checks. They confer no rights or clinical approval. They apply to AI-assisted code, analysis and drafting too. A human must check the results against the source data and documentation. Never distribute a comparator list, a join table or private reviews with a report. [Terminology contributions](contributions.md) have a separate hold.

## What to record before sharing

1. Identify the accountable editor, rights and disclosure reviewers, intended audience, medium, territories and use. Freeze the exact output, source versions, [input digests](../tools/pilot/releases.py), retrieval dates, commands and Git revision. Record any AI assistance, what the tool could see and who verified its work. Keep restricted details in approved custody.
2. Check the actual grant and account conditions for obtaining, storing, comparing and reporting each input. Distinguish a statistical publication from the standard or vocabulary it mentions. Resolve third-party rights, exceptions, database extraction and cumulative use. A public URL, an attribution or an aggregate result alone cannot supply permission.
3. Have a second analyst reproduce the figures from the frozen files. Record which versions, columns, dates, exclusions, denominators, joins and rounding rules they checked. Investigate differences. Distinguish ranking periods from scoring periods and dates of publication. Label retrospective comparisons, scenarios and clinical judgements separately.
4. Conduct the [disclosure review](#disclosure-review) across all outputs. Retain required credits, change notices, currency warnings, licence links and disclaimers on each standalone copy. Take the relevant notices with an extract, including references linked from the page. Output JSON, queue manifests and checksums are private working records and do not supply a publication notice.
5. Record dates, outstanding conditions, an explicit decision for the exact revision and a correction contact. Stop if a check is missing, a condition cannot be met or the output changes. For an earlier release of concern, freeze further distribution, preserve a restricted record of what was visible and when, and [report privately](https://openhealthtechnology.org/community/security/). Agree corrections, notices and any removal with the owner. Never silently rewrite history.

## Disclosure review

Check the whole history and the new output together, including examples, intermediate commits, filenames, metadata and screenshots. Record each comparison even if no issue is found.

- Look for source text, identifiers, per-record hashes, ranks, membership, maps, private links, personal information and diagnostic messages. A short description can be recognised from its hash. Check apparent matches against their context without putting the matched strings in the report.
- Compare totals with subtotals, changes between revisions, complementary percentages, cells with very few contributors, unusually dominant contributions and intersections of filters. Exact percentages can reveal a count when the denominator is known. Even a large count might refer to one identifier. A zero or complete match can disclose membership of a known list.
- For example, if a fictional report gives 410 parcels in total and 406 in one depot, withholding the second depot's count alone leaves it recoverable. Remove or combine the related figures as well. Recheck the result against earlier releases. Rounding and a minimum group size alone cannot certify a report.
- Preserve suppression and uncertainty. Never calculate or release an individual's hidden value. Withhold results if the comparison could expose a small cell, identify a site or person, reveal a restricted relationship or direct authors to particular entries. Do not provide an interactive service that lets a user repeat the comparison with one change at a time.

### Check a change of selection

Run the following in the restricted comparison workspace. Keep the selections, exact counts and working results there.

1. Pair each proposed result with previous releases and other tables using the same population. Check the identity of the year, field, unit and denominator first. A national count, a local minimum and a share among coded events can refer to different populations.
2. For each pair, count distinct contributors gained and lost **separately**. Check the largest share of each change and of the total volume that moved. A small net change can hide two large movements. Compare the same measures for the complements, for changes in uniqueness and after any evidence exclusions.
3. Check whether a reader could infer membership from the reported precision, the denominator and published row counts. Include a zero, complete match, interval endpoint or even a statement that a threshold was met. For a rank interval count how many entries in it actually occur in the scored field. For a local extreme count how many sites could fall in that band. Check revised and provisional inputs together.
4. Withhold related figures across all affected tables, or combine groups and round outwards where that preserves the conclusion. Check the new combination again. Escalate previously public examples and unresolved cases to the accountable editor. Document remaining inferences, the evidence inspected and the reason for each release decision.

For example, two selections of 20,000 places can have thousands of matches in common yet differ by one contributor in a smaller field. Cross-check [provider priorities](providers.md), [ETOS versions](etos.md), [mental health priorities](mental-health.md) and [other settings](settings.md) together. Apply the same check to [preferred wording](pilot.md#how-much-of-the-recorded-wording-is-present), [historical exclusions](review-time.md#do-the-remaining-names-match-recorded-wording), [measurements](measurements.md), [alternatives](alternatives.md) and [MeSH](mesh.md). The bands used here reduce precision. They do not establish permission or guarantee that no membership can be inferred.

Record what a reader could learn beyond the published statistics. A ranking made entirely from public counts can be repeated from those counts. Reporting its score against a separate standard, source selection or vocabulary can additionally reveal links to that material. If one row accounts for 12% of a fictional total, reporting a match above 90% establishes its inclusion and reporting a match below 10% establishes its exclusion. Check both directions, using the published limits where counts are uncertain. Keep the comparison private if the implication would disclose restricted material. Keep even a reproducible public ranking away from the writing team.

## Denominators and source notices

| Analysis | Independent check |
| --- | --- |
| [English general practice](coverage.md#english-general-practice) | Additions, including repeated and administrative entries. Include both activity states unless explicitly restricted. Keep `*` as 1 to 4 and 2.5 only as a midpoint estimate. Check rounding to tens and the quoted description field. |
| [National A&E](emergency.md#what-counted) and [providers](providers.md#method-and-reproduction) | Use the exact CSV identifiers. Reconcile each coded denominator with exclusions. Only some fields count once per attendance. Provider `*` spans 1 to 7. Preserve the provider bounds, eligibility rules and unknown category. |
| [Mental health](mental-health.md) and [community](community.md) | Count people, person-identifier pairs and activities separately. The exploratory mental health workbook suppresses 1 to 4 and rounds above five. Use its published counts and the documented formula corrections. Overlap of separately reported fields needs bounds. |
| [Admitted care](hospital.md), [diagnostic centres](centres.md) and [Scottish laboratory lists](laboratories.md) | Distinguish episodes, occurrences, activity and unweighted lists. Check version corrections, local variation and third-party exclusions. Do not infer coding rights from the statistical release. |
| [Six-source pilot](pilot.md#source-notices), [release history](source-history.md#source-notices), [measurements](measurements.md#sources-and-rights), [alternatives](alternatives.md#source-notices) and [MeSH](mesh.md#rights-and-notices) | Keep source credits and omissions, including historical versions. Count a recording identifier once per field. Check ambiguity against the whole relevant population before applying restrictions. Spelling cannot establish clinical equivalence. |
| [Global Patient Set](snomed-convergence.md#what-gps-provides) and [ETOS](etos.md#reproduce-privately) | Check the supplied package and purpose separately. Retain the GPS credit, origin, version and licence. Keep Information Standards separate from statistics. Do not infer UK activity or meaning from an International identifier lookup. |

### NHSBSA

NHS Business Services Authority. NHS Business Services Authority Open Data, England. See [October 2021 to October 2025](settings.md#medicines-sources) and [June and October 2026](medicines.md#reproduce) for the applicable months, versions and access dates, 22-23 December 2026. [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Third-party rights remain with their owners.

- [Prescription Cost Analysis (PCA) Monthly Administrative Data](https://opendata.nhsbsa.net/dataset/prescription-cost-analysis-pca-monthly-data). NHSBSA Copyright 2021-2026. Reconcile all items, including those with no usable identifier.
- [BNF SNOMED Mapping](https://opendata.nhsbsa.net/dataset/bnf-snomed-mapping). NHSBSA Copyright 2026. Use the same month and level, account for missing and conflicting links and never multiply item counts on a join.
- [Provisional Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/secondary-care-medicines-data-indicative-price) and [Finalised Secondary Care Medicines Data (SCMD) with indicative price](https://opendata.nhsbsa.net/dataset/finalised-secondary-care-medicines-data-scmd-with-indicative-price). Keep the two vintages separate. Count each reported organisation-product pair once per month, including zero and negative stock quantities. No administered doses can be inferred.

This AI-assisted analysis uses NHSBSA data and has not been reviewed or approved by NHSBSA. The dataset pages request contact with `DataServicesSupport@nhsbsa.nhs.uk` when planning to publish the data. Quote the exact titles, periods, methods and publication status. They distinguish this from the press route. The notices reviewed do not specify a prior approval requirement for these aggregate comparisons. Check previous contact and arrange any outstanding notification through an authorised person.

### Other conditions

Contains information from NHS England, licenced under the current version of the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). [Digital site exceptions](https://digital.nhs.uk/about-nhs-digital/terms-and-conditions) include Information Standards. The [NHS England statistics site](https://www.england.nhs.uk/terms-and-conditions/) has separate terms. Contains public sector information licensed under the Open Government Licence v3.0.

**Courtesy of the U.S. National Library of Medicine.** Fixed RxNorm and MeSH comparisons do not reflect the most current or accurate data available from NLM. No endorsement implied. Carry the [RxNorm statement and citation](pilot.md#articles-and-other-sources) and the [MeSH edition and terms](mesh.md#rights-and-notices) wherever relevant.

Use the [credited Orphanet pages](pilot.md#orphanet-packs). The website terms distinguish permission to use data from permission to link. Seek prior written consent for commercial or advertising links and express permission before linking directly to documents. Check the status of retrieval addresses in software before wider distribution. The requested AI statement concerns tools or services offered to third parties. Where applicable, explain the use of Orphanet/Orphadata data in development, the risk that results may misrepresent those data and Orphanet's lack of responsibility for output quality.
