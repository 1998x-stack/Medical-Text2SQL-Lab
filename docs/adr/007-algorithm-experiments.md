# ADR 007 — distinct, bounded algorithm mechanisms

Keep the verified P06 engine; P07 introduces a multi-group batch engine. Use explicit variants with fixed-denominator Dr.GRPO, asymmetric clipping/length shaping/finite dynamic collection for DAPO, and global token return normalization for REINFORCE++. DAPO is bounded, no KL; Dr.GRPO can retain KL. All four use same verifier and rollout. No claim of exact paper-scale reproduction. Report budget ceilings AND observed usage; do not rank algorithms from fixture rewards. Historical design preserved.
