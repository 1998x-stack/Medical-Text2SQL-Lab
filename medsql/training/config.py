"""Strict single-device SFT recipe."""
from dataclasses import dataclass,asdict
import json
import math
from pathlib import Path

@dataclass(frozen=True)
class SFTConfig:
    seed:int=2026
    steps:int=100
    batch_size:int=1
    accumulation:int=4
    max_length:int=8192
    max_completion:int=1024
    lr:float=2e-4
    warmup_ratio:float=.03
    rank:int=16
    alpha:int=32
    dropout:float=.05
    quantization:str="nf4"
    checkpoint_every:int=25
    gradient_checkpointing:bool=True

    def __post_init__(self):
        for k in ("steps","batch_size","accumulation","max_length","max_completion","rank","alpha","checkpoint_every"):
            if type(getattr(self,k)) is not int or getattr(self,k)<1: raise ValueError("invalid "+k)
        if type(self.seed) is not int or not 1<=self.max_completion<self.max_length<=32768: raise ValueError("invalid seed or sequence lengths")
        if any(type(x) not in (float,int) or not math.isfinite(x) for x in (self.lr,self.warmup_ratio,self.dropout)) or not 0<self.lr<=.01 or not 0<=self.warmup_ratio<1 or not 0<=self.dropout<1: raise ValueError("invalid optimizer config")
        if self.quantization not in ("none","nf4") or type(self.gradient_checkpointing) is not bool: raise ValueError("invalid model config")
    @classmethod
    def load(cls,path): return cls(**json.loads(Path(path).read_text(encoding="utf-8")))
    def as_dict(self): return asdict(self)
