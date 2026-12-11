# ADR 005 — explicit single-device SFT loop

Use PyTorch + Transformers + PEFT instead of adding TRL SFTTrainer in P05. Explicit completion token weighting, immutable checkpoints and offline CPU integration avoid framework-dependent masking ambiguity. TRL/custom RL implementation is P06 work. Default B0 full-schema export guarantees no missing required tables on smoke set; B2/B3 export checks coverage without injecting oracle schema. GPU recipe is implemented_unverified until actual CUDA one-step and resume plus held-out evaluation. Keep historical phase branches intact.
