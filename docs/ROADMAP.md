# Roadmap | P00–P08

每个阶段是累积设计快照，后续继承前序文档。main 发布最新设计而非声称全部实现。分支不强制回写历史。

| Phase | Branch | Deliverable | Implementation gate |
|---|---|---|---|
| P00 | phase/00-foundation | contracts, reproducibility | CPU environment and tests |
| P01 | phase/01-database | 8 DB, 35 tables | deterministic data audit |
| P02 | phase/02-dataset | question factory and splits | oracle/mutant validation |
| P03 | phase/03-verifier | execution and rewards | fail-closed, bounded resources |
| P04 | phase/04-rag-baseline | retrieval and baseline | recall and EX baseline |
| P05 | phase/05-sft | QLoRA SFT | actual GPU smoke and held-out eval |
| P06 | phase/06-grpo | rollout and policy optimization | valid reward and checkpoint |
| P07 | phase/07-experiments | controlled ablations | reproducible runs |
| P08 | phase/08-agent | online workflow | safety, latency, task success |

依赖 P00→P01→P02→P03→P04→P05→P06→P07→P08；P02 oracle 执行器可先用离线可信 SQL，P03 再引入不可信候选隔离。P08 可以在 P04 基础上开发，但发布必须满足安全评测。任何 gate 未通过不得将实现标为 verified。
