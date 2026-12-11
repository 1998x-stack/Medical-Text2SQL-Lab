# Training runbook (implementation plan)

## Preflight checklist
- Pin code and dependency revisions; resolve local model weights and verify hashes; network egress disabled after approved provisioning.
- Generate/audit data; freeze split and oracle worlds; build train-only index.
- Run verifier known-answer, fault injection, and time-budget tests.
- Confirm GPU device count, memory, bf16, CUDA/NCCL, distributed launcher and checkpoint directory; no secrets in logs.
- Record exact resolved config; validate global batch, sequence length, generation group size, and rank topology.

## Planned commands (not executable in this documentation-only repository)
```bash
python -m medsql.data.generate --config configs/data/smoke.yaml
python -m medsql.dataset.build --config configs/data/smoke.yaml
python -m medsql.evals.baseline --config configs/experiments/base.yaml
accelerate launch -m medsql.training.sft --config configs/models/sft-smoke.yaml
accelerate launch -m medsql.training.grpo --config configs/models/grpo-smoke.yaml
python -m medsql.evals.run --config configs/experiments/frozen-test.yaml
```

## Scale strategy
1. 1.5B, one GPU, one update, save/load/resume.
2. 1.5B full smoke; 7B development with larger dataset.
3. Profile 32B 4-bit LoRA with actual prompt and generation lengths; choose DDP or supported sharding, verify quantized optimizer compatibility. Account for activation memory, logits, KV cache, reference policy and rollout engine.
4. Multi-rank smoke with intentional verifier timeout and service outage; ensure coordinated failure and no collective hangs.
5. Full runs only after all gates pass; compare equal resource budgets, log GPU-hours and SQL execution counts.

## Artifact layout
runs/<run_id>/{manifest.json,resolved_config.yaml,metrics.jsonl,predictions.jsonl,checkpoints/,eval_report.json,errors.jsonl}. Separate validation selection from final test. Never report an incomplete or aborted run as a completed experiment.
