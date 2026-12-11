"""Single-device GRPO recipe; group attempts and optimizer updates are distinct."""
from dataclasses import dataclass,asdict
import json
import math
from pathlib import Path

@dataclass(frozen=True)
class GRPOConfig:
    seed:int=2026
    steps:int=100
    group_size:int=8
    updates_per_group:int=2
    max_length:int=8192
    max_completion:int=512
    temperature:float=.8
    lr:float=5e-6
    warmup_ratio:float=.03
    beta:float=.01
    clip_epsilon:float=.2
    advantage_epsilon:float=1e-6
    shaped:bool=True
    quantization:str="nf4"
    gradient_checkpointing:bool=False
    checkpoint_every:int=25

    def __post_init__(self):
        for k in ("steps","group_size","updates_per_group","max_length","max_completion","checkpoint_every"):
            if type(getattr(self,k)) is not int or getattr(self,k)<1: raise ValueError("invalid "+k)
        if type(self.seed) is not int or not 2<=self.group_size<=64 or not 1<=self.updates_per_group<=8 or not 1<=self.max_completion<self.max_length<=32768: raise ValueError("invalid group or sequence budget")
        for k in ("temperature","lr","warmup_ratio","beta","clip_epsilon","advantage_epsilon"):
            if type(getattr(self,k)) not in (int,float) or not math.isfinite(getattr(self,k)): raise ValueError("invalid "+k)
        if not .05<=self.temperature<=2 or not 0<self.lr<=.01 or not 0<=self.warmup_ratio<1 or not 0<=self.beta<=1 or not 0<self.clip_epsilon<1 or not 0<self.advantage_epsilon<=.01: raise ValueError("invalid optimizer settings")
        if self.quantization not in ("none","nf4") or type(self.shaped) is not bool or self.gradient_checkpointing is not False: raise ValueError("invalid model settings; dropout/checkpointing disabled for policy consistency")
    @classmethod
    def load(cls,path): return cls(**json.loads(Path(path).read_text(encoding="utf-8")))
    def as_dict(self): return asdict(self)
