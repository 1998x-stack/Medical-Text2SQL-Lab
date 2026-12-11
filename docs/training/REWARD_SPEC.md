# Reward specification | RLVR

## Semantics
Exact execution across all required worlds is 3.0. Non-exact partial multiset F1 contributes at most 0.10; format 0.05; successful authorized execution 0.10; schema Jaccard 0.08; token bigram overlap 0.04. All proxy contributions are bounded and nonnegative. Illegal output may receive a bounded negative penalty, documented in config. Environment failure produces no valid model reward.

```text
if infrastructure_error or oracle_error: INVALID_GROUP
elif policy_denied: -0.2
else:
    exact = all(world_exact)
    reward = 3.0 * exact
    reward += 0.10 * (not exact) * mean_partial
    reward += 0.05 * format_ok + 0.10 * execution_ok
    reward += 0.08 * schema_jaccard + 0.04 * bigram_similarity
```

Proxy scores cannot outrank any exact answer; maximum non-exact = 0.37. Apply proxy ablation and annealing; schema similarity is not a required proof of correctness because equivalent SQL may use different tables or syntax. No inference-time reward uses gold SQL.

## Result comparison
Scalar integers exact; floats use configured absolute/relative tolerance with units; unordered rows compare typed multisets; ordered ranking compares ordered sequences with defined tie semantics. F1=2TP/(2TP+FP+FN) using multiset intersection. Empty vs empty only correct when shape and completeness hold; never confuse NULL, 0 or missing. Handle NaN/nonfinite explicitly. Multi-world exact reduces but cannot eliminate spurious equivalence.

## Preflight
Execute reference SQL and intentionally incorrect candidates; assert exact > any non-exact. Inject missing DB and worker failure; verify invalid group handling. Per-component distributions and valid sample count must be emitted. Detect all-zero execution rewards and diagnose using success/error counters; do not stop solely because a difficult but healthy batch scores zero.

## Reward monitoring
execution_exact, partial_f1, format, schema, ngram, total, valid_group_ratio, mixed_exact_ratio, proxy_only_variance, infra_error_rate, timeout_rate, oracle_error_rate. Report reward correlation with frozen held-out EX and test-suite accuracy.
