# Medical Text2SQL Lab

> Reproducible healthcare Text-to-SQL · Schema RAG · SFT/QLoRA · RLVR/GRPO · Agent engineering

面向企业医疗数据分析的中文 Text2SQL 研究工程。目标不是简单生成 SQL，而是把规则化合成数据、可验证训练任务、可靠执行反馈、领域模型训练与受控 Agent 连接成完整研发闭环。

**Release scope:** P00–P08 设计文档齐全，P00–P07 Python 工程、合成数据库、数据工厂、执行奖励、Schema RAG、SFT/QLoRA 与 GRPO 训练框架已加入；实际 CI 状态见 Actions。全部数据必须虚构；不连接真实医院数据库，不提供临床建议。P08 实施、真实预训练模型 GPU 训练及生产部署仍待完成。

## Architecture

```mermaid
flowchart TD
 A[8 Synthetic Databases] --> B[Dataset Factory]
 A --> C[Schema and Semantic Catalog]
 B --> D[Oracle and SQL Verifier]
 C --> E[Schema RAG]
 E --> F[Base Baseline]
 B --> G[SFT / QLoRA]
 E --> G
 G --> H[GRPO / RLVR]
 D --> H
 F --> I[Controlled Evaluation]
 H --> I
 E --> J[Online Agent]
 I --> J
 J --> D
```

## Phase branches

Each phase is a cumulative documentation snapshot, not a claim of implementation completion. main contains the latest complete design.

