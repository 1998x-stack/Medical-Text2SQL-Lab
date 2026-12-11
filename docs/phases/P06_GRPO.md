# P06 — GRPO / RLVR

## Objective
Improve SQL policy using executable feedback beyond imitation; compare against the same SFT checkpoint. Distinguish finite-action CPU pedagogy from real autoregressive LLM training.

## Data and rollout
Use P02 train tasks, P04 frozen prompt contract and P05 adapter. Store group_id, task_id, policy_version, prompt hash, completion token IDs, masks, old logprobs and reference logprobs where applicable. Sample G completions with identical prompt and declared temperature/top_p; SQL extraction and verifier P03 return reward breakdown. Coordinate invalid groups across ranks before optimization; no rank skips a collective unilaterally.

For valid groups, A_i=(r_i-mean(r))/(std(r)+epsilon); state population/sample std convention. Token-level importance ratio rho=exp(log pi_theta-log pi_old). Minimize negative clipped policy objective min(rho*A, clip(rho,1-eps,1+eps)*A) plus beta times reference KL estimator. Mask padding and prompts. Document loss normalization, rollout reuse and stop tokens. Zero-variance reward groups have zero reward-relative advantage; KL may still contribute.

## Algorithm and system contracts
medsql/training/{rollout,advantage,loss,grpo,distributed,metrics}.py; verifier service returns request IDs, deadlines and statuses. Use bounded queues, per-group deadline and health threshold; retry infrastructure fault once under fixed budget; if invalid, resample or synchronously skip whole group. No hidden gold in model input. Keep reward service on CPU, independent from GPU collective communication.

## Initial configuration (hypotheses)
| Parameter | Candidate |
|---|---|
| Initial policy | validation-selected SFT adapter |
| Reference policy | frozen SFT checkpoint, explicitly recorded |
| G | 4 then 8; 16 ablation |
| LR | 5e-6 starting point |
| beta | 0.01; compare 0 and 0.04 |
| clip epsilon | 0.2 symmetric initial |
| schedule | cosine with warmup |
| completion cap | 512 tokens smoke, adjust from measured distribution |
| temperature | 0.8 initial |
| reward | exact-only baseline; bounded shaped variant |
| loss | documented GRPO; DAPO components separately in P07 |

Global rollout batch must preserve complete groups and satisfy framework/rank divisibility. Pin TRL or custom implementation; verify actual loss implementation against reference. Use measured GPU memory; avoid assuming 4-bit QLoRA + generation engine + reference fits.

## Why G matters
For independent binary success probability p, no mixed success group probability p^G+(1-p)^G. At p=.4: G=4 gives 15.52%, G=8 gives 1.745152%. This does not apply directly to correlated completions or continuous proxy rewards; measure empirical mixed-exact and zero-variance rates. Doubling G doubles nominal rollout and verification demand.

## Acceptance
Known toy rewards produce expected advantage signs; compare loss and gradient to small reference implementation; actual model update finite and adapter changes; save/resume tested. Inject missing snapshot, long SQL and worker death; ranks recover or coordinated abort without hang. Evaluate held-out EX/test-suite vs SFT with matched context and budget. Record real predictions, checkpoint and resource use; no accuracy claims before execution.

See [observability](../training/OBSERVABILITY.md), [reward spec](../training/REWARD_SPEC.md). Next P07.
