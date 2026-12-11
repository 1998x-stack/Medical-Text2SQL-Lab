# P05 — Supervised fine-tuning with QLoRA

## Goal
Learn domain naming, SQL structure, Chinese questions and output grammar. Establish SFT as a required control for RL. Start small, scale only after verification.

## Pipeline
Frozen train split + retrieval context → prompt/completion JSONL → tokenizer/chat template → completion mask → 4-bit frozen base + trainable LoRA → checkpoint → validation EX → held-out evaluation. Train/validation/test all use same inference-visible information, not oracle schema unless a separate diagnostic run.

## Proposed initial recipe
| Parameter | Start value |
|---|---|
| model | Qwen2.5-Coder-1.5B-Instruct smoke; 7B scale; 32B target |
| quantization | NF4, double quantization if supported, bf16 compute |
| LoRA | rank 16, alpha 32, dropout 0.05 |
| targets | attention q/k/v/o, MLP gate/up/down after architecture check |
| optimizer | AdamW variant supported by pinned stack |
| LR | 2e-4 initial candidate, cosine, warmup 3% |
| length | 4096 initial; verify actual distribution and reserve completion |
| epochs | 1–3, choose on validation |
| loss | completion-only cross entropy; padding/ prompt masked |
| precision | bf16 if supported; verify hardware |
| batch | per-device 1 smoke; gradient accumulation to declared global tokens |

Hyperparameters are hypotheses. Pin transformers/TRL/PEFT/bitsandbytes/accelerate/torch versions and model/tokenizer commit. Test target module names and quantized training support. DDP replicates model; it does not automatically shard weights. 8 H100 is a target environment, not a validated capacity or throughput claim.

## Implementation work
medsql/training/{dataset,collator,sft,checkpoint,config}.py. Verify token masks by decoding a sample; reject overlong or missing completion; seed and log all runs; save adapter + tokenizer/config + base revision; record trainable parameter count, peak VRAM, tokens/s, loss and validation EX. Check checkpoint reload yields same greedy prediction; resume optimizer/scheduler state for exact continuation.

## Evaluation
Compare B0/B1/B2 and SFT under matched context, decoding and test suite. Freeze validation-selected model. Report by difficulty, domain and failure class. Data target exceeds smoke 105 train samples; increase independent families and expert audit, not just copies.

## Gates
One actual forward/backward/update on GPU, finite loss/gradients, nonzero adapter update and frozen base, save/load/resume smoke, all split audits clean, held-out predictions and real execution metrics. No CPU toy or training-loss improvement substitutes for SFT accuracy.

See [training runbook](../training/RUNBOOK.md). Next P06.
