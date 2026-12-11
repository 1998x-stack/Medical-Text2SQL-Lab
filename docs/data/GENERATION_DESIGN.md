# Synthetic data generation

## Configuration
Teaching defaults: seed=2026, 200 patients, observation window 2024–2025 (with explicit boundary fixtures), cities Shanghai 35%, Hangzhou 16%, Nanjing 15%, Suzhou 13%, Beijing 10%, Guangzhou 11%. Chronic cohort probability 36%; 2–7 visits per patient; baseline prescription 48%, lab 72%, billing 66%. These are simulation knobs, not measured prevalence. Validate sum of weights and ranges. Patient DOB sampled 1945–2010; timestamps must be compatible with birth and registration.

## Generation algorithm
1. Seed independent random streams by hash(seed, domain); initialize all dictionaries.
2. Generate P0000001... IDs, geography, insurance and source IDs.
3. For each patient, generate sorted visit dates, compatible departments and doctors; create diagnosis events, optional vitals, conditional prescriptions and items, dispensing status, lab orders/results and payment records.
4. Generate admission, bed assignment and procedure records; generate disease-linked follow-up plans/events. Do not model occupancy capacity across overlapping admissions unless schedule constraints added.
5. Derive flags from stored rounded lab values; validate date order, duplicate identifiers, PK uniqueness, FK and redundant pid agreement. Store all data in transactions; publish snapshot only after audit.
6. Emit per-table row count, canonical SHA256, per-file hash, schema version, generation config, coverage and error report.

## Deterministic challenge worlds
| Fixture | Construction | Expected distinction |
|---|---|---|
| dedup | two diagnoses for one pid | count vs count distinct |
| first-event | qualifying diagnosis in 2024 and 2025 | MIN before year restriction |
| time | prescriptions at day 0, 29, 30 | half-open 30-day window |
| dispense | canceled and fulfilled events | prescription != dispensing |
| join-fanout | 5 diagnoses × 8 prescriptions | patient grain |
| null | no matching lab, nullable vitals | LEFT vs INNER, NULL vs 0 |
| payment | two payments and two claims | avoid multiplicative SUM |
| empty | no matching cohort | empty result semantics |
Keep these worlds isolated from held-out evaluation variants; fixture IDs and expected invariants are versioned. Do not expose hidden test mutations to training.

## Scale
200/2,000/10,000 patients for smoke/development/stress. Report actual rather than extrapolated counts; measure p50/p95 query time and resource caps. Same seed reproducibility is a tested requirement, not a promise of identical bytes across SQLite versions.