| Phase | Specification | Historical branch |
|---|---|---|
| P00 Foundation | [工程契约](docs/phases/P00_FOUNDATION.md) | [phase/00-foundation](https://github.com/1998x-stack/Medical-Text2SQL-Lab/tree/phase/00-foundation) |
| P01 Database | [数据库环境](docs/phases/P01_DATABASE.md) | [phase/01-database](https://github.com/1998x-stack/Medical-Text2SQL-Lab/tree/phase/01-database) |
| P02 Dataset | [自动标注与评测](docs/phases/P02_DATASET.md) | [phase/02-dataset](https://github.com/1998x-stack/Medical-Text2SQL-Lab/tree/phase/02-dataset) |
| P03 Verifier | [安全执行与奖励](docs/phases/P03_VERIFIER.md) | [phase/03-verifier](https://github.com/1998x-stack/Medical-Text2SQL-Lab/tree/phase/03-verifier) |
| P04 RAG | [检索与基线](docs/phases/P04_RAG-BASELINE.md) | [phase/04-rag-baseline](https://github.com/1998x-stack/Medical-Text2SQL-Lab/tree/phase/04-rag-baseline) |
| P05 SFT | [QLoRA 训练](docs/phases/P05_SFT.md) | [phase/05-sft](https://github.com/1998x-stack/Medical-Text2SQL-Lab/tree/phase/05-sft) |
| P06 GRPO | [强化学习](docs/phases/P06_GRPO.md) | [phase/06-grpo](https://github.com/1998x-stack/Medical-Text2SQL-Lab/tree/phase/06-grpo) |
| P07 Experiments | [对照与消融](docs/phases/P07_EXPERIMENTS.md) | [phase/07-experiments](https://github.com/1998x-stack/Medical-Text2SQL-Lab/tree/phase/07-experiments) |
| P08 Agent | [推理工作流](docs/phases/P08_AGENT.md) | [phase/08-agent](https://github.com/1998x-stack/Medical-Text2SQL-Lab/tree/phase/08-agent) |

## Data environment

8 SQLite domains / 35 tables / 152 fields: reg (master), op (outpatient), ip (inpatient), rx (pharmacy), lab (laboratory), fin (billing), fu (follow-up), dicts (business dictionary). Shared synthetic PID, audited cross-database references and controlled temporal/cardinality edge cases.

- [All table and field definitions](docs/data/TABLE_DESIGN.md)
- [Relationships and join semantics](docs/data/RELATIONSHIPS.md)
- [Synthetic generation and counterfactual fixtures](docs/data/GENERATION_DESIGN.md)
- [31 implemented task families](docs/data/QUESTION_CATALOG.md)
- [Split isolation and oracle](docs/data/SPLIT_AND_ORACLE.md)

## Training and evaluation

- [Reward specification](docs/training/REWARD_SPEC.md)
- [Prompt and completion contract](docs/training/PROMPT_CONTRACT.md)
- [GPU training runbook](docs/training/RUNBOOK.md)
- [Metrics and failure runbook](docs/training/OBSERVABILITY.md)
- [Experiment matrix](docs/EXPERIMENT_MATRIX.md)
- [Deployment and safety gates](docs/agent/DEPLOYMENT.md)

## Repository organization

```text
README.md
AGENTS.md
docs/
  ARCHITECTURE.md
  ROADMAP.md
  EXPERIMENT_MATRIX.md
  phases/     # nine cumulative phase specifications
  data/       # schema, join contracts, generation, task catalog, split
  training/   # reward, prompt, GPU runbook, observability
  agent/      # deployment
```

Current implementation: `medsql/config.py`, `medsql/provenance.py`, `medsql/data/`, `database/ddl/`, `configs/data/`, `tests/`. See [P00](docs/implementation/P00.md) and [P01](docs/implementation/P01.md). See [P02](docs/implementation/P02.md) and [P03](docs/implementation/P03.md) for implemented dataset, DeepSeek Flash optional augmentation and verifier. See [P04](docs/implementation/P04.md) for retrieval, providers and blind evaluation. Real model inference remains unverified.

## Getting started

```bash
git clone https://github.com/1998x-stack/Medical-Text2SQL-Lab.git
cd Medical-Text2SQL-Lab
git switch phase/01-database
# inspect the historical schema design, then return to the full design
git switch main
```

Read [ROADMAP](docs/ROADMAP.md), [ARCHITECTURE](docs/ARCHITECTURE.md) and [AGENTS.md](AGENTS.md). Use phase gates before implementing each subsystem. P05 SFT and P06 GRPO commands are implemented; see implementation docs for actual supported paths and gates. Current data pipeline can be run using Python 3.10+ with no runtime dependencies:

```bash
python -m unittest discover -s tests -v
python -m medsql.data.generate --config configs/data/smoke.json --output runs/smoke
python -m medsql.data.audit --db runs/smoke
```

## Dataset and verifier

Run `python -m medsql.dataset.bootstrap --output runs/smoke-all --patients 200` to generate four distinct-seed snapshots, build tasks and execute all reward preflight checks in one command. Alternatively follow [P02](docs/implementation/P02.md) to build split-isolated tasks and [P03](docs/implementation/P03.md) for reward preflight. The default is offline. Optional `.env.example` has separate switches for training-question proposals and synthetic benchmark inference. Baseline may send public synthetic validation/test questions and curated schema only with explicit opt-in; never held-out gold/results or real data. No live API or GPU run is claimed.

## Schema RAG and baseline

See [P04 implementation](docs/implementation/P04.md) for B0–B3 retrieval diagnostics, optional DeepSeek Flash and local Qwen-compatible provider, separate prediction/evaluation commands and evidence boundaries. CI fixture is not LLM accuracy.

## SFT / QLoRA

See [P05 implementation](docs/implementation/P05.md): train-only export, exact chat-template completion masking, single-device LoRA/NF4, optimizer/scheduler/RNG checkpoints, local adapter inference and paired Base/SFT evaluation. CPU tiny-model integration is not pretrained model accuracy or GPU verification. See [ADR 005](docs/adr/005-sft-engine.md).

## GRPO / RLVR

See [P06 implementation](docs/implementation/P06.md) for autoregressive rollout, execution reward, group advantage, clipped loss, frozen SFT reference, checkpoint resume and paired SFT/GRPO evaluation. CPU controlled-vocabulary fixture verifies training mechanics only. Real GPU and pretrained model accuracy remain unverified. [ADR 006](docs/adr/006-grpo-engine.md).

## Controlled algorithm experiments

See [P07 implementation](docs/implementation/P07.md) and [ADR 007](docs/adr/007-algorithm-experiments.md): GRPO, Dr.GRPO, bounded DAPO and REINFORCE++ single-device adaptations; experiment plans, actual cost accounting and paired evaluation. CPU fixture is not comparative LLM performance.

## Evidence and limitations

The previous local V2 prototype is separate from this repository; it included synthetic DB, oracle generation, basic retrieval, bounded execution and a CPU finite-action policy demonstration. The repository implementation is a new registry-based version, not a byte-identical import of that prototype. Generated snapshots are excluded from Git. The implemented 31-family/155-answerable-task scale plus 3 abstention tasks is only a smoke benchmark; no measured LLM accuracy, comparative RL results, GPU throughput, or production security certification is claimed. CI evidence is available in Actions; the full smoke workflow publishes a small synthetic summary and preflight reports.

All future experiment reports must identify immutable data and model revisions, raw predictions, evaluation protocol, actual commands and resource cost. Never confuse oracle integrity with model accuracy.

## Contributions

Follow AGENTS.md and phase-specific gates. Preserve historical branches, avoid force pushes, use reviewable changes and record evidence for implementation status separately from design completeness.
