# AGENTS.md

## Mission
Build a reproducible, auditable synthetic healthcare Text2SQL/RLVR lab. Use Chinese for explanatory docs, English for identifiers and API contracts.

## Read before editing
Read README.md, docs/ROADMAP.md, docs/ARCHITECTURE.md, and the relevant phase spec. Earlier phase snapshots intentionally do not contain later docs. Keep public contracts backward compatible or version them.

## Invariants
- Synthetic-only by default. Never commit PHI, production credentials, actual patient IDs, proprietary schemas, checkpoints or uncontrolled query logs. Offline model/embedding inference and telemetry disabled by default.
- One canonical schema registry; derive DDL, catalog, relationship graph and documentation. SQLite cross-file references require explicit audits.
- Freeze split groups before creating paraphrases or retrieval indexes. Training and few-shot retrieval cannot read held-out gold SQL/results.
- SQL is untrusted input: read-only fixed aliases, deny-by-default authorizer, allowlisted functions, bounded output, soft interrupt and process hard timeout; never attach arbitrary paths.
- Infrastructure errors are not model failures. Never silently return reward=0 for missing snapshots, crashed workers or invalid oracles.
- Exact result comparison is snapshot-conditioned, not proof of semantic equivalence. Test multiple worlds and known mutants.
- No fake metrics: label planned, implemented_unverified, verified; design-published is separate from implementation status. Toy policy, oracle integrity and LLM accuracy are distinct.

## Development
Use phase/NN-name branches as historical design baselines; create implementation branches from the relevant current baseline rather than rewriting published phase snapshots. Record ADRs for changed contracts. Small reviewable commits; no force pushes. main must retain all earlier phase documents.

## Test and release gate
For code changes run unit/integration tests, deterministic generation audit, split isolation, verifier known-answer and fault-injection suites. GPU changes additionally require pinned versions, actual one-step and checkpoint resume tests. Report exact commands, exit codes, artifact hashes and limitations. Do not claim CI ran unless observed. A design-only merge must not mark implementation verified.

## Artifacts
Every run has run_id, commit, seed, dataset/snapshot digest, model revision, configuration, software/hardware and metrics. Generated artifacts live outside Git unless small synthetic fixtures explicitly reviewed. Do not overwrite past runs. Record failure and rollback paths.
