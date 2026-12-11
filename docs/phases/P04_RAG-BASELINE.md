# P04 — Schema RAG and baseline

## Objective
Ground questions in current authorized metadata; establish a strong no-training model baseline before changing weights.

## Index objects
Database descriptions and Chinese abbreviations; tables/columns/type/grain; approved join edges; metric definitions; code/value dictionaries; training-only query examples. Index records include ID, ACL, schema version, source provenance and update timestamp.

## Retrieval pipeline
1. Normalize Chinese question, resolve dates against fixed as-of time and identify business intent/terms. Do not resolve ambiguous clinical meaning by guessing.
2. Route to top business domains using keywords and local embedding similarity. Multi-domain tasks may require more than two DBs; preserve bridge domains.
3. Retrieve tables/columns with lexical BM25 and dense search; combine ranks (RRF), optional local reranker. Expand minimal join path in approved graph; include keys even if low similarity. Enforce ACL before and after expansion.
4. Retrieve train-only examples by NL and logical pattern; filter duplicates, strip literal patient identifiers, ensure compatible schema. No held-out oracle access.
5. Build token-budgeted prompt with dialect, relevant schema, metric rules, joins and optional examples. Stable order and explicit separation of instructions from retrieved data.
6. Generate one SQL or structured abstention; validate on P03. Record retrieved IDs, token counts, SQL, status and latency.

## Code boundaries
medsql/retrieval/{catalog,index,router,hybrid,join_graph,examples,prompt}.py; medsql/models/local.py; medsql/evals/baseline.py. Embeddings and model run offline. Start lexical before adding dense search; cache by index/version.

## Baselines
| ID | Context |
|---|---|
| B0 | complete authorized schema within fixed budget, no examples |
| B1 | retrieved schema + join/metric context, no examples |
| B2 | B1 + train-only few-shot |
| B3 | oracle schema upper-bound diagnostic only (not deployment score) |

Use same model revision, task split, decoding, execution budget and retry policy. Report overflow cases, routing recall, required table/column recall, join-edge recall, example provenance, EX, test-suite accuracy, unanswerable precision/recall and latency.

## Acceptance
All contexts authorized; no test SQL/index leakage; join bridge coverage tested; token limit enforced; B0–B2 predictions and metrics recorded before SFT comparison. Improve retrieval recall before blaming generator. No assertion of model accuracy until actual local inference. See [prompt contract](../training/PROMPT_CONTRACT.md).
