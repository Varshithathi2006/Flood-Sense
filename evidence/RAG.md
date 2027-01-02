# Local passage audit

The live API indexes only [nine reviewed paraphrases](../knowledge_base/reviewed.json). Stable passage IDs correspond to individual clauses. The source field, section, retrieval terms and displayed passage are separate. MH suffixes refer to the reading snapshot line numbers, not official clause numbers. See [Maharashtra SDMA, Flood, Don'ts](https://sdma.maharashtra.gov.in/en/dos-and-donts/) for walking, swimming, driving, food, power reconnection and appliances, and [NIDM India, Floods](https://www.nidm.mha.gov.in/PDF/IEC/DOS_E_24.pdf#page=5) for warnings, shelters and emergency kits. Public safety summaries only. No permission to redistribute whole manuals assumed. No verified agency deployment SOPs. The four original text summaries and Chroma database remain for legacy research only. The file labelled FEMA contains Indian material. Its thresholds and the legacy generated citations are unverified.

One passage per source bullet prevents mixing sections. Rank by summed inverse document frequency of distinct matching terms, with no zero-match results. Query term coverage is not confidence. Display only an exact indexed paraphrase with matching retrieved ID and URL. Visual features control the query, never the wording of advice.

| Set | Recall@1 | Recall@3 | Exact clause support |
|---|---:|---:|---:|
| [Development queries and gold IDs](../field/eval_guidance.py), [outputs](guidance.json) | 0.8333 | 1.0000 | 15/15 |
| [Locked questions and gold IDs](heldout.json), [outputs](heldout-results.json) | 0.6250 | 0.7917 | 15/15 |

Macro recall@k averages the fraction of each nonempty gold ID set present in the first k results. Ranks with missing hits contribute zero. Nine development queries were visible during development. Retrieval and corpus frozen at 4eb720c. A separate set of 12 answerable questions and two negative controls was written by the same assistant after freeze, committed at 4b6721c before scoring, with no test tuning. Same source corpus, different question strings. Both negative controls abstained. Only 12 of 15 returned test actions matched a gold passage. Exact text, ID and URL support is enforced by construction and checked against the same corpus. It cannot establish relevance, source paraphrase accuracy, open-ended answer faithfulness, safety or operational validity. No independent human review. Free-text evaluation probes the retrieval and action functions, not visual inference.

Run `python -m field.eval_guidance` and `python -m field.heldout`.
