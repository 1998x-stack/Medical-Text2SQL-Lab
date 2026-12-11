# P07 — Controlled experiments

## Research question
Quantify contributions from retrieval, SFT, RLVR, reward shaping and algorithm variants. Do not attribute a combined model+RAG improvement entirely to RL.

## Algorithm variants
- GRPO: group-relative advantage with stated std normalization, clipped objective and explicit KL/length convention.
- Dr.GRPO: remove group std normalization and response-length normalization bias using documented fixed denominator; match effective gradient scale and retune LR only on validation.
- DAPO: implement or verify Clip-Higher (asymmetric clipping), Dynamic Sampling (filter no-information groups with bounded resampling), token-level policy gradient loss and overlong reward shaping. A framework loss_type named dapo alone is not full DAPO. A KL-regularized variant must be named as such.
- REINFORCE++: use paper/implementation-specific returns and global advantage normalization, clipping/stabilization; do not conflate with group-relative baselines. Pin implementation revision and test objective numerically.

## Experimental discipline
See [matrix](../EXPERIMENT_MATRIX.md). Freeze dataset, context, policy checkpoint, decoding and verifier version. Match rollout token/SQL call budgets or explicitly report both matched-token and matched-step comparisons. Report filtered and rejected samples, training wall-clock and GPU-hours. Choose hyperparameters on validation only, at least 3 seeds for main comparisons where budget permits; bootstrap by template family for correlated tasks. Final test is evaluated once per frozen candidate, never used to tune.

## Evaluation
Primary metric strict execution accuracy over all answerable tasks (failed execution counts as incorrect; infrastructure failure is separately reported and resolved before publishing). Multi-world test-suite accuracy is stronger semantic diagnostic. Report answerability, schema recall, exact/partial results, latency and safety. For model comparison use paired per-task predictions and confidence intervals. Classify route miss, missing column, invalid syntax, join grain, temporal, aggregation, wrong literal, unsupported question, policy and timeout.

## Gates
Run manifests, configs, checkpoints and raw prediction artifacts available; no leakage; comparisons under declared equal budgets; uncertainty and failure categories reported. Do not promote variant based on training reward or KL alone. No actual comparative results are asserted by this design.

## Primary research references
- DeepSeekMath — https://arxiv.org/abs/2402.03300
- Dr.GRPO — https://arxiv.org/abs/2503.20783
- DAPO — https://dapo-sia.github.io/
- REINFORCE++ — https://arxiv.org/abs/2501.03262
- Distilled test suites — https://aclanthology.org/2020.emnlp-main.29/
- Spider 2.0 — https://arxiv.org/abs/2411.07763

These are research starting points; pin exact source versions during implementation. Next P08.
