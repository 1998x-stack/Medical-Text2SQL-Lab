# Observability and failure runbook

## Metric families
| Family | Required signals |
|---|---|
| Reward | exact, partial, schema, ngram, format, total, valid groups, proxy-only variance |
| Policy | reference KL (units/estimator), entropy, clip fraction, grad norm, length, LR |
| Rollout | tokens, samples, duplicate SQL rate, truncation, mixed-exact groups |
| Execution | parse/schema/policy/query-budget/infra/oracle error rates; p50/p95/p99 latency |
| Resources | GPU-hours, peak VRAM, GPU utilization, CPU, queue depth, SQL calls |
| Validation | EX, multi-world accuracy, failure class, sample denominators |

## Failure scenarios
- Missing database: preflight reference execution fails; block run; do not turn error into reward zero.
- Query exceeds budget: worker progress interrupt, then hard process kill/reap; healthy worker replacement. A Future timeout does not stop SQL.
- Distributed NCCL timeout: correlate rank timestamps, rollout IDs, verifier requests and collectives; one CPU rank blocked in reward can stall others. Do not infer root cause from NCCL line alone.
- KL spike: compare same estimator and normalization, inspect validation EX, entropy, length, clip rate and gradients. 38x increase alone does not prove collapse; beta is penalty, not hard cap.
- Proxy reward rising but EX flat: verify oracle availability, examine rankings and proxy-only gradients; run exact-only control.
- All zero/one groups: measure empirical zero variance, stratify task difficulty and consider dynamic sampling; report rejected groups and sampling cost.

## Stop and resume
Hard stop for invalid oracle, repeated infra faults, nonfinite gradients or unauthorized execution. Thresholds set in resolved config. Validation regression triggers review, not automatic claims of algorithm superiority. Save last healthy checkpoint with optimizer, scheduler, RNG and sampler state. Record abort reason and replay exact inputs in isolated environment.
