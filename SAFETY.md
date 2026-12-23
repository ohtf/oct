<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Clinical safety

**Research only. Do not use OCT or its outputs in patient care.** Developers and clinical reviewers use the reference tool locally to inspect a proposed namespace, test identifiers and evaluate aggregate public data. The pilot has no patient population, patient inputs or clinical performance claim. Never enter patient data. Do not use the pilot for diagnosis, prescribing, reporting individual results or selecting patients.

This is an initial hazard record for human review. There is no signed safety case, accepted residual risk or clinical release. The project lead is the escalation point and must arrange named clinical safety leadership before work intended for care. No Clinical Safety Officer appointment is asserted here. Report sensitive hazards [privately to OHTF](https://openhealthtechnology.org/community/security/), including the affected revision and potential impact. Omit patient details.

## Open hazards

All entries are open. Initial and residual severity, likelihood and risk remain unassessed for every entry. The roles below describe who should investigate each issue. Controls need clinical evaluation even where technical tests pass.

| ID | Cause and possible harm | Current controls and evidence | Further work and responsible role |
| --- | --- | --- | --- |
| OCT-H1 | Reused identifiers or changed meanings could reinterpret a previous record and lead to an incorrect decision. | [Append-only history and shared assignments](spec/standard.md#identity-and-descriptions), [collision tests](src/assignments.rs), [conformance cases](tests/conformance/README.md). | Maintainer: integrate allocations in one place. Clinical reviewer: compare old and new meanings and preserve withdrawals. |
| OCT-H2 | A shared spelling, missing qualifier or inaccurate translation could cause a wrong selection. | [Language-specific lookup](tools/README.md), [duplicate and language checks](tests/test_review.py), [evidence hold](spec/contributions.md). | Clinical and bilingual reviewers: check ambiguous and easily confused descriptions, units and display truncation. |
| OCT-H3 | Frequent additions could distract from omissions in a setting, leading to missed information or forced miscoding. | [Held-out counts](spec/coverage.md), [proposed independent clinical study](spec/clinical-pilot.md) and [synthetic scoring tests](tests/test_study.py). | Study lead: assess rare and high-consequence work independently, including appropriate abstention and expert search. Escalate all severe flags, including overruled judgements. |
| OCT-H4 | Treating a spelling, map or ingredient link as equivalent to a product could cause a medication error. | [Aggregate comparisons only](spec/pilot.md#medicines-separate-the-ingredient-from-the-presentation), [tests](tests/test_pilot.py). | Pharmacy lead: review exact presentations and intended uses before proposing any medicines scope. |
| OCT-H5 | A research snapshot, obsolete version or partial codelist could enter a care system and omit or misclassify people. | [Research-only JSON](spec/standard.md#5-reference-implementation-and-tooling-rfc), [codelist version and inclusion tests](tests/test_codelist.py), [release and review restrictions](spec/contributions.md). | Maintainer and deploying organisation: verify versions, status, completeness, rollback and safety notices. Prevent unapproved imports. Test older readers for silent omissions. |
| OCT-H6 | An indirect dependency could change a cohort or remain in use after a safety recall. | [Proposed withdrawal rules](spec/registry.md#withdrawals-and-safety-notices) and [offline examples](tests/test_registry.py). No operational notice service exists. | Registry operator and local safety lead: agree escalation and expiry rules, test notification and isolation through mirrors and review each effective change before use. |

For a suspected error stop affected distribution and testing, preserve the version and non-identifiable evidence and assess downstream impact. Escalate to the project lead and relevant safety leads. Record the decision, affected versions, correction, notification and retest. Never erase the identifier. Review hazards on each relevant change and before any release.

## Medical-device and NHS applicability

- **Decision status:** pending. No named decision-maker, decision date or sign-off has been supplied. The project lead should appoint the responsible decision-maker and obtain specialist advice before any change of intended use. Proposed next review: before a clinical study or release, or by 31 March 2027, whichever comes first.
- **Evidence considered on 22 December 2026:** [project scope](README.md), [reference tool](tools/README.md), MHRA guidance on [borderline products](https://www.gov.uk/guidance/borderline-products-how-to-tell-if-your-product-is-a-medical-device), [software](https://www.gov.uk/government/publications/medical-devices-software-applications-apps) and [UK regulation](https://www.gov.uk/guidance/regulating-medical-devices-in-the-uk), and [NHS England's applicability questions](https://digital.nhs.uk/services/clinical-safety/applicability-of-dcb-0129-and-dcb-0160/step-by-step-guidance). No specialist determination is recorded.
- **Working assessment:** this research exercise has no intended direct care or device function. Future applications require separate assessment of medical-device, IVD and accessory obligations by market, explicit and implied claims, actions and users. Assess DCB0129 for manufacture and DCB0160 for deployment independently, considering commissioning, public funding, care setting and use in real-time care. No exemption or compliance is claimed.
- **Reassess** before changing users, populations, claims, clinical inputs or outputs, decision support, deployment, integration or market. A care use would require a defined manufacturer and deploying organisation, an agreed risk management plan, clinical assessment of the hazards, a reviewed safety case, deployment controls and ongoing incident monitoring.
