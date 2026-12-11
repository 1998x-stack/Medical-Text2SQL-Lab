# Split and oracle protocol

1. Normalize SQL AST: replace values with typed placeholders; canonicalize aliases and commutative predicate ordering where safe. Group semantically equivalent templates manually where AST differs. Record group ID.
2. Freeze group assignment (smoke example 21 train / 4 validation / 6 test groups, five tasks each = 105/20/30). Stratify domains and difficulty; report uncovered domains. Separate dev from final test.
3. Build few-shot retrieval from training records only. Filter near duplicates by AST and text; index provenance includes train manifest hash.
4. Compare all gold SQL results across worlds. Use exact typed scalar comparison (explicit tolerance for numeric), multiset rows unless order required, and ordered rows for ranking. Null distinct from missing/zero; empty valid only if complete and correct shape.
5. Use mutation testing: remove DISTINCT, change comparison boundary, swap join key/type, remove filter, MIN after year filter. Track killed mutants/valid mutants. Equivalent mutants require review, not artificial failure.
6. Freeze benchmark, blind hidden test answers, record reproducibility and exact denominator. Confidence intervals use family-level bootstrap for correlated tasks.
