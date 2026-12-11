# P02 — Dataset factory and oracle

## Goal
Construct question → SQL → typed result tasks from verified SQL templates, reflecting the absence of analyst NL labels. Avoid pretending that execution alone defines correctness.

## Data flow
Template registry → family grouping → split assignment → valid parameter sampling → NL realization → trusted oracle execution on immutable snapshots → semantic audit → JSONL. Reserve dev/test before paraphrasing. Gold SQL and result are never available in inference context.

## Task contract
```json
{"id":"DM02-04","family_id":"first_dx_rx_window","template_id":"DM02","split":"train","question":"统计2025年上海首次门诊记录非妊娠糖尿病诊断后30天内开具二甲双胍处方的去重患者数","dialect":"sqlite","snapshot_ids":["world-a"],"expected_shape":"scalar_int","answerability":"answerable","gold_sql":"<trusted SQL>","gold_results":{"world-a":{"rows":[[2]],"illustrative":true}}}
```
The numeric value is illustrative here; regenerate actual oracles. Record typed results, ordering, null/duplicate semantics, oracle revision and digests. Failed gold execution quarantines task; never substitute empty rows.

## Work
- Implement parameterized templates with named parameters, allowed domains, semantic definition, complexity labels, required schema and join edges.
- Produce deterministic Chinese questions and optional local SQL-to-question paraphrases; verify that every filter, grain, temporal condition and exclusion is expressed. Human spot audit plus adversarial review; paraphrases stay with original family.
- Split by normalized AST family, not date or disease values. Audit near duplicates and isolate retrieval index; separate IID, held-out template, held-out schema and time-shift sets.
- Create hidden counterfactual worlds and oracle mutants for dedup, dates, join, aggregation, empty results. Add unanswerable tasks with explicit reasons.
- Precompute gold results on all declared worlds using trusted runner. Freeze test set and report hash.

## Acceptance
No family intersection; all accepted gold tasks execute on all required worlds; mutation test catches each designated wrong semantic variant; question/gold agreement audit recorded. Report empty-result rate, difficulty and domain distribution, duplicate rate, and failures. Initial 31 families × 5 variants is a smoke target, not adequate for 32B fine-tuning.
See [question catalog](../data/QUESTION_CATALOG.md) and [evaluation protocol](../data/SPLIT_AND_ORACLE.md).
