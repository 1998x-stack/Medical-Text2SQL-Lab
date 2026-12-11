# P03 — Execution verifier and reward service

## Objective
Treat model SQL as untrusted code. Deliver bounded, auditable execution and trustworthy rewards independent of GPU ranks. Execution success is necessary but not sufficient for semantic correctness.

## Interfaces and package plan
| Module | Interface |
|---|---|
| parser.py | parse(sql, dialect) → AST / syntax error |
| policy.py | authorize(AST, catalog, ACL) → decision |
| worker.py | execute(snapshot, SQL, budget) → ExecutionResult |
| supervisor.py | submit / deadline / terminate / replace worker |
| comparator.py | compare(actual, oracle, shape) → exact, partial |
| reward.py | score(task, completion) → RewardBreakdown |
| service.py | bounded queue, deduplication, backpressure, health |

Input is a fixed snapshot ID, authorized context and one SQL statement. Output is typed rows, status, duration, truncation, resource use and safe error class; never leak arbitrary filesystem paths or secrets.

## Execution pipeline
1. Strict output extraction: one SQL statement, no trailing extra text; structured output may be validated separately.
2. SQL AST allowlist SELECT/CTE and authorized relations/functions; reject writes, PRAGMA, ATTACH/DETACH, extension loading, unauthorized columns and unknown dialect. Parser is defense in depth, not final security boundary.
3. Resolve snapshot ID from trusted manifest, verify hashes, attach fixed aliases read-only. Set query-only and SQLite authorizer; disable extension loading. Worker has no network and only allowed files.
4. Set progress handler with monotonic deadline; supervisor independently enforces wall-clock timeout and kills/reaps process tree. Limit CPU, memory, rows, bytes, recursion and concurrent workers. A thread Future timeout alone does not cancel running SQL.
5. Compare untruncated typed results against oracle for every declared world. Cache by snapshot digest + SQL + policy version + budget + result spec; avoid nondeterministic queries. Never score truncated results as exact.
6. Return per-component rewards and environment status; batch barrier coordinates failure across ranks. Keep GPU process out of SQLite runtime.

## Error policy
| Status | Meaning | Training action |
|---|---|---|
| OK | valid, fully executed | compare results |
| PARSE/SCHEMA/POLICY | candidate fault | bounded penalty |
| QUERY_BUDGET | candidate exceeds verified budget | penalty after confirming environment health |
| INFRA_ERROR | missing snapshot / worker crash / unavailable service | retry, then quarantine whole group or stop |
| ORACLE_ERROR | trusted reference invalid | quarantine sample and halt threshold |
| TRUNCATED | result cannot be fully validated | no exact reward |

## Gates
Known correct vs wrong SQL ranks correctly; every designated mutant killed by test worlds; wrong path triggers health failure instead of reward zero; write/attach/extension tests denied; runaway recursive CTE/cross join terminated and next request succeeds; no orphan process; queue overload fails within deadline; duplicate row and order cases correct. Production isolation requires separate OS/container security review.

## Artifacts and commands
Planned tests: tests/security/test_sql_policy.py, tests/integration/test_worker_recovery.py, tests/unit/test_comparator.py. Report latency percentiles, timeout rates, error classes and resource usage. See [reward specification](../training/REWARD_SPEC.md).
