"""P07 algorithm mechanisms, independent of model and SQLite."""
import math
from dataclasses import dataclass,asdict
from pathlib import Path
import json
from .grpo_config import GRPOConfig
from .advantage import advantages

ALGORITHMS=("grpo","dr-grpo","dapo-bounded","reinforce-plus-plus")
@dataclass(frozen=True)
class ExperimentConfig(GRPOConfig):
    algorithm:str="grpo"
    groups_per_batch:int=2
    attempts_per_batch:int=2
    clip_high:float=.28
    overlong_buffer:int=64
    overlong_penalty:float=1.
    def __post_init__(self):
        super().__post_init__()
        if self.algorithm not in ALGORITHMS: raise ValueError("unknown algorithm")
        if type(self.groups_per_batch) is not int or type(self.attempts_per_batch) is not int or not 2<=self.groups_per_batch<=self.attempts_per_batch<=64: raise ValueError("invalid batch")
        if not math.isfinite(self.clip_high) or not self.clip_epsilon<=self.clip_high<1: raise ValueError("invalid upper clip")
        if type(self.overlong_buffer) is not int or not 0<=self.overlong_buffer<=self.max_completion or not math.isfinite(self.overlong_penalty) or self.overlong_penalty<0: raise ValueError("invalid length penalty")
        if self.algorithm=="dapo-bounded" and (self.beta!=0 or self.shaped or not self.overlong_buffer): raise ValueError("DAPO requires exact reward, no KL, length buffer")
        if self.algorithm!="dapo-bounded" and self.attempts_per_batch!=self.groups_per_batch: raise ValueError("non-DAPO uses fixed batch attempts")

def overlong(length,cap,buffer,penalty):
    if not 0<length<=cap or not 0<=buffer<=cap: raise ValueError("invalid length")
    return -penalty*max(0,length-(cap-buffer))/buffer if buffer else 0.

def mixed_exact(group):
    hits=sum(s["exact"] for s in group["scores"])
    return 0<hits<len(group["scores"])

def returns(reward,old,ref,beta):
    if not old or len(old)!=len(ref): raise ValueError("logprob shape")
    out=[]; running=reward
    for o,r in zip(reversed(old),reversed(ref)):
        running-=beta*(o-r)
        out.append(running)
    return list(reversed(out))

def normalize(values,epsilon):
    if not values or any(not math.isfinite(x) for x in values): raise ValueError("nonfinite returns")
    m=math.fsum(values)/len(values); s=math.sqrt(math.fsum((v-m)**2 for v in values)/len(values))
    return [0.]*len(values) if s<=epsilon else [(v-m)/(s+epsilon) for v in values]

def prepare(groups,cfg):
    """All old/ref probabilities and rewards fixed before any gradient."""
    rows=[]
    for group in groups:
        if any(not s["valid"] for s in group["scores"]): raise RuntimeError("invalid reward group")
        rewards=[s["reward"] for s in group["scores"]]
        if cfg.algorithm=="dapo-bounded":
            # Map exact success to +/-1 before length reward; no proxy rewards.
            rewards=[(1. if s["exact"] else -1.)+overlong(len(c["tokens"]),cfg.max_completion,cfg.overlong_buffer,cfg.overlong_penalty) for s,c in zip(group["scores"],group["candidates"])]
        a,mean,std=advantages(rewards,cfg.advantage_epsilon)
        if cfg.algorithm=="dr-grpo": a=[x-mean for x in rewards]
        for i,(c,ref) in enumerate(zip(group["candidates"],group["refs"])):
            adv=returns(rewards[i],c["sampled_logps"],ref,cfg.beta) if cfg.algorithm=="reinforce-plus-plus" else [a[i]]*len(c["tokens"])
            rows.append({"prefix":group["prefix"],"candidate":c,"reference":ref,"adv":adv,"reward":rewards[i],"task_id":group["task_id"]})
    if cfg.algorithm=="reinforce-plus-plus" and rows:
        flat=normalize([v for row in rows for v in row["adv"]],cfg.advantage_epsilon); offset=0
        for row in rows:
            n=len(row["adv"]); row["adv"]=flat[offset:offset+n]; offset+=n
    return rows

def weights(rows,cfg):
    n=len(rows); total=sum(len(r["adv"]) for r in rows)
    if not n or not total: raise ValueError("empty batch")
    if cfg.algorithm=="grpo": return [1/n]*n
    if cfg.algorithm=="dr-grpo": return [len(r["adv"])/(n*cfg.max_completion) for r in rows]
    return [len(r["adv"])/total for r in rows]

def loss(current,old,ref,adv,cfg):
    import torch
    if current.shape!=old.shape or current.shape!=ref.shape or current.shape!=adv.shape or current.ndim!=1 or not current.numel(): raise ValueError("logprob shape")
    if old.requires_grad or ref.requires_grad or adv.requires_grad: raise ValueError("targets must be fixed")
    ratio=(current-old).exp()
    high=cfg.clip_high if cfg.algorithm=="dapo-bounded" else cfg.clip_epsilon
    clipped=ratio.clamp(1-cfg.clip_epsilon,1+high)
    surrogate=torch.minimum(ratio*adv,clipped*adv)
    delta=ref-current; kl=torch.expm1(delta)-delta
    beta=0. if cfg.algorithm in ("dapo-bounded","reinforce-plus-plus") else cfg.beta
    value=(-surrogate+beta*kl).mean()
    if not torch.isfinite(value): raise RuntimeError("nonfinite loss")
    return value,{"sampled_k3":float(kl.detach().mean()),"clip_fraction":float(((clipped*adv)<(ratio*adv)).float().mean())}
