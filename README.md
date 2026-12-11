# Medical Text2SQL Lab

面向中文医疗数据分析的 Text-to-SQL、Retrieval-Augmented Generation (RAG) 与 Reinforcement Learning with Verifiable Rewards (RLVR) 研究工程。

> 本仓库当前发布的是分阶段设计文档，不是已部署的医疗产品。默认使用完全虚构的合成数据；不提供临床建议，不连接真实医院数据库。

## Research questions

1. 企业缩写 Schema、业务语义、复杂 JOIN 如何可靠 grounding？
2. 如何从历史 SQL 生成可验证任务，避免模板泄漏及偶然执行等价？
3. 在相同预算下，SFT、GRPO、奖励塑形和 RAG 分别贡献多少？

## Architecture

```mermaid
flowchart LR
 A[Synthetic DB] --> B[Dataset Factory]
 B --> C[SQL Verifier]
 C --> D[Base and SFT]
 D --> E[GRPO RLVR]
 E --> F[Evaluation]
 F --> G[Agent]
 A --> H[Schema and Semantic RAG]
 H --> D
 H --> G
```

## Getting started

从 [工程契约](docs/phases/P00_FOUNDATION.md) 和 [路线图](docs/ROADMAP.md) 开始。开发规范见 [AGENTS.md](AGENTS.md)。每个阶段独立分支保存累积设计快照，最终 main 指向最新设计。代码与运行证据将在相应实施任务中提交；此文档版本不提供可运行训练命令的保证。

## Status

P00–P08 是研发路线，不是九个已经运行的系统版本。前序本地复现曾实现合成数据库、词法检索、执行器和有限动作 CPU 实验；这些结果尚未作为可核验代码和工件导入本仓库。真实 GPU SFT/GRPO 和生产 Agent 未验证。
