# P01 — Database environment

## Objective
Generate a deterministic multi-database synthetic hospital environment with Chinese abbreviations, realistic relationship topology and deliberately difficult SQL cases. No real clinical inference.

## Inputs / outputs
GenerationConfig(seed, patient_count, date_window, schema_version, distributions) → eight read-only SQLite snapshots, catalog, relationship graph, canonical row digests, audit report and small samples.

## Implementation design
- DDL registry owns types, PK, local FK, nullability, enums and index declarations. Generate table docs/catalog from it; see [field contract](../data/TABLE_DESIGN.md).
- Generate dictionaries then patients and identity maps; generate encounters before dependent diagnoses, prescriptions, labs and billing; admissions and follow-up are separate patient-level branches.
- Use named RNG streams per domain to avoid changing all data when one module changes. Use transactions and fixed insertion order. Canonical row digest sorted by PK is the reproducibility authority; SQLite file byte digest is provenance, not portable across versions.
- Run PRAGMA foreign_key_check for each file, anti-joins across all declared edges, temporal and domain checks, cardinality and coverage reports.
- Fixed aliases reg/op/ip/rx/lab/fin/fu/dicts; trusted resolver only. Index pid/date, encounter and drug/diagnosis keys.

## Acceptance
35 tables / 152 fields for V2 contract, zero FK/orphan violations, deterministic canonical hashes for same seed, audit failures block publish. 200 patient smoke; 2,000 development and 10,000 stress are unmeasured targets. Report per-table counts and edge case coverage. Do not claim realistic clinical prevalence.

## Deliverables
[Tables](../data/TABLE_DESIGN.md), [relationships](../data/RELATIONSHIPS.md), [generation rules](../data/GENERATION_DESIGN.md). Planned code medsql/data/{schema,generator,audit,manifest}.py, database/ddl, tests. Next P02.
