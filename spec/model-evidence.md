<!--
SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
SPDX-License-Identifier: CC-BY-4.0
-->

# Could a model help populate OCT independently?

**Keep the prohibition on AI-generated clinical content.** None of the models checked on 23 December 2026 has a public record demonstrating that restricted terminology was excluded throughout. This proposal for [Q-POP-6](queries.md#population-and-provenance-q-pop-) sets a stricter test for independent selection than simply checking who supplied the words. No model, experiment or exception has been approved. The [R12 hold](contributions.md#current-enforcement) remains in place.

## What counts as assistance?

| Use | Boundary for the pilot |
| --- | --- |
| Code, tests, documentation and authorised research | A human checks the inputs, rights and result. Inspect generated code for embedded examples, dictionaries, filters, prompts and calls to other services. Record assistance in the [publication review](publication.md). |
| Routing existing material for adoption | Use human-approved rules on permitted inputs. Reproduce the selection, order and exclusions from the exact release. Return verbatim fields with their origins. People decide meaning, eligibility and duplication. Check upstream use of models too. |
| Choosing what to write | Keep models and comparators out of the [commission](clean-room.md), including the service brief, priorities, grouping, omissions and examples. A suggested list of gaps can shape the namespace even if a clinician writes every word. |
| Writing, translating or reviewing | Do not use generated concepts, descriptions, rewrites or translations, even with a human signature. Do not substitute a model for a reviewer or adjudicator. Hold work of uncertain origin. |
| Evaluation | Clinicians prepare independent fictional tasks. Freeze both the tasks and the system before testing. Keep comparator results with the authorised team, including unsuccessful searches. Never use them to train, select or tune an authoring system. |

Research queues and recommendations in this repository are unsuitable as independent writing briefs. The [two routes to a concept](populating-the-initial-release.md#two-routes-to-a-concept) must remain distinguishable. If an excluded suggestion reaches a participant, [stop and investigate](clean-room.md#stop-and-investigate) before using any affected work.

## Follow the inputs

Ask what influenced the decision, including software that only ranks or filters. These are documentary examples. No weights, training corpora or restricted terminology releases are needed to check the cited statements.

- **An embedding used for search.** The [SapBERT card](https://huggingface.co/cambridgeltl/SapBERT-from-PubMedBERT-fulltext/raw/090663c3ae57bf35ffe4d0d468a2a88d03051a4d/README.md) identifies English UMLS 2020AA. [Liu et al., p. 4230](https://aclanthology.org/2021.naacl-main.334/) describe extracting all English entries from the full release before processing and sampling pairs. [NLM's release bulletin](https://www.nlm.nih.gov/pubs/techbull/mj20/mj20_umls_2020aa_release.html) lists English SNOMED CT. The [licence appendix for that edition, p. 45](https://www.nlm.nih.gov/research/umls/archive/pdfs/2020AA.pdf) identifies the March 2020 US edition. This rules out treating the input collection as independent of SNOMED CT. It does not identify which pairs reached a particular checkpoint.
- **A hosted service.** [Business data commitments](https://openai.com/business-data/) concern what happens to customer data. The [GPT-5.2 training summary](https://cdn.openai.com/pdf/gpt-5-2-eu-ai-act-public-summary-of-training-content.pdf) describes broad categories including web and synthetic material. It supplies no complete list of the documents used.
- **A publicly documented mixture.** The [Comma training data](https://huggingface.co/datasets/common-pile/comma_v0.1_training_dataset/raw/5afc546db324e7f39f297ba757c9a60547151e7c/README.md) include [full articles selected by licence metadata](https://arxiv.org/html/2506.05209v1). Check every embedded table, example, list and map separately. An article's licence alone cannot establish the origin of those inputs.
- **Training from scratch.** [Pleias 1.0, sections 2.1, 2.5 and 3.2](https://pleias.ai/training-content/pleias-1) reports an openly licensed and public-domain collection, also describing synthetic data from a fine-tuned Qwen model, OCR correction based on Llama and model-assisted rewriting. Starting with random weights leaves these upstream inputs to examine.
- **An open training pipeline.** The [Olmo 3 7B pretraining card](https://huggingface.co/datasets/allenai/dolma3_mix-6T-1025/raw/2ca900fbe14e86c5c83d064d9f0882f1c0b8c05b/README.md) reports science text removed after training. Its [long-context stage](https://huggingface.co/datasets/allenai/dolma3_longmino_mix-50B-1025/raw/8c0b3b265f95514c0f1b643c95da518e261a32a7/README.md) includes material generated with [Olmo 2 Instruct, section 3.6.2](https://arxiv.org/html/2512.13961v2). Check each stage against what was actually used.
- **Clinical fine-tuning.** [MeditronFO](https://arxiv.org/html/2605.16215v3) documents clinician input and answers generated by gpt-oss-120b. That teacher has its own [pretraining](https://arxiv.org/html/2508.10925v1) and [distillation history](https://arxiv.org/abs/2508.10925v1). Clinical supervision cannot fill gaps in that history.
- **A historical cut-off.** The [talkie authors](https://talkie-lm.com/) report imperfect filtering and possible routes for later information, including editorial insertions and misdated documents. Establish dates for the actual pages and account for transcription and subsequent training.

Distinguish a documented input, an indirect dependency and a gap in the record. For example, the SapBERT sources identify a specific collection. The Pleias summary establishes reliance on other models. A broad category such as web text leaves the underlying documents uncertain. None of these observations establishes unlawful conduct or a link from any particular restricted entry to an output. Permission to train, evidence of independent creation, permission to distribute and clinical suitability each need their own decision.

Local hosting controls where a model runs. A restricted search index controls what can be retrieved. Both leave prior learning in place. [Memorisation](https://iclr.cc/virtual/2023/oral/12637) varies with the material and context. [Individual](https://arxiv.org/abs/2402.07841) and [aggregate](https://aclanthology.org/2025.findings-naacl.234/) tests of training membership answer different questions. A negative test cannot establish absence. A shared short expression alone cannot establish copying. Do not use protected lists as prompts, exclusion filters or tests of a proposed author's independence.

## Evidence needed to reopen the question

1. Define a single proposed use and a claim that can be challenged. Name the exact build, people, versions, territories and excluded sources, including editions, derivatives, maps and intermediaries. Specify who may see each input and what reaches each decision-maker.
2. Require an independently reviewable inventory of the actual run. Include each source and field, selection method, permissions, transformations, training order, tokeniser, weights, teachers, learned filters, evaluation feedback, retrieval, prompts and runtime tools. Follow each dependency back to its inputs. Record exclusions and changes. An unknown predecessor stops the claim.
3. Check the evidence against original records under independent custody. Record access and incidents. Obtain advice on rights in each input, the process, outputs, database and onward use. Review confidentiality, clinical risks and the ability to withdraw affected material.
4. A change would require an explicit project lead and OHTF decision, revised contribution terms and provenance, accountable clinical review and a new safety assessment. A model-assisted contribution would need its own disclosed origin. Never mark it as independent human work. Reassess on any relevant change.

If an authorised supplier can show permission to use a restricted vocabulary but cannot show independence from it, record the dependency. Assess any proposed licensing route separately. If the supplier can show only terms for the final weights, an opt-out for customer data or a low similarity score, keep the origin unresolved. Neither case qualifies for independent writing.

### A possible non-clinical rehearsal

First test whether an independent team could reproduce a small run from its records. Use an invented finite task and compare with simple rules. Register the design, stopping criteria, hold-out and evaluation cost in advance. Keep all OCT material, model suggestions, patient data and external services out of the experiment. Two reviewers must account for every input and decision.

Use fixed byte encoding or a fresh tokeniser, random initialisation and empty optimiser state. Exclude inherited learned components. Run offline with approved read-only inputs and logged access. Reconcile every example and ordered batch. Require an independent rebuild to reproduce the corpus, token stream, checkpoint and output digests. Isolate any discrepancy, unexpected access or missing record. Stop if the rules perform as well at equal or lower review cost.

Success could support a limited finding that this run used the declared inputs and reviewers identified no excluded derivation within the audited boundary. Clinical data would require a fresh assessment. This rehearsal cannot authorise clinical work or establish what a person remembered.
