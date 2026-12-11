# P00 — Foundation

**Design snapshot. Implementation not verified in this repository.**

## Goal and non-goals
Establish an offline, reproducible research environment before data or training. Do not optimize accuracy or run real clinical queries here.

## Work breakdown
- Define Python/SQLite CPU environment and separate pinned torch/CUDA/transformers/TRL/PEFT GPU lock; record exact compatibility and model revision.
- Establish packages from architecture; typed interfaces, lint, unit tests, deterministic RNG, config validation and structured errors.
- Define run manifest: run_id, git SHA, schema/data/template hashes, seeds, model/tokenizer revision, dependency versions, hardware, command, timestamps and status.
- Set CI: Markdown link check, CPU pytest, fixture reproducibility, secret scan; GPU smoke manual and separately reported.
- Define change procedure: ADR, scoped implementation branch, tests, review, evidence, merge without rewriting historical design branches.

## Deliverables
Proposed pyproject.toml, CPU/GPU requirements locks, configs, tests, CI and manifest schema. No executable code implied by this design.

## Acceptance
Fresh CPU install runs smoke tests; malformed config fails early; independent run directories preserve previous artifacts; two same-config generations match canonical data digest; secret/PHI scan clean. GPU environment requires one-step run and resume before any claims.

## Failure and rollback
Do not proceed when manifest missing, dependencies unresolved or test failures. Revert only affected commit; preserve previous run evidence. Next: P01 data model.
