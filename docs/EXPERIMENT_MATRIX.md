# Experiment matrix

All rows planned; no result values filled until actual runs.

| ID | Model | Context | Reward / method | Question |
|---|---|---|---|---|
| B0 | Base | complete schema | none | original capacity |
| B1 | Base | RAG | none | retrieval |
| B2 | Base | RAG + few-shot | none | examples |
| S0 | SFT | matched B1 | supervised | SFT improvement |
| S1 | SFT | matched B2 | supervised | SFT with examples |
| G0 | SFT init | matched B1 | GRPO exact-only | pure execution feedback |
| G1 | SFT init | matched B1 | GRPO shaped | shaping |
| G2 | SFT init | matched B1 | Dr.GRPO | normalization |
| G3 | SFT init | matched B1 | full DAPO or named variant | dynamic sampling etc. |
| G4 | SFT init | matched B1 | REINFORCE++ | optimizer family |
| A0 | frozen winner | matched B1 | none | zero-example |
| A1 | frozen winner | matched B2 | none | few-shot |
| A2 | frozen winner | matched B2 + bounded repair | none | agent retry |

## Ablation order
First test retrieval top-k and examples, then SFT, then exact vs shaped GRPO; only after stable training compare loss variants. Group G=4/8/16, beta=0/.01/.04, seeds 2026/2027/2028; vary one factor at a time. DAPO components isolated with explicit config. Avoid exhaustive Cartesian search.

## Reporting schema
run_id, git_sha, model_revision, adapter_hash, dataset_hash, snapshot_hashes, retrieval_hash, algorithm, seed, decoding, budget, number_answerable, EX, test_suite_accuracy, abstention_precision/recall, safety_failures, p95_latency_ms, generated_tokens, sql_calls, GPU_hours, CI, error breakdown. Record both percent and numerator/denominator. Report percentage point changes rather than ambiguous relative percentages.

## Evidence policy
Prior article's 78/40 → 95/87 figures are external anecdotal reference, not this repository's measured outcome. Prior CPU toy selection probability and oracle integrity cannot be labeled LLM EX. Publish no fabricated curves, checkpoints or CI statuses.
