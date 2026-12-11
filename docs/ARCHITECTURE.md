# Architecture & interfaces

| Layer | Proposed package | Input → Output |
|---|---|---|
| Data | medsql/data | GenerationConfig → SnapshotManifest |
| Dataset | medsql/dataset | Catalog + templates → TaskRecord |
| Execution | medsql/verifier | snapshot_id + SQL + budget → ExecutionResult |
| Retrieval | medsql/retrieval | question + catalog + ACL → ContextBundle |
| Model | medsql/training | prompts + model revision → AdapterArtifact |
| Evaluation | medsql/evals | frozen predictions + oracle → EvalReport |
| Agent | medsql/agent | Request → Answer or Refusal |

## Target tree (planned, not actual code)

```text
medsql/{data,dataset,verifier,retrieval,training,evals,agent}/
database/{ddl,contracts,fixtures}/
configs/{data,models,experiments}/
tests/{unit,integration,security,regression}/
scripts/
runs/ (gitignored)
docs/{phases,data,adr}/
```

### Shared contracts
SnapshotManifest: snapshot_id, schema_version, generator_revision, seed, per-file SHA256, row counts, audit status. TaskRecord: task_id, family_id, split, question, snapshot_ids, dialect, expected result shape, oracle SQL and digest (private to trainer/verifier), answerability. ExecutionResult: status, typed rows, ordered flag, elapsed_ms, truncated, safe error code. ContextBundle: authorized tables/columns, join edges, metrics, example IDs, token count, retrieval version. EvalReport: config hash, denominator, EX, test-suite accuracy, errors, uncertainty and latency.

Trust boundaries: catalog and example text are data, not instructions; untrusted model SQL crosses an isolated worker boundary. The online service never uses gold SQL. Training reads gold only through dataset/verifier. Do not conflate inference retry with semantic verification.

## Storage
Use immutable snapshot directories, versioned JSONL, local model weights and adapter checkpoints. Logs omit row-level sensitive values and raw prompts by default. Atomic writes and hash checks protect artifacts from partial runs.
